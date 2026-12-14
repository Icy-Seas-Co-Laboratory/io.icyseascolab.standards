"""Offline resource validation and protected-history checks."""
import subprocess

import jsonschema
from referencing import Registry, Resource
from referencing.exceptions import Unresolvable

from .io import RegistryError, UniqueLoader, inside, read
from .model import tree_files


class Resources:
    def __init__(self, packages):
        self.packages = list(packages)
        self.registry = Registry()
        self.schemas = {}
        self.vocabularies = []
        urls, names = set(), set()
        for package in self.packages:
            for resource in package.resources:
                url = resource["url"].casefold()
                if url in urls:
                    raise RegistryError(f"Duplicate canonical resource: {resource['url']}")
                urls.add(url)
                path = inside(package.root, resource["path"])
                if resource["type"] == "json-schema":
                    self.register_schema(resource, path)
                elif resource["type"] == "vocabulary":
                    vocab = read(path)
                    key = vocab["slug"], package.manifest["version"].casefold()
                    if key in names:
                        raise RegistryError(f"Duplicate vocabulary release: {key}")
                    names.add(key)
                    self.check_vocabulary(path, vocab)
                    self.vocabularies.append((package, resource, vocab))
        self.registry = self.registry.crawl()
        for uri, (schema, _) in self.schemas.items():
            self.check_references(schema, self.registry.resolver(uri), uri)
        for package in self.packages:
            for resource in package.resources:
                path = inside(package.root, resource["path"])
                if resource["type"] == "example" and resource.get("schema"):
                    self.check_instance(path, resource["schema"], "valid")
                if resource["type"] == "conformance":
                    self.check_suite(package, path)

    def register_schema(self, entry, path):
        schema = read(path)
        if not isinstance(schema, dict) or schema.get("$id") != entry["url"] or "$schema" not in schema:
            raise RegistryError(f"{path}: $schema and version-specific $id matching {entry['url']} are required")
        validator = jsonschema.validators.validator_for(schema, default=None)
        if validator is None:
            raise RegistryError(f"{path}: unsupported dialect {schema['$schema']}")
        try:
            validator.check_schema(schema)
        except jsonschema.SchemaError as exc:
            raise RegistryError(f"{path}: invalid JSON Schema: {exc.message}") from exc
        resource = Resource.from_contents(schema)
        entry["dialect"] = schema["$schema"]
        self.registry = self.registry.with_resource(entry["url"], resource)
        self.schemas[entry["url"]] = resource, validator

    def check_references(self, resource, resolver, label):
        schema = resource.contents
        if isinstance(schema, bool):
            return
        for keyword in ("$ref", "$dynamicRef", "$recursiveRef"):
            if keyword not in schema:
                continue
            try:
                resolver.lookup(schema[keyword])
            except Unresolvable as exc:
                raise RegistryError(f"{label}: unresolved offline schema reference {schema[keyword]}") from exc
        for child in resource.subresources():
            if child.id():
                raise RegistryError(f"{label}: nested schema identifiers are unsupported; use local anchors")
            self.check_references(child, resolver, label)

    def check_instance(self, path, uri, expected):
        if uri not in self.schemas:
            raise RegistryError(f"{path}: unknown validation schema {uri}")
        resource, validator = self.schemas[uri]
        result = next(validator(resource.contents, registry=self.registry).iter_errors(read(path)), None)
        if bool(result) != (expected == "invalid"):
            detail = result.message if result else "fixture unexpectedly validates"
            raise RegistryError(f"{path}: expected {expected}: {detail}")

    def check_suite(self, package, path):
        suite = read(path)
        package.catalog.models.check("conformance", suite, path)
        ids = set()
        for entry in suite["tests"] + suite.get("classes", []):
            references = entry.get("requirements", [entry.get("requirement")])
            if entry["id"] in ids or set(references) - set(package.requirements):
                raise RegistryError(f"{path}: duplicate ID or unknown requirement for {entry['id']}")
            ids.add(entry["id"])
        for test in suite["tests"]:
            if test["fixture"] not in package.hashes:
                raise RegistryError(f"{path}: missing fixture {test['fixture']}")
            self.check_instance(inside(package.root, test["fixture"]), test["schema"], test["expected"])

    @staticmethod
    def check_vocabulary(path, vocabulary):
        ids = {term["id"] for term in vocabulary["terms"]}
        if len(ids) != len(vocabulary["terms"]):
            raise RegistryError(f"{path}: duplicate vocabulary term identifier")
        for term in vocabulary["terms"]:
            links = set(term.get("broader", []) + term.get("narrower", []) + term.get("related", []))
            if links - ids or term["id"] in links:
                raise RegistryError(f"{path}: unknown or self-referential term for {term['id']}")
            if term["status"] == "deprecated" and not term.get("deprecation"):
                raise RegistryError(f"{path}: deprecated term {term['id']} needs an explanation")


TRANSITIONS = {
    "proposal": {"working-draft", "withdrawn"},
    "working-draft": {"candidate", "withdrawn"},
    "candidate": {"working-draft", "published", "withdrawn"},
    "published": {"superseded", "retired", "withdrawn"},
    "superseded": {"retired", "withdrawn"},
    "retired": {"withdrawn"},
    "withdrawn": set(),
}


def transition(old, new):
    if old != new and new not in TRANSITIONS[old]:
        raise RegistryError(f"Invalid lifecycle transition {old} → {new}")


def git(root, *args):
    try:
        result = subprocess.run(["git", *args], cwd=root, capture_output=True, check=True, timeout=120)
    except (subprocess.SubprocessError, OSError) as exc:
        detail = getattr(exc, "stderr", b"") or b""
        raise RegistryError(f"Git {args[0]} failed: {detail.decode(errors='replace').strip() or exc}") from exc
    return result.stdout


def history(catalog, revision):
    from yaml import load

    revision = git(catalog.root, "rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode().strip()

    def tracked(prefix):
        stream = git(catalog.root, "ls-tree", "-r", "-z", revision, "--", prefix)
        return [line.split("\t", 1)[1] for line in stream.decode().split("\0") if line]

    def old(path):
        return git(catalog.root, "show", f"{revision}:{path}")

    prefix = "publications/releases/"
    historical = {}
    for name in tracked(prefix):
        if name == prefix + ".gitkeep":
            continue
        package = "/".join(name.split("/")[:4])
        historical.setdefault(package, set()).add(name)
        current = inside(catalog.root, name)
        if not current.is_file() or current.read_bytes() != old(name):
            raise RegistryError(f"Immutable publication file changed or was deleted: {name}")
    for package, files in historical.items():
        if {f"{package}/{name}" for name in tree_files(inside(catalog.root, package))} != files:
            raise RegistryError(f"Immutable publication package changed: {package}")
    for name in tracked("data/registry/standards/"):
        if not name.endswith(".yaml"):
            continue
        previous = load(old(name), Loader=UniqueLoader)
        identifier = previous["id"]
        if identifier not in catalog.standards:
            raise RegistryError(f"Reserved identifier removed: {identifier}")
        current = catalog.standards[identifier]
        try:
            transition(previous["status"], current["status"])
        except RegistryError as exc:
            raise RegistryError(f"{identifier}: {exc}") from exc
        if previous["identifier_status"] == "approved" and current["identifier_status"] != "approved":
            raise RegistryError(f"{identifier}: approved identifier cannot become provisional")
        old_slugs = {previous["slug"], *previous.get("aliases", [])}
        if old_slugs - {current["slug"], *current.get("aliases", [])}:
            raise RegistryError(f"{identifier}: historical slug removed")
        if identifier in {path.split("/")[2] for path in historical} and (
            previous.get("publication_slug", previous["slug"]) != current.get("publication_slug", current["slug"])
            or previous.get("version_scheme", "semver") != current.get("version_scheme", "semver")
            or catalog.config["base_url"] != load(old("data/registry/registry.yaml"), Loader=UniqueLoader)["base_url"]
        ):
            raise RegistryError(f"{identifier}: published URL and version policies are permanent")
    for name in tracked("data/registry/annotations/"):
        if not name.endswith(".yaml"):
            continue
        previous = load(old(name), Loader=UniqueLoader)
        path = inside(catalog.root, name)
        current = read(path) if path.is_file() else {}
        allowed = {"superseded": {"superseded", "withdrawn"}, "withdrawn": {"withdrawn"}}
        if previous.get("publication_status") in allowed and current.get("publication_status") not in allowed[previous["publication_status"]]:
            raise RegistryError(f"Terminal publication status cannot be reversed: {name}")
