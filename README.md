# Icy Seas Standards

Icy Seas Standards is the public registry for scientific data specifications, schemas, vocabularies, conventions, and implementation guidance maintained by Icy Seas Co-Laboratory. The canonical production origin is `https://standards.icyseascolab.io/`. The initial catalog has seven provisional entries. Existing upstream specification text is referenced by commit, and registry publication requires explicit review.

## Run locally

Install Hugo Extended 0.164.0, Node.js 24.5.0, and uv. CI uses uv 0.9.26 and Python 3.13.11. The Python project supports Python 3.12 or later, and uv can install a compatible interpreter.

```sh
make setup
make validate
make test
make serve
```

Open `http://127.0.0.1:1313/`. To refresh after editing, stop the local server and run `make serve` again. `make build` generates and verifies the static site in `.build/public/`. `make generate` materializes the Hugo inputs and JSON endpoints in `.build/generated/`. `make clean` clears build outputs, including any packages staged for review. Preserve staged work you need before cleaning.

## Where the work lives

| Path | Contents |
| --- | --- |
| `data/registry/standards/` | One authoritative YAML record per standard |
| `data/registry/annotations/` | Release notices, errata, migration links, and DOI annotations |
| `publications/drafts/` | Mutable Markdown drafts |
| `publications/releases/` | Versioned and checksum-verified publication packages |
| `schemas/` | JSON Schemas for registry inputs and outputs |
| `registry_tools/` | Python validation, ingestion, publication, generation, and discovery |
| `content/`, `themes/registry/` | Authored pages and Hugo theme |
| `tests/fixtures/` | Isolated fictional release source |
| `.github/workflows/` | Validation, GitHub Pages deployment, and upstream discovery |

## Workflows

- [Register a standard, update a draft, or add an implementation](docs/registry-format.md)
- [Import a GitHub release, approve publication, add a DOI, supersede a standard, or post errata](docs/release-workflow.md)
- [Author a specification](docs/authoring-guide.md) and [assemble a publication package](docs/publication-format.md)
- [Add JSON Schemas](docs/schema-publication.md), [controlled vocabularies](docs/vocabulary-publication.md), or [conformance tests](docs/conformance-guide.md)
- [Deploy to GitHub Pages and configure Cloudflare DNS](docs/deployment.md)
- [Understand generation and preservation](docs/architecture.md) or [troubleshoot and maintain the registry](docs/maintenance.md)

Use `make validate BASE=origin/main` to check immutable packages, reserved identifiers, and lifecycle changes against a protected revision. `python -m registry_tools --help` describes the CLI when the project environment is active. See [governance](GOVERNANCE.md), [contributing](CONTRIBUTING.md), and [security](SECURITY.md) for review policies. The [source license notice](LICENSE) records the pending organizational licensing decision.
