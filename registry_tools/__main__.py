"""Command-line entry point for the standards registry."""
import argparse
import json
import sys
from urllib.error import URLError
import tarfile
from pathlib import Path

from .build import build
from .generate import generate
from .ingest import GITHUB, github_read, ingest, publish
from .io import RegistryError, build_directory
from .links import check_links
from .model import Catalog
from .validate import Resources, history


def upstream(catalog):
    configured = False
    for standard in catalog.standards.values():
        source = standard.get("source", {})
        if not source.get("discover") or not source.get("repository"):
            continue
        configured = True
        repository = source["repository"].removeprefix("https://github.com/").removesuffix(".git")
        if not GITHUB.fullmatch(repository):
            raise RegistryError(f"{standard['id']}: upstream discovery requires a GitHub repository")
        known = {
            package.manifest["source"].get("tag") for package in catalog.packages[standard["id"]]
            if package.manifest["source"]["repository"].casefold().removesuffix(".git")
            == source["repository"].casefold().removesuffix(".git")
        }
        candidates, page = [], 1
        while True:
            releases = json.loads(github_read(f"https://api.github.com/repos/{repository}/releases?per_page=100&page={page}"))
            candidates.extend(release["html_url"] for release in releases if release["tag_name"] not in known and not release["draft"])
            if len(releases) < 100:
                break
            page += 1
        print(f"{standard['id']} · {repository}")
        for url in candidates:
            print(f"  Review candidate: {url}")
        if not candidates:
            print("  No new releases.")
    if not configured:
        print("No upstream repositories have opted into release discovery.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate").add_argument("--base")
    commands.add_parser("generate")
    commands.add_parser("build")
    commands.add_parser("check-upstream")
    commands.add_parser("check-links").add_argument("directory", type=Path)
    stage = commands.add_parser("ingest")
    stage.add_argument("--standard", required=True)
    stage.add_argument("--version", required=True)
    source = stage.add_mutually_exclusive_group(required=True)
    source.add_argument("--source")
    source.add_argument("--repository")
    source.add_argument("--archive")
    stage.add_argument("--ref")
    stage.add_argument("--commit")
    stage.add_argument("--directory")
    stage.add_argument("--strip-top", action="store_true")
    stage.add_argument("--manifest")
    stage.add_argument("--mapping")
    approval = commands.add_parser("publish")
    approval.add_argument("--standard", required=True)
    approval.add_argument("--version", required=True)
    approval.add_argument("--approval", required=True)
    args = parser.parse_args()
    try:
        catalog = Catalog(args.root.resolve())
        if args.command == "validate":
            Resources(package for group in catalog.packages.values() for package in group)
            if args.base:
                history(catalog, args.base)
            print(f"Validated {len(catalog.standards)} standards and {sum(map(len, catalog.packages.values()))} releases.")
        elif args.command in {"build", "generate"}:
            lock = build_directory(catalog.root) / "generation.lock"
            try:
                lock.mkdir()
            except FileExistsError as exc:
                raise RegistryError(f"A build or generation operation is already running: {lock}") from exc
            try:
                if args.command == "build":
                    build(catalog)
                else:
                    generate(catalog)
                    print("Generated validated Hugo content and machine-readable resources.")
            finally:
                lock.rmdir()
        elif args.command == "check-links":
            check_links(args.directory, catalog.base)
            print("Static output and internal links verified.")
        elif args.command == "check-upstream":
            upstream(catalog)
        elif args.command == "ingest":
            print(ingest(catalog, args))
        elif args.command == "publish":
            print(publish(catalog, args.standard, args.version, args.approval))
    except (RegistryError, OSError, tarfile.TarError, UnicodeError, json.JSONDecodeError, URLError) as exc:
        print(f"Registry error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
