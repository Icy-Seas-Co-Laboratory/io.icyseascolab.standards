"""Stage explicitly selected files and admit reviewed immutable packages."""
import contextlib
import fnmatch
import json
import os
import re
import shutil
import tarfile
import tempfile
from pathlib import Path, PurePosixPath
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .io import RegistryError, build_directory, inside, read, relative, yaml_bytes
from .model import Package, checksum_text, package_hashes
from .validate import Resources

MAX_BYTES = 50 * 1024 * 1024
MAX_MEMBERS = 20_000
GITHUB = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
COMMIT = re.compile(r"[a-f0-9]{40}")
TRUSTED_HOSTS = {"api.github.com", "codeload.github.com", "github.com",
                 "objects.githubusercontent.com", "release-assets.githubusercontent.com"}


def safe_url(url):
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname not in TRUSTED_HOSTS
        or parsed.username or parsed.password or parsed.port is not None):
        raise RegistryError("Remote imports are restricted to HTTPS GitHub sources")


class GitHubRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        safe_url(new_url)
        return super().redirect_request(request, fp, code, message, headers, new_url)


def github_read(url):
    safe_url(url)
    request = Request(url, headers={"User-Agent": "icyseas-standards-registry"})
    with build_opener(GitHubRedirect).open(request, timeout=30) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise RegistryError("Download exceeds the publication size limit")
    return data


def extract_tar(archive, output, strip_top=False):
    output.mkdir()
    members, total, wrapper = set(), 0, None
    with tarfile.open(archive, "r:*") as bundle:
        for member in bundle:
            if len(members) >= MAX_MEMBERS:
                raise RegistryError("Archive exceeds the member limit")
            name = member.name.rstrip("/")
            path = PurePosixPath(name)
            if not name or path.is_absolute() or ".." in path.parts or str(path) != name or any(
                ord(char) < 32 or char in "\\:" for char in name
            ):
                raise RegistryError(f"Unsafe archive path: {name!r}")
            if strip_top:
                if wrapper is None:
                    wrapper = path.parts[0]
                if path.parts[0] != wrapper:
                    raise RegistryError("Expected a single top-level archive directory")
            key = str(path).casefold()
            if key in members or not (member.isfile() or member.isdir()):
                raise RegistryError(f"Unsupported or duplicate archive member: {name}")
            members.add(key)
            total += member.size
            if total > MAX_BYTES or member.size < 0:
                raise RegistryError("Extracted archive exceeds the publication size limit")
            parts = path.parts[1:] if strip_top else path.parts
            if not parts and member.isdir():
                continue
            target = output.joinpath(*parts)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with bundle.extractfile(member) as source, target.open("xb") as destination:
                    shutil.copyfileobj(source, destination)


def select_standard(catalog, value):
    for standard in catalog.standards.values():
        if value in {standard["id"], standard["slug"]}:
            return standard
    raise RegistryError(f"Unknown standard: {value}")


def copy_selected(source, target, manifest, mapping):
    names = ["SPECIFICATION.md", *(entry["path"] for entry in manifest["resources"])]
    files = mapping.get("files", {})
    includes, excludes = mapping.get("include", ["*"]), mapping.get("exclude", [])
    if not isinstance(files, dict) or any(not isinstance(path, str) for path in files.values()):
        raise RegistryError("Mapping files must map publication paths to relative source paths")
    if not all(isinstance(group, list) and all(isinstance(pattern, str) for pattern in group)
               for group in (includes, excludes)):
        raise RegistryError("Include and exclude rules must be lists of glob strings")
    if set(files) - set(names):
        raise RegistryError("Mappings may only target declared publication resources")
    total = 0
    if len(names) > MAX_MEMBERS:
        raise RegistryError("Publication exceeds the member limit")
    for name in names:
        origin = files.get(name, name)
        if not any(fnmatch.fnmatchcase(origin, pattern) for pattern in includes) or any(
            fnmatch.fnmatchcase(origin, pattern) for pattern in excludes
        ):
            raise RegistryError(f"Declared resource is outside inclusion rules: {origin}")
        original = inside(source, origin)
        if not original.is_file():
            raise RegistryError(f"Missing publication input: {original}")
        total += original.stat().st_size
        if total > MAX_BYTES:
            raise RegistryError("Publication exceeds the size limit")
        destination = inside(target, name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream, original.open("rb") as contents:
            shutil.copyfileobj(contents, stream)


def get_source(arguments, work):
    if arguments.source:
        return Path(arguments.source).absolute(), {}
    archive = work / "archive.tar"
    provenance = {}
    if arguments.repository:
        if not GITHUB.fullmatch(arguments.repository) or not arguments.ref:
            raise RegistryError("Expected a GitHub OWNER/REPOSITORY and --ref")
        api = f"https://api.github.com/repos/{arguments.repository}"
        commit = json.loads(github_read(f"{api}/commits/{quote(arguments.ref, safe='')}"))["sha"]
        if not COMMIT.fullmatch(commit):
            raise RegistryError("GitHub did not return a full commit identifier")
        if arguments.commit and commit != arguments.commit:
            raise RegistryError("Resolved revision differs from --commit")
        url = f"https://codeload.github.com/{arguments.repository}/tar.gz/{commit}"
        provenance = {"repository": f"https://github.com/{arguments.repository}", "commit": commit, "archive": url}
        archive.write_bytes(github_read(url))
    else:
        if arguments.archive.startswith("https://"):
            archive.write_bytes(github_read(arguments.archive))
            provenance = {"archive": arguments.archive}
        else:
            archive = Path(arguments.archive)
    source = work / "source"
    extract_tar(archive, source, strip_top=bool(arguments.repository or arguments.strip_top))
    return source, provenance


@contextlib.contextmanager
def publication_lock(catalog, standard, version):
    root = build_directory(catalog.root)
    lock = inside(root, f"locks/{standard['id']}-{version}")
    lock.parent.mkdir(exist_ok=True)
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise RegistryError(f"Publication operation is already running: {lock}") from exc
    try:
        yield root
    finally:
        lock.rmdir()


def verified_package(catalog, path, standard, manifest):
    package = Package(catalog, path, standard, manifest)
    other = [item for group in catalog.packages.values() for item in group
             if (item.manifest["standard_id"], item.manifest["version"]) !=
             (manifest["standard_id"], manifest["version"])]
    Resources([*other, package])
    return package


def unchanged(target, package):
    if not target.exists():
        return False
    if package_hashes(target) != package.hashes or (
        inside(target, "checksums.sha256").read_text() != checksum_text(package.hashes)
    ):
        raise RegistryError(f"Version already exists with different content: {target}")
    return True


def ingest(catalog, arguments):
    standard = select_standard(catalog, arguments.standard)
    version = arguments.version
    relative(version)
    if "/" in version:
        raise RegistryError("Version must be a single path segment")
    suffix = f"{standard['id']}/{version}"
    with publication_lock(catalog, standard, version) as build:
        with tempfile.TemporaryDirectory(dir=build) as temporary:
            work = Path(temporary)
            source, provenance = get_source(arguments, work)
            if arguments.directory:
                source = inside(source, arguments.directory)
            manifest_file = Path(arguments.manifest) if arguments.manifest else inside(source, "publication.yaml")
            manifest = read(manifest_file)
            if isinstance(manifest, dict):
                manifest.setdefault("title", standard["title"])
            catalog.models.check("publication-manifest", manifest, manifest_file)
            if manifest["version"] != version:
                raise RegistryError("Manifest version differs from --version")
            for key, value in provenance.items():
                declared = manifest["source"].get(key)
                if declared and declared.removesuffix(".git") != value.removesuffix(".git"):
                    raise RegistryError(f"Manifest provenance differs from import: {key}")
                manifest["source"][key] = value
            if arguments.directory:
                manifest["source"]["directory"] = arguments.directory
            if arguments.commit and manifest["source"]["commit"] != arguments.commit:
                raise RegistryError("Manifest commit differs from --commit")
            mapping = read(Path(arguments.mapping)) if arguments.mapping else {}
            if not isinstance(mapping, dict) or set(mapping) - {"files", "include", "exclude"}:
                raise RegistryError("Import mapping accepts files, include, and exclude fields")
            staged = work / "package"
            staged.mkdir()
            copy_selected(source, staged, manifest, mapping)
            (staged / "publication.yaml").write_bytes(yaml_bytes(manifest))
            (staged / "checksums.sha256").write_text(checksum_text(package_hashes(staged)), encoding="utf-8")
            package = verified_package(catalog, staged, standard, manifest)
            published = inside(catalog.root, f"publications/releases/{suffix}")
            if unchanged(published, package):
                return published
            output = inside(build, f"staged/{suffix}")
            if not unchanged(output, package):
                output.parent.mkdir(parents=True, exist_ok=True)
                os.rename(staged, output)
            return output


def publish(catalog, identifier, version, approval):
    relative(version)
    if "/" in version:
        raise RegistryError("Version must be a single path segment")
    standard = select_standard(catalog, identifier)
    suffix = f"{standard['id']}/{version}"
    with publication_lock(catalog, standard, version) as build:
        output = inside(catalog.root, f"publications/releases/{suffix}")
        staged = inside(build, f"staged/{suffix}")
        if output.exists() and not staged.exists():
            package = verified_package(catalog, output, standard, read(output / "publication.yaml"))
        else:
            package = verified_package(catalog, staged, standard, read(inside(staged, "publication.yaml")))
        if package.manifest["version"] != version or package.manifest["approval"]["reference"] != approval:
            raise RegistryError("Version and explicit approval reference must match the staged manifest")
        if not unchanged(output, package):
            output.parent.mkdir(parents=True, exist_ok=True)
            os.rename(staged, output)
        return output
