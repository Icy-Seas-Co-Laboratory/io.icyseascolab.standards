# Maintenance

## Local checks

Run `make setup` after updating lockfiles. Use `make validate BASE=origin/main` to compare protected history. Build inputs are isolated from authored files and can be recreated. If search shows stale results during preview, rerun `make serve` after stopping the local server. Pagefind needs HTTP and an indexed build.

When validation rejects a published package, compare its tracked version and checksums. Restore the archived bytes for accidental changes. Use a new publication version to revise normative material and an annotation for administrative notices. Preserve copies independently of GitHub.

## Discovery

Set `source.discover: true` on selected public GitHub sources. `make check-upstream` and the scheduled workflow list released tags that lack corresponding registry releases. Review candidates manually. Summaries and artifacts report candidates without opening duplicate issues or publishing them. Repositories with no opted-in source produce an empty discovery report.

## Branding and dependencies

The default identity is a typographic site name and initials favicon. To reuse approved organizational assets, add them to `themes/registry/static/` and update the wordmark in the base layout, favicon link, and accessible text. Keep the exact name available as text. The theme uses system fonts, Hugo's syntax highlighting, and locally installed, locked Pagefind and Mermaid assets. See their upstream license notices and the packaged Mermaid license. Dependency upgrades should update lockfiles, verify Hugo checksums and action pins, and rerun the publication and browser checks.

## Browser verification

Check the production build in a desktop and narrow viewport. Test keyboard focus, the Skip to content link, the mobile menu, theme persistence, catalog filters, and full-text search. The synthetic integration build exercises version selection, historical search, and file downloads. To retain its output for browser checks, run `REGISTRY_TEST_ARTIFACT="$PWD/.build/fixture-site" make test` and serve that directory with Python's HTTP server on a separate port.

Run the optional Chrome checks with Playwright installed under the ignored build directory. Set `REGISTRY_CHROME` to an existing Chrome executable or install the Playwright Chromium browser for the temporary Playwright package.

```sh
make build
REGISTRY_TEST_ARTIFACT="$PWD/.build/fixture-site" make test
npm install --prefix .build/browser playwright@1.56.1
PLAYWRIGHT_MODULE=.build/browser/node_modules/playwright/index.mjs \
  REGISTRY_CHROME=/path/to/chrome node tests/browser.mjs
```
