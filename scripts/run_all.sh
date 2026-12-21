#!/usr/bin/env bash
set -euo pipefail

python -m src.data.prepare_data --dataset ml-latest-small
python -m src.ml.train
python -m src.rag.build_index
python -m src.ml.eval_hybrid
python -m src.ml.eval_cold_start
python -m pytest -q
