# Architecture

YAML catalog entries, draft Markdown, and checked-in immutable packages are the source of truth. Registry annotations sit beside the catalog. Python validates the inputs, resolves references, and writes a deterministic Hugo mount and static outputs. Hugo Extended renders HTML. Pagefind indexes searchable content locally. GitHub Pages serves the resulting artifact.

```text
data/registry/ + publications/ + schemas/
                    |
          Python validation and generation
                    |
           .build/generated/ + content/
                    |
              Hugo + Pagefind
                    |
                 .build/public/
```

The build requires no upstream fetch. Import candidates are retrieved explicitly into temporary staging and reviewed before publication. JSON Schema references resolve offline. Deployment only includes the static mount, authored site content, and selected frontend assets. Repository source, test fixtures, and staging directories remain outside the deploy artifact.

The registry JSON exposes a SHA-256 content revision derived from authoritative metadata, drafts, and package checksums. Release manifests, checksummed source files, and immutable schema identifiers describe the archived publication. The "current" registry combines those files with status, DOI, errata, and citation annotations. The public release JSON exposes the original manifest and the current annotation separately.

Versioned specification paths use the publication slug. When the landing slug changes, preserve the publication slug and reserve all previous landing slugs as aliases. An identifier URL resolves to the current landing page. The latest alias follows an eligible stable version and is omitted when no stable version qualifies. Alias HTML has a canonical tag, a noindex directive, and a manual link.
