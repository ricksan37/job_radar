# Common commands, run from the repository root.
DBT := .venv/bin/dbt
PYTHON := .venv/bin/python
FRANCE_TRAVAIL := ../france_data_market/data/raw
STARTUP_ATLAS := ../startup_atlas/export
COMMUNES := ../startup_atlas/data/raw/*/communes.json
DAILY := ../job_radar_data

# dbt 2 runs unit tests locally on DuckDB only behind this experimental flag.
export DBT_ENGINE_EXPERIMENTAL_LOCAL_UNIT_TESTS := true

.PHONY: setup demo build test emails sirene page freshness

setup:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt

# Whole chain on the made-up emails of examples/, up to docs/demo.html.
demo:
	python3 extract/parse_emails.py examples
	$(DBT) build --profiles-dir .
	$(PYTHON) scripts/build_page.py examples

# Same chain, up to data/page.html, on the private emails of data/ and on the
# real files of the two neighbour projects. Both write the same warehouse, so
# the last one run is what it holds.
build:
	python3 extract/parse_emails.py data
	$(DBT) build --profiles-dir . --vars '{data_folder: data, france_travail_folder: $(FRANCE_TRAVAIL), startup_atlas_folder: $(STARTUP_ATLAS), communes_files: $(COMMUNES)}'
	$(PYTHON) scripts/build_page.py data

test:
	$(PYTHON) -m unittest discover tests

# Copy the new alert emails from Gmail. Access is given once, see the script.
emails:
	$(PYTHON) extract/fetch_emails.py data

# Search the employers in SIRENE. Only new names are searched.
sirene:
	python3 extract/search_sirene.py data $(FRANCE_TRAVAIL)

# Get the page of the last daily run, and its data so that `make build` uses the
# same emails. DAILY is the private repository, next to this one.
page:
	git -C $(DAILY) pull
	cp $(DAILY)/data/raw/*.jsonl data/raw/
	open $(DAILY)/data/page.html

# Fails when no alert email came for five days. `make emails` cannot tell a
# broken alert from a quiet day: it says "No new email" for both.
freshness:
	$(DBT) source freshness --profiles-dir . --vars '{data_folder: data}'