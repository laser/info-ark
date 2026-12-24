.DEFAULT_GOAL := help
.PHONY: help install test download-models verify backup offline-test library-install library-verify archive-sources

help:
	@echo 'make install   Run ./install.sh (standard profile)'
	@echo 'make test      Run checks for this installation'
	@echo 'Use info-ark up, info-ark chat or info-ark agent for daily use.'
	@echo 'Full MLX maintenance: download-models verify backup offline-test library-install library-verify archive-sources'

install:
	@./install.sh
test:
	@.venv/bin/python -B -m unittest discover -s tests -v

# Full Apple Silicon recovery and maintenance workflows.
.PHONY: require-mlx
require-mlx:
	@test -x .venv/bin/omlx || { echo 'This target requires the MLX installation. See ./install.sh mlx.' >&2; exit 1; }

download-models: require-mlx
	@.venv/bin/python -IB scripts/download.py
verify offline-test library-install: require-mlx
	@scripts/$@
backup: require-mlx
	@scripts/backup "$(DEST)"
library-verify: require-mlx
	@.venv/bin/python -IB scripts/library-integrity.py
archive-sources: require-mlx
	@.venv/bin/python -IB scripts/archive-sources.py --project
