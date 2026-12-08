#!/usr/bin/env python3

import base64
import html
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from fontTools.ttLib import TTFont


SAMPLE_TEXT = "Ragefully MID === != -> >= QO0jil193　ろあえがザぶダ刃直海角骨入"
SECTION_TITLES = {"": "Standard", "L": "Ligature", "Z": "Zenkaku-space Visible"}
WEIGHTS = ("Thin", "Regular", "Bold", "ExtraBold")
FONT_SUFFIX = re.compile(r"_(Thin|Regular|Bold|ExtraBold)(Italic)?(?:_([LZ]))?\.ttf$")
SVG_LINK = "{http://www.w3.org/1999/xlink}href"
SVG_URL = re.compile(r"url\((['\"]?)#([^)'\"\s]+)\1\)")
ET.register_namespace("", "http://www.w3.org/2000/svg")
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")


def embed_svg(svg_data: bytes, sample_number: int, label: str) -> str:
    svg = ET.fromstring(svg_data)
    svg.set("role", "img")
    svg.set("aria-label", label)
    prefix = f"sample-{sample_number}-"
    # hb-view は画像ごとに同じグリフ ID を使うため、埋め込み時に参照先も一緒に変える。
    for element in svg.iter():
        for attribute, value in element.attrib.items():
            if attribute == "id":
                element.set(attribute, prefix + value)
            elif attribute in ("href", SVG_LINK) and value.startswith("#"):
                element.set(attribute, "#" + prefix + value[1:])
            elif "url(" in value:
                element.set(attribute, SVG_URL.sub(rf"url(\g<1>#{prefix}\g<2>\g<1>)", value))
    return ET.tostring(svg, encoding="unicode")


def generate_samples(directory: Path, renderer: str) -> None:
    fonts_by_section = {
        (variant, italic): {weight: [] for weight in WEIGHTS}
        for italic in (False, True)
        for variant in SECTION_TITLES
    }
    for font in sorted(directory.glob("*.ttf")):
        match = FONT_SUFFIX.search(font.name)
        if match and font.is_file():
            weight, italic, variant = match.groups()
            fonts_by_section[variant or "", bool(italic)][weight].append(font)

    first_font = next(
        (font for weights in fonts_by_section.values() for fonts in weights.values() for font in fonts),
        None,
    )
    if first_font is None:
        return
    # Thin などの互換用ファミリー名にはウェイトが付くため、優先ファミリー名を読む。
    with TTFont(first_font) as font:
        family_name = font["name"].getBestFamilyName()
    if family_name is None:
        raise ValueError(f"{first_font}: ファミリー名が見つかりません。")
    family_title = html.escape(family_name)

    document = [
        "<!doctype html>",
        '<html lang="ja">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{family_title}</title>",
        "<style>section > svg { display: block; width: 100%; height: auto; }</style>",
        "</head>",
        "<body>",
        f"<h1>{family_title}</h1>",
    ]
    readme = [f"# {family_title}", ""]
    sample_number = 0
    for (variant, italic), weights in fonts_by_section.items():
        if not any(weights.values()):
            continue
        title = SECTION_TITLES[variant] + (" (Italic)" if italic else "")
        document.extend(("<section>", f"<h2>{title}</h2>"))
        readme.extend((f"## {title}", ""))
        for fonts in weights.values():
            for font in fonts:
                rendered = subprocess.run(
                    [renderer, "--font-size=36", "--output-format=svg", "--output-file=-", str(font), SAMPLE_TEXT],
                    stdout=subprocess.PIPE,
                    check=True,
                )
                sample_number += 1
                document.append(embed_svg(rendered.stdout, sample_number, font.stem))
                # README だけで表示できるよう、外部 SVG への参照を作らない。
                encoded_svg = base64.b64encode(rendered.stdout).decode("ascii")
                label = html.escape(font.stem, quote=True)
                readme.append(f'<img src="data:image/svg+xml;base64,{encoded_svg}" width="100%" alt="{label}" />  ')
        readme.append("")
        document.append("</section>")
    document.extend(("</body>", "</html>"))
    (directory / "index.html").write_text("\n".join(document) + "\n", encoding="utf-8")
    (directory / "README.md").write_text("\n".join(readme), encoding="utf-8")


def main() -> None:
    renderer = shutil.which("hb-view")
    if renderer is None:
        raise SystemExit("hb-view が見つかりません。")
    # ビルドと同じ出力先を参照するため、リポジトリのルートを基準にする。
    for directory in sorted(Path(__file__).resolve().parents[1].glob("built-*")):
        if directory.is_dir():
            generate_samples(directory, renderer)


if __name__ == "__main__":
    main()
