#!/usr/bin/env bash
set -euo pipefail

# 入力フォントと生成物の相対パスはリポジトリのルートを基準にする。
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

sudo apt-get update
sudo apt-get install -y fontforge python3-fontforge python3-venv ttfautohint libharfbuzz-bin cmake

# Python パッケージはシステムの Python から分離する。
python3 -m venv .venv
.venv/bin/python -m pip install fonttools ttfautohint-py Pillow
