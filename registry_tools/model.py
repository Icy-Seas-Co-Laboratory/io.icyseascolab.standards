"""Authoritative registry, version policies, and immutable packages."""
import re
from pathlib import Path
from urllib.parse import urlsplit

from .io import Models, RegistryError, digest, inside, read, relative

SEMVER = re.compile(
    r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
)
REQUIREMENT = re.compile(r"^#{2,6}\s+.*\{#([A-Z][A-Z0-9-]*-REQ-[0-9]+)\}\s*$", re.M)
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
SAFE_ROOTS = {
    "json-schema": "schemas", "vocabulary": "vocabularies", "example": "examples",
    "conformance": "conformance", "guidance": "guidance",
}
MEDIA = {
    ".json": {"application/json", "application/schema+json", "application/ld+json"},
    ".md": {"text/markdown"}, ".yaml": {"application/yaml"}, ".yml": {"application/yaml"},
    ".csv": {"text/csv"}, ".txt": {"text/plain"}, ".cff": {"application/yaml"},
    ".png": {"image/png"}, ".jpeg": {"image/jpeg"}, ".jpg": {"image/jpeg"}, ".webp": {"image/webp"},
    ".pdf": {"application/pdf"}, "": {"text/plain"},
}
LICENSE_KEYS = {
    "json-schema": "schemas", "vocabulary": "vocabularies", "example": "examples",
    "asset": "assets", "guidance": "documentation", "conformance": "documentation",
}
RESERVED = {"latest", "draft", "standard.json", "index.html"}


def semver(version):
    match = SEMVER.fullmatch(version)
    if not match or any(len(part) > 1 and part.isdecimal() and part.startswith("0")
                        for part in (match[4] or "").split(".")):
        raise RegistryError(f"Invalid semantic version: {version}")
    return tuple(map(int, match.groups()[:3])), match[4]


def channel(standard, manifest):
    version = manifest["version"]
    relative(version)
    if "/" in version or version.casefold() in RESERVED or version.endswith(".html"):
        raise RegistryError(f"Reserved version identifier: {version}")
    if standard.get("version_scheme", "semver") == "semver":
        value = "prerelease" if semver(version)[1] else "stable"
        if "channel" in manifest and manifest["channel"] != value:
            raise RegistryError(f"{version}: channel disagrees with semantic version")
        return value
    if "channel" not in manifest:
        raise RegistryError(f"{version}: alternative schemes require an explicit channel")
    return manifest["channel"]


def latest_stable(standard, releases):
    candidates = [r for r in releases if r["publication_status"] == "published" and r["channel"] == "stable"]
    if standard.get("version_scheme", "semver") == "semver":
        key = lambda release: (semver(release["version"])[0], release["published_at"], release["version"])
    else:
        key = lambda release: (release["published_at"], release["version"])
    return max(candidates, default=None, key=key)


def source_markdown(path):
    text = path.read_text(encoding="utf-8")
    if re.search(r"\{\{\s*[<%]", text):
        raise RegistryError(f"{path}: Hugo shortcodes are disabled in publication Markdown")
    return text


def requirements(text):
    lines, fence = [], None
    for line in text.splitlines():
        marker = FENCE.match(line)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = None
        elif marker:
            fence = marker[1]
        else:
            lines.append(line)
    values = REQUIREMENT.findall("\n".join(lines))
    if len(set(values)) != len(values):
        raise RegistryError("Duplicate normative requirement identifier")
    return values


def tree_files(root):
    if root.is_symlink():
        raise RegistryError(f"Symlink is forbidden: {root}")
    paths = []
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        relative(name)
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise RegistryError(f"Unsupported file: {path}")
        if path.is_file():
            paths.append(name)
    if len({p.casefold() for p in paths}) != len(paths):
        raise RegistryError(f"{root}: paths collide on a case-insensitive filesystem")
    return paths


def package_hashes(root):
    paths = tree_files(root)
    return {path: digest(inside(root, path).read_bytes()) for path in paths if path != "checksums.sha256"}


def checksum_text(hashes):
    return "".join(f"{value}  {name}\n" for name, value in hashes.items())


def release_path(standard, version):
    return f"/standards/{standard.get('publication_slug', standard['slug'])}/{version}/"


class Package:
    def __init__(self, catalog, root, standard, manifest, annotation=None):
        self.catalog = catalog
        self.root = root
        self.standard = standard
        self.manifest = manifest
        self.annotation = annotation or {}
        catalog.models.check("publication-manifest", manifest, root / "publication.yaml")
        catalog.models.check("annotation", self.annotation, f"{root}: annotation")
        if manifest["standard_id"] != standard["id"] or standard["identifier_status"] != "approved":
            raise RegistryError(f"{root}: exact standard identifier and maintainer-approved identifier required")
        self.channel = channel(standard, manifest)
        self.mount = release_path(standard, manifest["version"])
        self.status = self.annotation.get("publication_status", "published")
        if self.status != "published" and not self.annotation.get("notice"):
            raise RegistryError(f"{root}: {self.status} releases require an explanatory notice")
        self.hashes = package_hashes(root)
        checkfile = inside(root, "checksums.sha256")
        if not checkfile.is_file() or checkfile.read_text() != checksum_text(self.hashes):
            raise RegistryError(f"{root}: missing or inconsistent checksums.sha256")
        expected = {"publication.yaml", "SPECIFICATION.md"}
        self.resources = []
        if not manifest["licenses"].get("specification"):
            raise RegistryError(f"{root}: specification license required")
        for entry in manifest["resources"]:
            path, kind, media = entry["path"], entry["type"], entry["media_type"]
            location = inside(root, path)
            if path in expected or path not in self.hashes:
                raise RegistryError(f"{root}: missing or duplicate resource {path}")
            if media not in MEDIA.get(location.suffix.lower(), set()):
                raise RegistryError(f"{location}: unsupported media type {media}")
            if kind in LICENSE_KEYS and not manifest["licenses"].get(LICENSE_KEYS[kind]):
                raise RegistryError(f"{location}: declare {LICENSE_KEYS[kind]} license")
            if kind == "json-schema" and media != "application/schema+json":
                raise RegistryError(f"{location}: declare application/schema+json")
            if kind in {"vocabulary", "conformance"} and location.suffix not in {".yaml", ".yml", ".json"}:
                raise RegistryError(f"{location}: expected YAML or JSON")
            if kind == "example" and "schema" in entry and media != "application/json":
                raise RegistryError(f"{location}: schema-validated examples must use JSON")
            expected.add(path)
            stable_slug = standard.get("publication_slug", standard["slug"])
            version = manifest["version"]
            segment = SAFE_ROOTS.get(kind)
            if segment == "vocabularies":
                vocabulary = read(location)
                catalog.models.check("vocabulary", vocabulary, location)
                prefix = f"/vocabularies/{vocabulary['slug']}/{version}/"
            else:
                prefix = f"/{segment}/{stable_slug}/{version}/" if segment else self.mount
            default_path = path.split("/", 1)[1] if segment and path.startswith(segment + "/") else path
            if kind == "vocabulary":
                prefix += "source/"
            canonical_path = entry.get("canonical_path", prefix + default_path)
            if not canonical_path.startswith(prefix):
                raise RegistryError(f"{location}: canonical path must begin with {prefix}")
            relative(canonical_path[1:])
            if Path(canonical_path).suffix.lower() != location.suffix.lower():
                raise RegistryError(f"{location}: canonical path must preserve the file extension")
            if any(part.casefold() == "index.html" for part in canonical_path.split("/")):
                raise RegistryError(f"{location}: index.html is reserved")
            if canonical_path.removeprefix(self.mount) in {
                "release.json", "specification.md", "publication.yaml", "checksums.sha256", "citation.txt",
                "citation.bib", "citation.ris", "citation.csl.json", "citation.cff",
            }:
                raise RegistryError(f"{location}: reserved release filename")
            if location.suffix.lower() == ".md":
                source_markdown(location)
            self.resources.append({
                **entry, "canonical_path": canonical_path, "url": catalog.base + canonical_path,
                "sha256": self.hashes[path], "source_file": path,
            })
        if set(self.hashes) != expected:
            raise RegistryError(f"{root}: list every file in the manifest: {sorted(set(self.hashes) ^ expected)}")
        self.specification = source_markdown(inside(root, "SPECIFICATION.md"))
        self.requirements = requirements(self.specification)

    def summary(self):
        return {
            "version": self.manifest["version"], "url": self.catalog.base + self.mount,
            "publication_status": self.status, "channel": self.channel,
            "published_at": self.manifest["published_at"],
        }


class Catalog:
    def __init__(self, root):
        self.root = Path(root)
        self.models = Models()
        self.data = inside(self.root, "data/registry")
        self.config = read(inside(self.data, "registry.yaml"))
        self.models.check("registry-config", self.config, self.data / "registry.yaml")
        self.base = self.config["base_url"].rstrip("/")
        parsed = urlsplit(self.base)
        if parsed.path or parsed.query or parsed.fragment or parsed.username or not parsed.hostname:
            raise RegistryError("Registry base URL must be an HTTPS origin")
        self.standards, self.packages, self.drafts = {}, {}, {}
        claimed_slugs = set()
        directory = inside(self.data, "standards")
        for path in sorted(directory.glob("*.yaml")):
            standard = read(inside(directory, path.name))
            self.models.check("standard-source", standard, path)
            identifier, slug = standard["id"], standard["slug"]
            if identifier in self.standards or path.stem != slug:
                raise RegistryError(f"{path}: duplicate identifier or filename differs from slug")
            aliases = set(standard.get("aliases", []))
            historical = standard.get("publication_slug", slug)
            if historical != slug and historical not in aliases:
                raise RegistryError(f"{path}: historical publication slug must also be an alias")
            slugs = aliases | {slug}
            if slug in aliases or slugs & claimed_slugs or slugs & RESERVED:
                raise RegistryError(f"{path}: duplicate or reserved slug")
            if standard["status"] == "withdrawn" and not standard.get("notice"):
                raise RegistryError(f"{path}: withdrawn standards need a notice")
            claimed_slugs.update(slugs)
            self.standards[identifier] = standard
            self.packages[identifier] = []
        if set(self.config.get("featured", [])) - self.standards.keys():
            raise RegistryError("Featured identifiers must exist")
        relationships = read(inside(self.data, "relationships.yaml"))
        if not isinstance(relationships, dict) or set(relationships) - self.standards.keys():
            raise RegistryError("relationships.yaml must map existing identifiers to relationship lists")
        for identifier, values in relationships.items():
            if not isinstance(values, list):
                raise RegistryError(f"{identifier}: expected a relationship list")
            standard = self.standards[identifier]
            standard["relationships"] = [*standard.get("relationships", []), *values]
        for identifier, standard in self.standards.items():
            draft = inside(self.root, f"publications/drafts/{identifier}/SPECIFICATION.md")
            if draft.is_file():
                self.drafts[identifier] = source_markdown(draft)
        self.load_packages()
        self.check_relationships()

    def load_packages(self):
        annotations = {}
        directory = inside(self.data, "annotations")
        for path in sorted(directory.glob("*/*.yaml")):
            annotation = read(inside(directory, path.relative_to(directory).as_posix()))
            self.models.check("annotation", annotation, path)
            annotations[path.parent.name, path.stem] = annotation
        release_root = inside(self.root, "publications/releases")
        for path in sorted(release_root.iterdir()):
            if path.name == ".gitkeep":
                continue
            if path.name not in self.standards or path.is_symlink() or not path.is_dir():
                raise RegistryError(f"{path}: unknown standard or invalid directory")
            versions = set()
            for release in sorted(path.iterdir()):
                release = inside(path, release.name)
                manifest = read(inside(release, "publication.yaml"))
                package = Package(self, release, self.standards[path.name], manifest,
                                  annotations.pop((path.name, release.name), None))
                if manifest["version"] != release.name or release.name.casefold() in versions:
                    raise RegistryError(f"{release}: version must match directory and be unique")
                versions.add(release.name.casefold())
                self.packages[path.name].append(package)
        if annotations:
            raise RegistryError(f"Annotations refer to missing releases: {sorted(annotations)}")

    def check_relationships(self):
        for identifier, standard in self.standards.items():
            seen = set()
            for relationship in standard.get("relationships", []):
                self.models.check("relationship", relationship, identifier)
                target = relationship["target"]
                version = relationship.get("version")
                key = relationship["type"], target, version
                if key in seen or target == identifier:
                    raise RegistryError(f"{identifier}: duplicate or self relationship {target}")
                seen.add(key)
                if target.startswith("ISC-") and (
                    target not in self.standards or version and not any(
                        p.manifest["version"] == version for p in self.packages[target]
                    )
                ):
                    raise RegistryError(f"{identifier}: unknown relationship target {target} {version or ''}")
                if relationship["type"] in {"compatible-with", "maps-to"} and not relationship.get("evidence"):
                    raise RegistryError(f"{identifier}: {relationship['type']} requires evidence")
            if standard["status"] == "published" and not latest_stable(
                standard, [package.summary() for package in self.packages[identifier]]
            ):
                raise RegistryError(f"{identifier}: published standard requires an eligible stable release")
