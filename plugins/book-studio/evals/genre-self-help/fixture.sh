#!/bin/bash
set -euo pipefail
python3 "$(dirname "${BASH_SOURCE[0]}")/../_shared/make_book.py" synthetic.epub genre-self-help
