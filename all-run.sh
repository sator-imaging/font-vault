#!/usr/bin/env bash
set -euo pipefail

# 入力フォントと生成物の相対パスはリポジトリのルートを基準にする。
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

bash scripts/setup-env.sh
bash scripts/download-assets.sh

bash scripts/JetBrainsLINE35.sh
bash scripts/JetBrainsNotoJP35.sh
bash scripts/NotoSansLINE35.sh
bash scripts/NotoSansMonoJP35.sh

.venv/bin/python scripts/generate-font-samples.py
