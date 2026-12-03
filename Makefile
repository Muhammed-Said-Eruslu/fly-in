PYTHON ?= python3
MAP ?= maps/easy/01_linear_path.txt
ARGS ?=

.PHONY: install run debug clean lint lint-strict test

install:
	$(PYTHON) -m pip install -r requirements-dev.txt

run:
	@$(PYTHON) main.py $(MAP) $(ARGS)

debug:
	@$(PYTHON) -m pdb main.py $(MAP) $(ARGS)

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	find . -type d -name .mypy_cache -prune -exec rm -rf {} +
	find . -type d -name .pytest_cache -prune -exec rm -rf {} +

lint:
	flake8 .
	mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

lint-strict:
	flake8 .
	mypy . --strict

test:
	$(PYTHON) -m unittest -v test_fly_in.py
