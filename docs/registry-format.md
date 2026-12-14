# Registry format

The YAML schemas under `schemas/` define the inputs. Use one catalog record per standard under `data/registry/standards/`. The filename matches the slug. Publication history derives from immutable package directories.

## Register a standard

1. Pick an unused ISC identifier and a durable slug in consultation with a maintainer.
2. Copy a small existing record and replace its contents with verified metadata. Set `identifier_status: provisional` and `status: proposal`.
3. Add a scope, domain, keywords, and recorded maintainer. Use null or omit fields when information is unavailable. When approved, record that decision in review and set `identifier_status: approved`.
4. Run `make validate` and `make build`, then review the landing page and `standard.json`.

Identifiers and aliases stay reserved. Record ORCID and ROR as HTTPS URIs. Put funding, related publications, governance resources, implementations, and conformance resources in their designated link lists. Specify licenses by category with SPDX identifiers or a `LicenseRef-…` backed by included licensing text.

## Update working text

1. Add reviewed Markdown to `publications/drafts/ISC-NNNN/SPECIFICATION.md`.
2. Move the standard through the documented lifecycle when its maturity changes.
3. Build the landing page and check its working draft link. The draft is mutable and uses a separate search scope.

## Add an implementation

Add an entry to `implementations` with a label, project URL, and scope. Link an implementation report if one exists. Include which version it targets and use evidence before asserting compatibility. The `relationships` field accepts typed internal ISC targets or external HTTPS URIs. Use the optional `version` field when an internal relationship targets a specific release. Provide an evidence link for `compatible-with` and `maps-to`.

To rename a published standard's slug, retain the original slug as `publication_slug`, add the old landing slug to `aliases`, and rename the YAML file. Changes that lose reserved aliases or rewrite versioned path policies fail protected-history validation.
