# Publish a JSON Schema

1. Choose a supported dialect, such as JSON Schema Draft 2020-12, and declare it in `$schema`.
2. Set `$id` to the canonical release-specific schema URL, for example `https://standards.icyseascolab.io/schemas/example/1.0.0/document.schema.json`.
3. Put the file at `schemas/document.schema.json` in the package and list it in the manifest as `type: json-schema` with media type `application/schema+json`. Add its description and declared schema license. Optional explicit paths stay beneath the associated schema release prefix.
4. Use local anchors or fragments for definitions. Cross-file references must be resolvable from published or staged schemas. The validator has no retrieval callback. An unresolved external reference fails validation with the schema URI and reference. Nested independent schema IDs are currently unsupported.
5. Add representative examples and run validation. Verify the versioned URL, dialect, source file, and checksum in the [schema registry](https://standards.icyseascolab.io/schemas/).

Assign matching canonical IDs at the source before publishing. The import preserves source bytes.
