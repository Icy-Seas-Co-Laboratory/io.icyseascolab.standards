# Proposed governance

Maintainers of Icy Seas Co-Laboratory review and approve this policy. The registry organizes specifications for scientific data, computation, interchange, and interoperability. Editorial ownership rests with the recorded maintainers of each standard. Maintain a public record of decisions, affiliations, attribution, and relevant conflicts of interest.

## Identifier and URL policy

Assign each ISC identifier explicitly. Maintain a provisional entry until the identifier is approved. Preserve the identifier through title changes, retirement, and withdrawal, and keep a record of the approval. Preserve `/id/ISC-XXXX/` as a lookup for the current landing page. When a slug changes, add its prior slug to the aliases and preserve the original publication slug once releases exist. Versioned HTML, Markdown, schemas, and machine metadata retain their canonical paths. Static aliases provide a canonical link, a redirect, and a fallback link. The /latest/ path follows the highest eligible semantic version, or the latest dated release under an alternative scheme. It appears when a stable, published release is available. /draft/ reflects current working text when supplied.

## Proposals and review

Submit a proposal with scope, motivation, responsible maintainers, existing standards considered, related software, and expected interoperability outcomes. The lifecycle begins with a proposal, proceeds through working draft and candidate, and reaches publication after explicit review. A candidate can return to draft for revision. Published standards may be superseded, retired, or withdrawn. Drafts may coexist with stable publications.

Review implementation feasibility, clarity of normative requirements, data governance, preservation, licensing, accessibility, scientific assumptions, and evidence. Seek external scientific and implementation review where appropriate. Record substantive feedback and conflicts of interest. A designated maintainer records approval in a review linked by the publication manifest. An upstream release is a candidate for registry review.

## Release and preservation

Assign MAJOR for incompatible changes, MINOR for compatible additions, and PATCH for compatible corrections. Pre-release versions identify candidates for evaluation. Standards with calendar or external version schemes declare that scheme before publication and label each release channel explicitly.

Keep each release package immutable. Correct normative content with a new version. Record errata, deprecation, supersession, withdrawal, and DOIs in separate administrative records. Preserve withdrawn and superseded versions with explanatory notices. Archive approved packages independently and record their source commit and SHA-256 checksums. A checksum verifies bytes against a recorded digest. A separate signature or trusted provenance record can establish authorship. Repository administrators and hosting operators can alter hosted history, so independent archival provides an additional preservation record.

## Contributions

Contributors may open proposals, amendments, editorial corrections, schema and interoperability reports, vocabulary suggestions, and implementation reports. Include the standard and exact version for versioned work. Attribute contributors using supplied names and identifiers and report funding when documented. Distinguish structural, semantic, and behavioral conformance from scientific validity. See [conformance and validation](/conformance/).

## Licensing

Proposed defaults are CC BY 4.0 for written specifications, MIT or Apache-2.0 for registry code, an explicitly declared permissive schema license, and CC0 or CC BY 4.0 for vocabularies as appropriate. Maintainers approve licensing before release. Declare licenses by resource category, including examples and any reference code. Preserve original third-party terms and document attribution. Registry inclusion does not grant additional licensing rights.
