# Publish a controlled vocabulary

1. Create a JSON or YAML vocabulary conforming to `schemas/vocabulary.schema.json`. Set a stable slug, scope, title, and descriptive metadata.
2. Add term identifiers, labels, definitions, status, and optional units and references. Record broader, narrower, or related terms by term ID. Declare the exact mapping type and the external canonical URI when mapping to a term elsewhere. The supported mapping types are exact, close, broader, narrower, and related.
3. Add the source as a `vocabulary` resource in a release manifest and declare the vocabulary license.
4. Validate and build. Confirm the versioned table in `/vocabularies/SLUG/VERSION/`, including deprecation information and mappings. The HTML page links to JSON, YAML, CSV, and SKOS-compatible JSON-LD. The CSV is a compact label, definition, and status export. JSON and YAML preserve the full source model.
5. Review semantic claims and scientific assumptions before publication. Use a new release to change published definitions.

The synthetic `tests/fixtures/example/vocabularies/widgets.yaml` illustrates relationships and close mappings.
