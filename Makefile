PYTHON := .venv/bin/python
REGISTRY := $(PYTHON) -m registry_tools
export PYTHONUTF8 := 1

.PHONY: setup validate generate build serve test check-links clean check-upstream
setup:
	uv sync --locked --no-install-project
	npm ci

validate:
	$(REGISTRY) validate $(if $(BASE),--base "$(BASE)")

generate:
	$(REGISTRY) generate

build:
	$(REGISTRY) build

serve: build
	$(PYTHON) -m http.server --bind 127.0.0.1 --directory .build/public 1313

test:
	$(PYTHON) -m unittest discover -v

check-links:
	$(REGISTRY) check-links .build/public

clean:
	rm -rf .build

check-upstream:
	$(REGISTRY) check-upstream
