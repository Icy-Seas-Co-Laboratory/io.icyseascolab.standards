"""Generate deterministic Hugo content and public resources from validated inputs."""
import csv
import io
import os
import shutil
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from .io import RegistryError, build_directory, digest, inside, json_bytes, read, yaml_bytes
from .model import latest_stable
from .validate import Resources


def standard_path(standard):
    return f"/standards/{standard['slug']}/"


def citation_files(package, title):
    manifest = package.manifest
    people = manifest.get("authors", [])
    editors = manifest.get("editors", [])
    names = [person["name"] for person in people]
    family = names or [person["name"] for person in editors]
    credit = ", ".join(family) + (" (eds.)" if editors and not names else "") + ". " if family else ""
    year = manifest["published_at"][:4]
    version = manifest["version"]
    uri = package.catalog.base + package.mount
    doi = package.annotation.get("doi", manifest.get("doi"))
    plain = manifest.get("citation", f"{credit}({year}). {title} (version {version}). {uri}")
    if doi:
        plain += f" https://doi.org/{doi}"
    files = {"citation.txt": (plain + "\n").encode()}
    is_dataset = any(resource["type"] == "vocabulary" for resource in package.resources)
    if people and is_dataset:
        cff_people = [
            {"name": person["name"], **{key: person[key] for key in ("orcid", "affiliation") if key in person}}
            for person in people
        ]
        cff = {"cff-version": "1.2.0", "message": "Cite the version of the specification you used.",
               "title": title, "version": version, "date-released": manifest["published_at"],
               "type": "dataset",
               "url": uri, "commit": manifest["source"]["commit"], "authors": cff_people}
        if doi:
            cff["doi"] = doi
        files["citation.cff"] = yaml_bytes(cff)
    def bib_escape(value):
        replacements = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "&": r"\&",
                        "%": r"\%", "_": r"\_", "#": r"\#", "$": r"\$"}
        return "".join(replacements.get(char, char) for char in value.replace("\n", " "))
    fields = {"title": title, "year": year, "url": uri, "note": f"Version {version}"}
    fields.update({"doi": doi} if doi else {})
    bib_fields = [f"  {key} = {{{bib_escape(value)}}}" for key, value in fields.items()]
    for key, group in (("author", people), ("editor", editors)):
        if group:
            names_bib = " and ".join("{" + bib_escape(person["name"]) + "}" for person in group)
            bib_fields.append(f"  {key} = {{{names_bib}}}")
    key = manifest["standard_id"] + "-" + version
    files["citation.bib"] = ("@misc{" + key + ",\n" + ",\n".join(bib_fields) + "\n}\n").encode()
    ris = [("TY", "RPRT"), ("TI", title), ("PY", year), ("ET", version), ("UR", uri)]
    ris.extend(("AU", person["name"]) for person in people)
    ris.extend(("ED", person["name"]) for person in editors)
    if doi:
        ris.append(("DO", doi))
    files["citation.ris"] = ("".join(f"{tag}  - {' '.join(value.splitlines())}\n" for tag, value in ris) + "ER  - \n").encode()
    csl = {"id": key, "type": "report", "title": title, "version": version, "URL": uri,
           "issued": {"date-parts": [[int(v) for v in manifest["published_at"].split("-")]]}}
    for key, group in (("author", people), ("editor", editors)):
        if group:
            csl[key] = [{"literal": person["name"]} for person in group]
    if doi:
        csl["DOI"] = doi
    files["citation.csl.json"] = json_bytes(csl)
    return plain, files


class Output:
    def __init__(self, directory, catalog):
        self.directory = directory
        self.catalog = catalog
        self.paths = set()

    def write(self, group, name, data):
        name = name.lstrip("/")
        key = (group, name.casefold())
        if key in self.paths:
            raise RegistryError(f"Generated output collision: {group}/{name}")
        self.paths.add(key)
        path = inside(self.directory, f"{group}/{name}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def json(self, url, model, value):
        self.catalog.models.check(model, value, url)
        self.write("static", url, json_bytes(value))

    def page(self, filename, title, url, layout, text="", **params):
        meta = {"title": title, "url": url, "layout": layout, **params}
        self.write("content", filename, json_bytes(meta) + text.encode())

    def alias(self, source, target):
        self.page(source.strip("/") + "/redirect.md", "Moved", source, "redirect",
                  destination=target, sitemap={"disable": True})

    def publish_package(self, package, standard, latest):
        version = package.manifest["version"]
        title = package.manifest["title"]
        plain, files = citation_files(package, title)
        citations = {}
        for filename, data in files.items():
            path = package.mount + filename
            self.write("static", path, data)
            citations[filename] = self.catalog.base + path
        self.write("static", package.mount + "specification.md", (package.root / "SPECIFICATION.md").read_bytes())
        for filename in ("publication.yaml", "checksums.sha256"):
            self.write("static", package.mount + filename, (package.root / filename).read_bytes())
        links = {resource["path"].lower(): resource["canonical_path"] for resource in package.resources}
        documents = []
        for resource in package.resources:
            path = inside(package.root, resource["path"])
            destination = resource["canonical_path"]
            self.write("static", destination, path.read_bytes())
            if resource["media_type"] == "text/markdown" and resource["type"] in {
                "release-notes", "conformance", "guidance",
            }:
                segment = {"release-notes": "releases", "conformance": "conformance", "guidance": "guidance"}[resource["type"]]
                slug = standard.get("publication_slug", standard["slug"])
                document_url = f"/{segment}/{slug}/{version}/{path.stem.lower()}/"
                document_title = resource.get("title", path.stem.replace("-", " ").title())
                self.page(document_url.strip("/") + "/_index.md", document_title, document_url, "document",
                          path.read_text(encoding="utf-8"), standard=standard["id"], version=version,
                          release_path=package.mount, package_base=Path(resource["path"]).parent.as_posix(),
                          resource_links=links, content_type=segment, search_scope="current" if latest else "historical")
                documents.append({"label": document_title, "url": document_url})
        for segment, types in (("examples", {"example"}), ("conformance", {"conformance"})):
            entries = [resource for resource in package.resources if resource["type"] in types]
            if entries:
                slug = standard.get("publication_slug", standard["slug"])
                directory = f"/{segment}/{slug}/{version}/"
                label = "Examples" if segment == "examples" else "Conformance resources"
                documents.append({"label": label, "url": directory})
                self.page(directory.strip("/") + "/_index.md", f"{title} · {label}", directory, "resource-list",
                          standard=standard["id"], version=version, entries=entries, release_path=package.mount,
                          content_type=label, publication_status=package.status, notice=package.annotation.get("notice", ""),
                          search_scope="current" if latest else "historical")
        spec_hash = package.hashes["SPECIFICATION.md"]
        record = {
            "manifest": package.manifest, "url": self.catalog.base + package.mount,
            "publication_status": package.status, "channel": package.channel,
            "resources": package.resources, "specification_sha256": spec_hash,
            "annotation": package.annotation, "requirements": package.requirements, "citations": citations,
            "title": title,
        }
        self.json(package.mount + "release.json", "release", record)
        self.page(
            f"releases/{standard['slug']}-{version}.md", f"{title} {version}", package.mount, "release",
            package.specification, standard=standard["id"], version=version, date=package.manifest["published_at"],
            citation=plain, release=record, resource_links=links, documents=documents,
            search_scope="current" if latest else "historical",
            content_type="Specification", publication_status=package.status,
        )
        return record


def vocabulary_exports(output, resources, standards):
    vocabulary_indexes = []
    landing = {}
    for package, resource, vocab in resources.vocabularies:
        slug = vocab["slug"]
        version = package.manifest["version"]
        root = f"/vocabularies/{slug}/{version}/"
        exports = {
            "terms.json": json_bytes(vocab),
            "terms.yaml": yaml_bytes(vocab),
        }
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=["id", "label", "definition", "status"], lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        for term in vocab["terms"]:
            writer.writerow({
                key: "'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value
                for key, value in term.items()
            })
        exports["terms.csv"] = buffer.getvalue().encode()
        uri = output.catalog.base + root
        graph = [{"@id": uri, "@type": "skos:ConceptScheme", "skos:prefLabel": vocab["title"]}]
        for term in vocab["terms"]:
            concept = {"@id": uri + "#" + term["id"], "@type": "skos:Concept",
                       "skos:inScheme": {"@id": uri}, "skos:prefLabel": term["label"],
                       "skos:definition": term["definition"]}
            if term.get("alternative_labels"):
                concept["skos:altLabel"] = term["alternative_labels"]
            if term["status"] == "deprecated":
                concept["owl:deprecated"] = True
            for key in ("broader", "narrower", "related"):
                if key in term:
                    concept["skos:" + key] = [{"@id": uri + "#" + target} for target in term[key]]
            mapping_types = {"exact": "exactMatch", "close": "closeMatch", "broader": "broadMatch",
                             "narrower": "narrowMatch", "related": "relatedMatch"}
            for mapping in term.get("mappings", []):
                concept.setdefault("skos:" + mapping_types[mapping["type"]], []).append({"@id": mapping["uri"]})
            graph.append(concept)
        exports["terms.jsonld"] = json_bytes({"@context": {"skos": "http://www.w3.org/2004/02/skos/core#",
                                                             "owl": "http://www.w3.org/2002/07/owl#"}, "@graph": graph})
        download_links = []
        for filename, data in exports.items():
            target = root + filename
            output.write("static", target, data)
            download_links.append({"label": filename, "url": target, "sha256": digest(data)})
        identifier = package.manifest["standard_id"]
        landing.setdefault(slug, []).append({"version": version, "url": root, "status": package.status})
        current = standards[identifier]["latest"]
        output.page(f"vocabularies/{slug}/{version}/_index.md", vocab["title"], root, "vocabulary",
                    vocabulary=vocab, downloads=download_links, version=version, standard=identifier,
                    content_type="Vocabulary", publication_status=package.status, notice=package.annotation.get("notice", ""),
                    search_scope="current" if current and current["version"] == version else "historical")
        vocabulary_indexes.append({"standard_id": identifier, "version": version, "resource": resource,
                                   "title": vocab["title"], "url": output.catalog.base + root, "exports": download_links})
    for slug, versions in sorted(landing.items()):
        root = f"/vocabularies/{slug}/"
        output.page(f"vocabularies/{slug}/_index.md", next(item["title"] for item in vocabulary_indexes if item["url"].startswith(output.catalog.base + root)),
                    root, "vocabulary-versions", versions=versions, content_type="Vocabulary")
    return vocabulary_indexes


def revision(catalog):
    files = {}
    for path in sorted(catalog.data.rglob("*.yaml")):
        files[path.relative_to(catalog.root).as_posix()] = digest(path.read_bytes())
    for packages in catalog.packages.values():
        for package in packages:
            files[package.mount] = package.hashes
    for identifier, text in catalog.drafts.items():
        files[identifier + "/draft"] = digest(text.encode())
    return digest(json_bytes(files))


def generate(catalog):
    resources = Resources(package for group in catalog.packages.values() for package in group)
    build = build_directory(catalog.root)
    with tempfile.TemporaryDirectory(dir=build) as temp:
        output = Output(Path(temp) / "generated", catalog)
        standards, all_releases, schema_items = {}, [], []
        for identifier, standard in sorted(catalog.standards.items()):
            root = standard_path(standard)
            packages = catalog.packages[identifier]
            versions = sorted((package.summary() for package in packages),
                              key=lambda value: (value["published_at"], value["version"]), reverse=True)
            latest = latest_stable(standard, versions)
            record = {
                **standard, "url": catalog.base + root, "identifier_url": catalog.base + f"/id/{identifier}/",
                "publications": versions, "latest": latest,
                "draft": catalog.base + root + "draft/" if identifier in catalog.drafts else None,
            }
            standards[identifier] = record
            output.json(root + "standard.json", "standard", record)
            output.page(f"standards/{standard['slug']}/_index.md", standard["title"], root, "standard",
                        standard=identifier, search_scope="current", content_type="Standard", publication_status=standard["status"])
            output.alias(f"/id/{identifier}/", root)
            for alias in standard.get("aliases", []):
                output.alias(f"/standards/{alias}/", root)
                output.json(f"/standards/{alias}/standard.json", "standard", record)
                if identifier in catalog.drafts:
                    output.alias(f"/standards/{alias}/draft/", root + "draft/")
            if identifier in catalog.drafts:
                output.page(f"standards/{standard['slug']}/draft.md", standard["title"] + " · Working draft",
                            root + "draft/", "draft", catalog.drafts[identifier], standard=identifier,
                            search_scope="draft", publication_status="working-draft", content_type="Working draft")
            if latest:
                for slug in [standard["slug"], *standard.get("aliases", [])]:
                    output.alias(f"/standards/{slug}/latest/", urlsplit(latest["url"]).path)
            for package in packages:
                version = package.manifest["version"]
                release = output.publish_package(package, standard, latest is not None and latest["version"] == version)
                all_releases.append(release)
                for resource in package.resources:
                    if resource["type"] == "json-schema":
                        schema_items.append({"standard_id": identifier, "version": version, "resource": resource,
                                             "publication_status": package.status})
        all_releases.sort(key=lambda r: (r["manifest"]["published_at"], r["manifest"]["standard_id"],
                                         r["manifest"]["version"]), reverse=True)
        vocabulary_items = vocabulary_exports(output, resources, standards)
        index = {"configuration": catalog.config, "revision": revision(catalog), "standards": list(standards.values())}
        output.json("/registry.json", "registry", index)
        output.json("/releases.json", "releases", all_releases)
        # Public indexes include the same display context as Hugo.
        output.json("/schemas.json", "schemas", schema_items)
        output.json("/vocabularies.json", "vocabularies", vocabulary_items)
        for path in sorted(catalog.models.models):
            output.write("static", f"meta/{path}.schema.json", json_bytes(catalog.models.models[path]))
        output.write("data", "catalog.json", json_bytes({
            **index, "standards_by_id": standards, "releases": all_releases,
            "schemas": schema_items, "vocabularies": vocabulary_items,
        }))
        docs = ["# " + catalog.config["name"], "", f"- [Registry]({catalog.base}/registry.json)",
                f"- [Implementation guidance]({catalog.base}/guidance/)", f"- [Governance]({catalog.base}/governance/)",
                f"- [Schemas]({catalog.base}/schemas.json)", f"- [Vocabularies]({catalog.base}/vocabularies.json)"]
        for release in all_releases:
            docs.extend([f"- [{release['title']} {release['manifest']['version']}]({release['url']})",
                         f"  - [Markdown source]({release['url']}specification.md)"])
        output.write("static", "llms.txt", ("\n".join(docs) + "\n").encode())
        if (catalog.root / "node_modules/mermaid/LICENSE").is_file():
            output.write("static", "licenses/mermaid.txt", (catalog.root / "node_modules/mermaid/LICENSE").read_bytes())
        target = build / "generated"
        if target.is_symlink():
            raise RegistryError("Generated directory cannot be a symlink")
        if target.is_dir():
            shutil.rmtree(target)
        os.rename(output.directory, target)
