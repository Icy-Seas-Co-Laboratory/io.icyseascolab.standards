# Release workflow

## Import and approve a specification

1. Prepare the source specification, its version, licenses, scope, and conformance evidence. Record the exact Git commit as the provenance of the approved content. If the source keeps a manifest alongside the documents, use it. Otherwise write a registry-side manifest and supply `--manifest`.
2. Obtain approval for the ISC identifier and prepare the publication review. Record an approval reference in the manifest and keep the reviewed source available at the pinned revision. A stable first release transitions the standard from candidate to published when applicable.
3. Stage the reviewed files. The following is illustrative and uses placeholders.

```sh
.venv/bin/python -m registry_tools ingest \
  --standard ISC-NNNN --version 1.0.0 \
  --repository OWNER/UPSTREAM --ref v1.0.0 --commit FULL_GIT_COMMIT \
  --manifest /path/to/publication.yaml --mapping /path/to/mapping.yaml
```

For a local source tree, replace the repository arguments with `--source /path/to/reviewed/snapshot`. Local snapshots and imported release artifacts use the maintainer's attested commit in their manifest. For a TAR or TAR.GZ artifact, use `--archive /path/to/archive.tar.gz` or a GitHub asset URL. Use `--strip-top` for a single wrapper directory. To scope an import to an upstream subdirectory, use `--directory docs/standard`. Remote GitHub source imports resolve the reference through the GitHub API and download its exact commit archive.

The mapping file can identify source files by package destination and constrain included files. Only the manifest-selected files travel into the package.

```yaml
files:
  SPECIFICATION.md: docs/specification.md
include: [docs/*, schemas/*, examples/*]
exclude: [docs/internal/*]
```

4. Review `.build/staged/ISC-NNNN/1.0.0/`. Check exact bytes, provenance, scientific claims, licensing, attribution, and the selected public files. Confirm the approval reference and run the publication command. It places the package under version control for protected review.

```sh
.venv/bin/python -m registry_tools publish \
  --standard ISC-NNNN --version 1.0.0 \
  --approval https://example.org/review/123
make validate
make test
make build
```

5. Open or update the registry pull request. Merge after scientific and editorial review and required CI checks. With Pages enabled, deployment publishes the validated artifact. Verify the stable URL and downloads.

## Add a DOI

Export the exact approved version and deposit it in Zenodo or an equivalent archive. Register or obtain a DOI through the archive or organizational DataCite workflow. Add the bare DOI to `data/registry/annotations/ISC-NNNN/VERSION.yaml`. Use the version URL and DOI when citing the specification. Cite peer-reviewed articles as separate works, and link them through `related_publications` when relevant. The tooling produces plain text, BibTeX, RIS, and CSL JSON while using supplied people and the exact release version. CFF can be included in a reviewed package, and authored vocabulary datasets support generated CFF.

## Supersede a standard

Record `supersedes` and `superseded-by` relationships and evidence on the involved standards. Update lifecycle statuses and add an explanatory notice to affected release annotations with `publication_status: superseded`. Preserve the original package and identifier. Add a migration guide link where available.

## Publish errata or withdraw a version

Add an `errata` list of labeled links to the version's annotation. Correct changed normative text in a new version. For withdrawal, set `publication_status: withdrawn` and provide a public `notice` explaining the reason. The previous canonical page retains its original specification and visible notice, and the latest alias is recalculated.
