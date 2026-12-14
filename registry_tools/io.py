"""Strict local data and path handling."""
import hashlib
import json
import re
from pathlib import Path, PurePosixPath

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource


class RegistryError(ValueError):
    """Invalid registry input or inconsistent publication state."""


class UniqueLoader(yaml.SafeLoader):
    pass


UniqueLoader.yaml_implicit_resolvers = {
    key: [(tag, regex) for tag, regex in resolvers if tag != "tag:yaml.org,2002:timestamp"]
    for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def unique_pairs(pairs):
    values = {}
    for key, value in pairs:
        if not isinstance(key, str) or key in values:
            raise RegistryError(f"Invalid or duplicate mapping key {key!r}")
        values[key] = value
    return values


UniqueLoader.add_constructor(
    "tag:yaml.org,2002:map",
    lambda loader, node: unique_pairs(loader.construct_pairs(node, deep=True)),
)


def yaml_bytes(data):
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=True).encode()


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def read(path):
    try:
        raw = path.read_text(encoding="utf-8")
        if path.suffix == ".json":
            return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=reject_constant)
        # Aliases can create recursive structures or unexpectedly expand small files.
        if any(isinstance(token, (yaml.AliasToken, yaml.AnchorToken)) for token in yaml.scan(raw)):
            raise RegistryError("YAML aliases and anchors are disabled")
        return yaml.load(raw, Loader=UniqueLoader)
    except (UnicodeError, OSError, ValueError, yaml.YAMLError) as exc:
        raise RegistryError(f"{path}: {exc}") from exc


def reject_constant(value):
    raise RegistryError(f"Invalid JSON constant {value}")


def relative(value):
    parsed = PurePosixPath(value)
    if (
        not re.fullmatch(r"[A-Za-z0-9._+/-]+", value)
        or parsed.is_absolute()
        or any(part in {".", ".."} or part.startswith(".") for part in parsed.parts)
        or str(parsed) != value
    ):
        raise RegistryError(f"Unsafe relative path {value!r}")
    return parsed


def inside(root, value):
    root = Path(root)
    if root.is_symlink():
        raise RegistryError(f"Symlink is forbidden: {root}")
    current = root
    for part in relative(value).parts:
        current /= part
        if current.is_symlink():
            raise RegistryError(f"Symlink is forbidden: {current}")
    return current


def digest(data):
    return hashlib.sha256(data).hexdigest()


SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schemas"


class Models:
    def __init__(self):
        self.models = {path.name.split(".")[0]: read(path) for path in sorted(SCHEMA_DIR.glob("*.schema.json"))}
        self.registry = Registry().with_resources(
            (schema["$id"], Resource.from_contents(schema)) for schema in self.models.values()
        )
        self.formats = FormatChecker()
        for schema in self.models.values():
            Draft202012Validator.check_schema(schema)

    def check(self, name, data, label):
        validator = Draft202012Validator(self.models[name], registry=self.registry, format_checker=self.formats)
        error = next(validator.iter_errors(data), None)
        if error:
            raise RegistryError(f"{label}{error.json_path[1:]}: {error.message}")


def build_directory(root):
    directory = root / ".build"
    if directory.is_symlink():
        raise RegistryError("Build directory cannot be a symlink")
    directory.mkdir(exist_ok=True)
    return directory
