run:
	PYTHONPATH=src python -m audit.benchmark
bench:
	PYTHONPATH=src python -m audit.benchmark --full
test:
	PYTHONPATH=src python -m pytest -q tests
audit:
	PYTHONPATH=src python -m audit.cli $(IN)
docker:
	docker build -t yubi-audit . && docker run --rm yubi-audit
