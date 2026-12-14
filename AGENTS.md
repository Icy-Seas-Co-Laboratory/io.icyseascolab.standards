# Registry maintenance

- Use the cf CLI when interacting with Cloudflare unless the project has a Wrangler configuration file.
- Keep the static Hugo, Python, and Pagefind architecture. Derive generated content from authoritative inputs and preserve deterministic output.
- Preserve identifiers, historical slugs, versioned URLs, and published package bytes. Use administrative annotations for notices, errata, and DOIs. Use new releases for normative corrections.
- Treat upstream releases as review candidates. Publication requires documented maintainer approval.
- Use verified scientific requirements, publication dates, licensing, and citation metadata. Keep unknown fields optional and reserve fictional material for isolated tests.
- Keep confidential inputs, credentials, and private research material out of Git and public artifacts.
- Run make validate, make test, and make build after changes. Compare against the protected base for publication and lifecycle changes.
- Keep imported authoring portable, Hugo unsafe HTML disabled, and schema resolution offline.
