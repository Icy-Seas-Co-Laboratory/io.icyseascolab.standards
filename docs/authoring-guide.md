# Authoring a specification

Use plain Markdown headings for abstract, scope, document status, terminology, normative and informative references, data model, serialization, requirements, conformance classes, examples, security, scientific and implementation considerations, change history, references, and acknowledgments. Include the sections needed to communicate the specification clearly.

Use [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119) and [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174) when the document adopts their keyword conventions. Use uppercase MUST, MUST NOT, SHOULD, SHOULD NOT, and MAY for their normative meanings. Describe the domain and scope of each requirement and assign a stable requirement anchor.

```markdown
### Requirement title {#FIXTURE-REQ-001}

Write the normative requirement here.

The implementation guidance discusses [FIXTURE-REQ-001](#FIXTURE-REQ-001).

> [!NOTE]
> Informative explanation.

> [!WARNING]
> Limit or risk the implementer needs to understand.
```

Use a separate requirement ID for a normative recommendation where it needs independent testing. Use definition lists for terminology, footnotes for short references, and ordinary links for standards, citations, schema files, and release resources. In a package, use local relative paths for declared files and canonical paths for cross-standard references. Use titled standalone images for figures and captions. Raster images can travel with a package. Mermaid flowcharts in fenced `mermaid` blocks render locally when scripts are enabled, with the source visible as a fallback. Use fenced code blocks with a language for syntax highlighting. Mathematical notation can use Unicode and code spans, and print-ready formulas can be included in a labeled image. A typesetting engine can be added if a real specification needs it.

See [the synthetic example](../tests/fixtures/example/SPECIFICATION.md) for combined authoring features. Hugo ignores raw HTML, and imported specifications cannot invoke Hugo shortcodes.
