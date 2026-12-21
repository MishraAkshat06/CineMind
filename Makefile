.PHONY: setup data train index eval test api ui

PYTHON := python

setup:
	$(PYTHON) -m pip install -r requirements.txt

data:
	$(PYTHON) -m src.data.prepare_data --dataset ml-latest-small

train:
	$(PYTHON) -m src.ml.train

index:
	$(PYTHON) -m src.rag.build_index

eval:
	$(PYTHON) -m src.ml.eval_hybrid
	$(PYTHON) -m src.ml.eval_cold_start

test:
	$(PYTHON) -m pytest -q

api:
	$(PYTHON) -m uvicorn api.main:app --reload

ui:
	$(PYTHON) -m streamlit run frontend/app.py
