#!/bin/env python3

import configparser
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from fontTools import merge, ttLib, ttx
from ttfautohint import options, ttfautohint

# 作業ディレクトリに依存せず、スクリプトと同じ場所の build.ini を使う。
settings = configparser.ConfigParser()
settings.read(Path(__file__).with_name("build.ini"), encoding="utf-8")
font_profile = settings[os.environ.get("FONT_BUILD_PROFILE", "JetLinesSeed35")]
FONTFORGE_PREFIX = settings.get("DEFAULT", "FONTFORGE_PREFIX")
FONTTOOLS_PREFIX = settings.get("DEFAULT", "FONTTOOLS_PREFIX")
BUILD_FONTS_DIR = font_profile["BUILD_FONTS_DIR"]
# HALF_WIDTH_12 は 1:2 幅の処理でのみ読み込む。
FULL_WIDTH_35 = int(settings.get("DEFAULT", "FULL_WIDTH_35"))
# WIDTH_35_STR = settings.get("DEFAULT", "WIDTH_35_STR")
# CONSOLE_STR = settings.get("DEFAULT", "CONSOLE_STR")
FILE_NAME_PREFIX = font_profile["FILE_NAME_PREFIX"]


def main():
    # 第一引数を取得
    # 特定のバリエーションのみを処理するための指定
    specific_variant = sys.argv[1] if len(sys.argv) > 1 else None
    if specific_variant == "--ligature-states":
        # シェル側も同じプロファイルを参照し、リガチャの有無を二重管理しない。
        print("off on" if font_profile.getboolean("HAS_LIGATURES") else "off")
        return

    edit_fonts(specific_variant)


def edit_fonts(specific_variant: str):
    """フォントを編集する"""

    # オプションの並びを固定して別バリアントの中間ファイルを巻き込まない。
    variant_order = "C?J?L?Z?" if font_profile.getboolean("HAS_LIGATURES") else "C?J?Z?"
    if specific_variant and (
        specific_variant == "_" or not re.fullmatch(f"_{variant_order}", specific_variant)
    ):
        raise SystemExit(f"Unknown variant: {specific_variant}")
    variant_pattern = "*" if specific_variant is None else specific_variant
    file_pattern = f"{FONTFORGE_PREFIX}{FILE_NAME_PREFIX}{variant_pattern}-*-eng.ttf"
    filenames = glob.glob(f"{BUILD_FONTS_DIR}/{file_pattern}")
    # ファイルが見つからない場合はエラー
    if len(filenames) == 0:
        raise SystemExit(f"Error: {file_pattern} not found")
    paths = [Path(f) for f in filenames]
    if any(path.stem.endswith("-Italic-eng") for path in paths):
        raise SystemExit("Italic 単体の中間ファイルが残っています。RegularItalic の中間ファイルが必要です。")
    for path in paths:
        print(f"edit {str(path)}")
        name, style, _ = path.stem.rsplit("-", 2)
        variant = name.removeprefix(f"{FONTFORGE_PREFIX}{FILE_NAME_PREFIX}")
        hinted_path = path.with_name(f"{path.stem}-hinted.ttf")
        add_hinting(str(path), str(hinted_path))
        merge_fonts(style, variant)
        fix_font_tables(style, variant)
        for intermediate in (
            path,
            hinted_path,
            path.with_name(f"{name}-{style}-jp.ttf"),
            path.with_name(f"{FONTTOOLS_PREFIX}{FILE_NAME_PREFIX}{variant}-{style}_merged.ttf"),
            path.with_name(f"{FONTTOOLS_PREFIX}{FILE_NAME_PREFIX}{variant}-{style}.ttx"),
        ):
            intermediate.unlink()


def add_hinting(input_font_path, output_font_path):
    """フォントにヒンティングを付ける"""
    # IBM Plex Mono のグリフを前提とする制御ファイルは JetBrains Mono に適用できない。
    args = [
        "-l",
        "6",
        "-r",
        "45",
        "-D",
        "latn",
        "-f",
        "none",
        "-S",
        "-W",
        "-X",
        "13-",
        "-I",
        input_font_path,
        output_font_path,
    ]
    options_ = options.parse_args(args)
    print("exec hinting", options_)
    ttfautohint(**options_)


def merge_fonts(style, variant):
    """フォントを結合する"""
    eng_font_path = f"{BUILD_FONTS_DIR}/{FONTFORGE_PREFIX}{FILE_NAME_PREFIX}{variant}-{style}-eng-hinted.ttf"
    jp_font_path = (
        f"{BUILD_FONTS_DIR}/{FONTFORGE_PREFIX}{FILE_NAME_PREFIX}{variant}-{style}-jp.ttf"
    )
    # vhea, vmtxテーブルを削除
    jp_font_object = ttLib.TTFont(jp_font_path)
    if "vhea" in jp_font_object:
        del jp_font_object["vhea"]
    if "vmtx" in jp_font_object:
        del jp_font_object["vmtx"]
    jp_font_object.save(jp_font_path)
    # フォントを結合
    merger = merge.Merger()
    merged_font = merger.merge([eng_font_path, jp_font_path])
    merged_font.save(
        f"{BUILD_FONTS_DIR}/{FONTTOOLS_PREFIX}{FILE_NAME_PREFIX}{variant}-{style}_merged.ttf"
    )


def fix_font_tables(style, variant):
    """フォントテーブルを編集する"""

    input_font_name = f"{FONTTOOLS_PREFIX}{FILE_NAME_PREFIX}{variant}-{style}_merged.ttf"
    output_name_base = f"{FONTTOOLS_PREFIX}{FILE_NAME_PREFIX}{variant}-{style}"
    completed_name_base = f"{FILE_NAME_PREFIX}_{style}{variant}"

    # OS/2, post テーブルのみのttxファイルを出力
    xml = dump_ttx(input_font_name, output_name_base)
    # OS/2 テーブルを編集
    fix_os2_table(xml, style, flag_35=True)
    # post テーブルを編集
    fix_post_table(xml, flag_35=True)
    # name テーブルを編集
    fix_name_table(xml, variant)

    # ttxファイルを上書き保存
    xml.write(
        f"{BUILD_FONTS_DIR}/{output_name_base}.ttx",
        encoding="utf-8",
        xml_declaration=True,
    )

    # ttxファイルをttfファイルに適用
    ttx.main(
        [
            "-o",
            f"{BUILD_FONTS_DIR}/{output_name_base}_os2_post.ttf",
            "-m",
            f"{BUILD_FONTS_DIR}/{input_font_name}",
            f"{BUILD_FONTS_DIR}/{output_name_base}.ttx",
        ]
    )

    # ファイル名を変更
    os.rename(
        f"{BUILD_FONTS_DIR}/{output_name_base}_os2_post.ttf",
        f"{BUILD_FONTS_DIR}/{completed_name_base}.ttf",
    )


def dump_ttx(input_name_base, output_name_base) -> ET:
    """OS/2, post テーブルのみのttxファイルを出力"""
    ttx.main(
        [
            "-t",
            "OS/2",
            "-t",
            "post",
            "-t",
            "name",
            "-f",
            "-o",
            f"{BUILD_FONTS_DIR}/{output_name_base}.ttx",
            f"{BUILD_FONTS_DIR}/{input_name_base}",
        ]
    )

    return ET.parse(f"{BUILD_FONTS_DIR}/{output_name_base}.ttx")


def fix_os2_table(xml: ET, style: str, flag_35: bool = False):
    """OS/2 テーブルを編集する"""
    # xAvgCharWidthを編集
    # タグ形式: <xAvgCharWidth value="1000"/>
    if flag_35:
        x_avg_char_width = FULL_WIDTH_35
    else:
        x_avg_char_width = settings.getint("DEFAULT", "HALF_WIDTH_12")
    xml.find("OS_2/xAvgCharWidth").set("value", str(x_avg_char_width))

    # fsSelectionを編集
    # タグ形式: <fsSelection value="00000000 11000000" />
    # スタイルに応じたビットを立てる
    fs_selection = None
    if style == "Regular":
        fs_selection = "00000001 01000000"
    elif style == "RegularItalic":
        fs_selection = "00000001 00000001"
    elif style == "Bold":
        fs_selection = "00000001 00100000"
    elif style == "BoldItalic":
        fs_selection = "00000001 00100001"

    if fs_selection is not None:
        xml.find("OS_2/fsSelection").set("value", fs_selection)

    # panoseを編集
    # タグ形式:
    # <panose>
    #   <bFamilyType value="2" />
    #   <bSerifStyle value="11" />
    #   <bWeight value="6" />
    #   <bProportion value="9" />
    #   <bContrast value="6" />
    #   <bStrokeVariation value="3" />
    #   <bArmStyle value="0" />
    #   <bLetterForm value="2" />
    #   <bMidline value="0" />
    #   <bXHeight value="4" />
    # </panose>
    if style == "Regular" or style == "RegularItalic":
        bWeight = 5
    else:
        bWeight = 8
    if flag_35:
        panose = {
            "bFamilyType": 2,
            "bSerifStyle": 11,
            "bWeight": bWeight,
            "bProportion": 3,
            "bContrast": 5,
            "bStrokeVariation": 2,
            "bArmStyle": 3,
            "bLetterForm": 0,
            "bMidline": 2,
            "bXHeight": 3,
        }
    else:
        panose = {
            "bFamilyType": 2,
            "bSerifStyle": 11,
            "bWeight": bWeight,
            "bProportion": 9,
            "bContrast": 5,
            "bStrokeVariation": 2,
            "bArmStyle": 3,
            "bLetterForm": 0,
            "bMidline": 2,
            "bXHeight": 3,
        }

    for key, value in panose.items():
        xml.find(f"OS_2/panose/{key}").set("value", str(value))


def fix_post_table(xml: ET, flag_35):
    """post テーブルを編集する"""
    # isFixedPitchを編集
    # タグ形式: <isFixedPitch value="0"/>
    is_fixed_pitch = 0 if flag_35 else 1
    xml.find("post/isFixedPitch").set("value", str(is_fixed_pitch))


def fix_name_table(xml: ET, variant: str):
    # ファミリー名を共通にしても、別オプションのフォントを一意に識別できるようにする。
    for element in xml.findall("name/namerecord"):
        if element.get("nameID") in {"3", "6"}:
            element.text = element.text.strip() + variant


if __name__ == "__main__":
    main()
