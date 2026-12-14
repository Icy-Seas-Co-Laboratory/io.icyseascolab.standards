"""Validate local HTML links, anchor targets, and the static artifact."""
import json
import posixpath
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .io import RegistryError


class Document(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.links, self.anchors = [], set()
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if values.get("id"):
            self.anchors.add(values["id"])
        if tag == "a" and values.get("name"):
            self.anchors.add(values["name"])
        for attribute in ("href", "src", "action"):
            if values.get(attribute) and tag not in {"base"}:
                self.links.append(values[attribute])


def check_links(root, base):
    root = Path(root)
    expected = ["index.html", "registry.json", "schemas.json", "releases.json", "vocabularies.json",
                "llms.txt", "sitemap.xml", "releases/index.xml", "404.html", "pagefind/pagefind.js"]
    missing = [path for path in expected if not (root / path).is_file()]
    if missing:
        raise RegistryError(f"Static deployment files missing: {', '.join(missing)}")
    files = {path.relative_to(root).as_posix(): path for path in root.rglob("*") if path.is_file()}
    parsed = {name: Document(path) for name, path in files.items() if path.suffix == ".html"}
    errors = []
    for name, document in parsed.items():
        for link in document.links:
            target = urlsplit(link)
            if target.scheme and target.scheme not in {"http", "https", "mailto", "tel", "data"}:
                errors.append(f"{name}: unsafe URI scheme in {link}")
                continue
            if target.scheme in {"mailto", "tel", "data"} or target.netloc and target.netloc != urlsplit(base).netloc:
                continue
            path = unquote(target.path)
            if not path:
                resolved = name
            else:
                resolved = posixpath.normpath(posixpath.join(posixpath.dirname(name), path)).lstrip("/")
                if resolved in {"", "."}:
                    resolved = "index.html"
                if resolved not in files:
                    resolved = resolved.rstrip("/") + "/index.html"
            if resolved not in files or (
                target.fragment and resolved in parsed and unquote(target.fragment) not in parsed[resolved].anchors
            ):
                errors.append(f"{name}: {link}")
    if errors:
        raise RegistryError("Broken internal links:\n" + "\n".join(sorted(set(errors))))
    for name, path in files.items():
        if path.is_symlink() or any(part.startswith(".") for part in Path(name).parts):
            raise RegistryError(f"Unexpected deployment file: {name}")
    for standard in json.loads(files["registry.json"].read_text())["standards"]:
        path = urlsplit(standard["url"]).path.strip("/")
        if f"{path}/index.html" not in files or not files.get(f"{path}/standard.json"):
            raise RegistryError(f"Missing generated standard: {standard['id']}")
