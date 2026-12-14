# Conformance and validation

Add a stable normative requirement anchor to `SPECIFICATION.md`. Describe each conformance class with requirement identifiers. Use a manifest resource of type `conformance` pointing to a YAML or JSON suite validated by `schemas/conformance.schema.json`. Declare fixture files as `example` resources. For valid examples tested directly, set the manifest resource's `schema` field. For negative tests, specify the expected outcome in the suite.

Each test includes an ID, requirement identifier, description, expected outcome, fixture path, and exact JSON Schema URI. Local validation checks for unknown requirement and schema IDs and verifies that every fixture matches its declared outcome. The suite can include report links and limitations. Review `tests/fixtures/example/conformance/suite.yaml` for a complete pair of valid and invalid tests.

Structural validation covers format and constraints. Semantic validation covers meaning and relations. Behavioral validation covers implementation behavior. Scientific validity requires evaluation for the stated scientific use. Register additional reports and tools as links, record their coverage and methods, and review results before publishing claims.
