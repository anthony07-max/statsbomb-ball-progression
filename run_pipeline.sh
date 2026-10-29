#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python src/download.py
python src/clean.py
python src/analysis.py
