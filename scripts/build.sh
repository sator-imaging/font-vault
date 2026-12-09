#!/usr/bin/env bash
set -euo pipefail

# 入力フォントと生成物の相対パスはリポジトリのルートを基準にする。
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

export FONT_BUILD_PROFILE="$1"

configured_ligature_states="$(.venv/bin/python scripts/fonttools_script.py --ligature-states)"
read -r -a ligature_states <<< "$configured_ligature_states"

for console_and_jpdoc in '' C J CJ; do
    for ligature in "${ligature_states[@]}"; do
        for visible_zenkaku_space in off on; do
            fontforge_options=()
            variant_codes=""

            if [[ $console_and_jpdoc == *C* ]]; then
                fontforge_options+=(--nerd-console)
                variant_codes+="C"
            fi
            if [[ $console_and_jpdoc == *J* ]]; then
                fontforge_options+=(--jpdoc)
                variant_codes+="J"
            fi
            if [[ $ligature == on ]]; then
                fontforge_options+=(--ligature)
                variant_codes+="L"
            fi
            if [[ $visible_zenkaku_space == on ]]; then
                fontforge_options+=(--visible-zenkaku-space)
                variant_codes+="Z"
            fi

            variant="${variant_codes:+_$variant_codes}"
            printf '\n=== %s ===\n' "${variant:-標準}"
            fontforge -lang=py -script scripts/fontforge_script.py "${fontforge_options[@]}"
            # 標準版も空の接尾辞を明示し、他の組み合わせの中間ファイルを拾わない。
            .venv/bin/python scripts/fonttools_script.py "$variant"
        done
    done
done
