#!/bin/sh
set -eu
cd "$(dirname "$0")"
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1
