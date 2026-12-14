# Deploy to GitHub Pages

1. The [source repository](https://github.com/Icy-Seas-Co-Laboratory/io.icyseascolab.standards) publishes from `main`. The registry configuration links to this repository.
2. Protect `main` and require registry validation and maintainer review. Disable force pushes and deletions. Require review of changes to workflow code and publication policies. Review exceptions through the hosting administrator before publication.
3. In repository **Settings → Pages**, choose **GitHub Actions** as the deployment source. Create or restrict the `github-pages` environment to the publication branch. A push to `main` or a manual run of **Publish GitHub Pages** on `main` builds and validates the site. The deployment waits for approval in the `github-pages` environment.
4. Verify the domain in the organization or account's Pages settings using the TXT record name and value GitHub supplies. Keep the verification record. Then add `standards.icyseascolab.io` under the repository's custom domain setting. The Actions deployment uses that setting. A checked-in CNAME file is unnecessary. [GitHub domain verification](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/verifying-your-custom-domain-for-github-pages), [GitHub custom domain setup](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site)
5. In Cloudflare DNS, create a CNAME named `standards` in `icyseascolab.io` targeting `icy-seas-co-laboratory.github.io`, with proxy status set to DNS only. Check that existing records at that host do not conflict, then use the cf CLI example below. Keep proxying and CNAME flattening off for this subdomain while GitHub checks DNS and provisions its certificate. A proxied answer can hide the origin target during verification or certificate troubleshooting. [Cloudflare proxy behavior](https://developers.cloudflare.com/dns/proxy-status/), [Cloudflare CNAME verification troubleshooting](https://developers.cloudflare.com/dns/manage-dns-records/troubleshooting/cname-domain-verification/)
6. Check DNS with `dig +short CNAME standards.icyseascolab.io` and compare the result with the Pages target. Verify the TXT challenge using the exact DNS name provided by GitHub. Once Pages has issued the certificate, enable **Enforce HTTPS**. Confirm that the canonical HTTPS site, RSS feed, `registry.json`, and a standard's permanent ID URL open correctly. If certificate issuance stalls, check the CNAME, conflicting records, and any CAA limits before retrying. [GitHub Pages HTTPS](https://docs.github.com/en/pages/getting-started-with-github-pages/securing-your-github-pages-site-with-https)
7. Add a link from the organizational website to the registry after the canonical domain is serving successfully.

The site emits root-relative navigation for the custom domain. Use the local server for preview before configuring the canonical domain. GitHub Pages does not expose arbitrary response-header configuration, so the site relies on static URLs and HTML metadata for compatibility and indexing.

With a Cloudflare CLI profile authorized to edit the zone, preview the CNAME request and remove `--dry-run` once the target is confirmed.

```sh
cf dns records create --zone icyseascolab.io --dry-run \
  --body '{"type":"CNAME","name":"standards.icyseascolab.io","content":"icy-seas-co-laboratory.github.io","proxied":false,"ttl":1}'
```
