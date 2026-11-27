ingest:
	PYTHONPATH=src python3 src/ovn/ingest.py
run:
	PYTHONPATH=src python3 src/ovn/pipeline.py
test:
	PYTHONPATH=src python3 -m pytest -q tests
