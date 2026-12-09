#!/usr/bin/env python

import base64
import html
import re
import shutil
import subprocess
from io import BytesIO
from math import ceil
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont


SAMPLE_TEXT = "Ragefully MID QO0jilqy7193 === != -> >= ◆□◎→　ろあえがザぶダ刃直海角骨入"
SECTION_TITLES = {"": "Standard", "J": "Japanese Symbols", "L": "Ligature", "Z": "Zenkaku-space Visible"}
WEIGHTS = ("Thin", "Regular", "Bold", "ExtraBold")
FONT_SUFFIX = re.compile(r"_(Thin|Regular|Bold|ExtraBold)(Italic)?(?:_([JLZ]))?\.ttf$")


def render_heading(file_name: str, style: str, regular: ImageFont.FreeTypeFont, thin: ImageFont.FreeTypeFont) -> Image.Image:
    # ウェイト間で字形の高さが違っても、同じベースラインに置く。
    style_x = ceil(regular.getlength(file_name + " "))
    name_left, name_top, name_right, name_bottom = regular.getbbox(file_name, anchor="ls")
    style_left, style_top, style_right, style_bottom = thin.getbbox(style, anchor="ls")
    left = min(name_left, style_x + style_left)
    top = min(name_top, style_top)
    right = max(name_right, style_x + style_right)
    bottom = max(name_bottom, style_bottom)
    heading = Image.new("RGBA", (right - left, bottom - top), "white")
    draw = ImageDraw.Draw(heading)
    draw.text((-left, -top), file_name, font=regular, fill="black", anchor="ls")
    draw.text((style_x - left, -top), style, font=thin, fill="black", anchor="ls")
    return heading


def render_sections(renderer: str, sections: list[tuple[str, str, list[Path]]], regular: ImageFont.FreeTypeFont, thin: ImageFont.FreeTypeFont) -> bytes:
    gap = 12
    images = []
    for section_index, (file_name, style, fonts) in enumerate(sections):
        images.append((render_heading(file_name, style, regular, thin), gap))
        for index, font in enumerate(fonts):
            rendered = subprocess.run(
                [renderer, "--font-size=36", "--margin=0", "--output-format=png", "--output-file=-", str(font), SAMPLE_TEXT],
                stdout=subprocess.PIPE,
                check=True,
            )
            with Image.open(BytesIO(rendered.stdout)) as image:
                # 次のリードがあるときだけ、最後のサンプルの後を空ける。
                gap_after = 2 * gap if index == len(fonts) - 1 and section_index < len(sections) - 1 else 0
                images.append((image.convert("RGBA"), gap_after))

    # 行を拡大・縮小せず、現在の文字サイズと字間を保つ。
    width = max(image.width for image, _ in images)
    height = sum(image.height + gap_after for image, gap_after in images)
    with Image.new("RGB", (width, height), "white") as canvas:
        top = 0
        for image, gap_after in images:
            canvas.paste(image, (0, top), image)
            top += image.height + gap_after
        with BytesIO() as png:
            canvas.save(png, format="PNG")
            return png.getvalue()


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
    # 文書の見出しには TTF の優先ファミリー名を使う。
    with TTFont(first_font) as font:
        family_name = font["name"].getBestFamilyName()
    if family_name is None:
        raise ValueError(f"{first_font}: ファミリー名が見つかりません。")
    family_title = html.escape(family_name)
    # セクション内の全ウェイトに共通するファイル名の先頭部分を使う。
    file_name = FONT_SUFFIX.sub("", first_font.name)
    heading_fonts = []
    for weight, size in (("Regular", 28), ("Thin", 21)):
        font_path = next((font for weights in fonts_by_section.values() for font in weights[weight]), None)
        if font_path is None:
            raise ValueError(f"{directory}: 見出しに必要な {weight} がありません。")
        heading_fonts.append(ImageFont.truetype(font_path, size=size))

    document = [
        "<!doctype html>",
        '<html lang="ja">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{family_title}</title>",
        "<style>section > img { display: block; height: auto; }</style>",
        "</head>",
        "<body>",
        f"<h1>{family_title}</h1>",
    ]
    sections = []
    for (variant, italic), weights in fonts_by_section.items():
        fonts = [font for weight_fonts in weights.values() for font in weight_fonts]
        if not fonts:
            continue
        variant_file_name = f"{file_name}_{variant}" if variant else file_name
        style = SECTION_TITLES[variant] + (" (Italic)" if italic else "")
        sections.append((variant_file_name, style, fonts))
    png = render_sections(renderer, sections, *heading_fonts)
    (directory / "hero.png").write_bytes(png)
    image_tag = f'<img src="hero.png" alt="{family_title}" style="max-width: 100%; height: auto;" />'
    document.extend(("<section>", image_tag, "</section>"))
    document.extend(("</body>", "</html>"))
    # HTML も再出力できるようにコードを残す。
    # (directory / "index.html").write_text("\n".join(document) + "\n", encoding="utf-8")
    (directory / "README.md").write_text(f"# {family_title}\n\n![{family_title}](hero.png)\n", encoding="utf-8")
    # ジョブサマリーで相対パスに依存しないよう、JPEG を別の文書に埋め込む。
    with Image.open(BytesIO(png)) as image, BytesIO() as jpeg:
        image.save(jpeg, format="JPEG", quality=80)
        encoded_jpeg = base64.b64encode(jpeg.getvalue()).decode("ascii")
    embedded_image_tag = image_tag.replace('src="hero.png"', f'src="data:image/jpeg;base64,{encoded_jpeg}"')
    (directory / "JPEG_EMBEDDED.md").write_text(f"# {family_title}\n\n{embedded_image_tag}  \n", encoding="utf-8")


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
