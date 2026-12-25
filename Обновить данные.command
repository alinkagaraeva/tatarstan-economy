#!/bin/bash
set -eu
cd "$(dirname "$0")"
.venv/bin/python scripts/rebuild.py --refresh
echo 'Готово. Перезагрузите страницу атласа.'
