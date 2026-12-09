#!/usr/bin/env bash
set -euo pipefail

# 入力フォントと生成物の相対パスはリポジトリのルートを基準にする。
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

base_url=https://raw.githubusercontent.com/google/fonts/refs/heads/main/ofl

download_fonts() {
    local destination="$1"
    local source_directory="$2"
    shift 2

    local filename
    mkdir -p -- "$destination"
    for filename in OFL.txt "$@"; do
        # 角括弧のグロブ展開を止め、可変フォント名をそのまま保存する。
        curl --fail --silent --show-error --location --globoff --remote-name \
            --output-dir "$destination" \
            "$base_url/$source_directory/$filename"
    done
}

download_fonts ttf-NotoSansMono notosansmono \
    'NotoSansMono[wdth,wght].ttf'

download_fonts ttf-NotoSansJP notosansjp \
    'NotoSansJP[wght].ttf'

# JetBrains Mono はリガチャ対応の為に公式 ZIP から取得する。
mkdir -p -- ttf-JetBrainsMono
jetbrains_stage="$(mktemp -d /tmp/jetbrains-mono.XXXXXX)"
trap 'rm -rf -- "$jetbrains_stage"' EXIT
curl --fail --silent --show-error --location --remote-name \
    --output-dir "$jetbrains_stage" \
    https://download.jetbrains.com/fonts/JetBrainsMono-2.304.zip

jetbrains_members=(OFL.txt)
for family in JetBrainsMono JetBrainsMonoNL; do
    for style in Bold BoldItalic ExtraBold ExtraBoldItalic Regular Italic Thin ThinItalic; do
        jetbrains_members+=("fonts/ttf/$family-$style.ttf")
    done
done
(
    cd -- "$jetbrains_stage"
    cmake -E tar xf JetBrainsMono-2.304.zip "${jetbrains_members[@]}"
)
for member in "${jetbrains_members[@]}"; do
    filename="${member##*/}"
    # 配布 ZIP の Regular 斜体は Italic 単体なので、コピー先ではウェイト名を補う。
    case "$filename" in
        JetBrainsMono-Italic.ttf) filename=JetBrainsMono-RegularItalic.ttf ;;
        JetBrainsMonoNL-Italic.ttf) filename=JetBrainsMonoNL-RegularItalic.ttf ;;
    esac
    cp -- "$jetbrains_stage/$member" "ttf-JetBrainsMono/$filename"
done

download_fonts ttf-LINESeedJP lineseedjp \
    LINESeedJP-Bold.ttf \
    LINESeedJP-ExtraBold.ttf \
    LINESeedJP-Regular.ttf \
    LINESeedJP-Thin.ttf

# Variable Font からウェイト抽出
# JetBrains Mono の静的 TTF は公式 ZIP を使うため、旧エクスポート行は実行しない。

# wght=900 を ExtraBold として書き出す（Black ではない）
.venv/bin/fonttools varLib.instancer --static -o ttf-NotoSansMono/NotoSansMono-ExtraBold.ttf 'ttf-NotoSansMono/NotoSansMono[wdth,wght].ttf' wght=900
.venv/bin/fonttools varLib.instancer --static -o ttf-NotoSansMono/NotoSansMono-Bold.ttf      'ttf-NotoSansMono/NotoSansMono[wdth,wght].ttf' wght=700
.venv/bin/fonttools varLib.instancer --static -o ttf-NotoSansMono/NotoSansMono-Regular.ttf   'ttf-NotoSansMono/NotoSansMono[wdth,wght].ttf' wght=400
.venv/bin/fonttools varLib.instancer --static -o ttf-NotoSansMono/NotoSansMono-Thin.ttf      'ttf-NotoSansMono/NotoSansMono[wdth,wght].ttf' wght=100

.venv/bin/fonttools varLib.instancer --static -o ttf-NotoSansJP/NotoSansJP-ExtraBold.ttf     'ttf-NotoSansJP/NotoSansJP[wght].ttf' wght=900
.venv/bin/fonttools varLib.instancer --static -o ttf-NotoSansJP/NotoSansJP-Bold.ttf          'ttf-NotoSansJP/NotoSansJP[wght].ttf' wght=700
.venv/bin/fonttools varLib.instancer --static -o ttf-NotoSansJP/NotoSansJP-Regular.ttf       'ttf-NotoSansJP/NotoSansJP[wght].ttf' wght=400
.venv/bin/fonttools varLib.instancer --static -o ttf-NotoSansJP/NotoSansJP-Thin.ttf          'ttf-NotoSansJP/NotoSansJP[wght].ttf' wght=100

mkdir -p -- source-PlemolJP/AdjustedGlyphs source-PlemolJP/nerd-fonts

curl --fail --silent --show-error --location --remote-name \
    --output-dir source-PlemolJP/AdjustedGlyphs \
    https://raw.githubusercontent.com/yuru7/PlemolJP/main/source/AdjustedGlyphs/Ideographic_Space.sfd

curl --fail --silent --show-error --location --remote-name \
    --output-dir source-PlemolJP/nerd-fonts \
    https://raw.githubusercontent.com/yuru7/PlemolJP/main/source/nerd-fonts/LICENSE

curl --fail --silent --show-error --location --remote-name \
    --output-dir source-PlemolJP/nerd-fonts \
    https://raw.githubusercontent.com/yuru7/PlemolJP/main/source/nerd-fonts/SymbolsNerdFont-Regular.ttf
