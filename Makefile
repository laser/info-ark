.PHONY: install download-models start stop status test benchmark doctor verify backup offline-test
install:
	@scripts/install
download-models:
	@.venv/bin/python -IB scripts/download.py
start stop status benchmark doctor:
	@bin/info-ark $@
test:
	@.venv/bin/python -B -m unittest discover -s tests -v
verify:
	@scripts/verify
backup:
	@scripts/backup "$(DEST)"
offline-test:
	@scripts/offline-test

.PHONY: library library-install library-verify archive-sources
library:
	@bin/info-ark library
library-install:
	@scripts/library-install
library-verify:
	@.venv/bin/python -IB scripts/library-integrity.py
archive-sources:
	@.venv/bin/python -IB scripts/archive-sources.py --project
