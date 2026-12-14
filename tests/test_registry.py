"""Registry unit tests and isolated publication-to-site integration."""
import os
import shutil
import tarfile
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from registry_tools.build import build
from registry_tools.generate import generate
from registry_tools.ingest import extract_tar, ingest, publish
from registry_tools.io import RegistryError, inside, read, yaml_bytes
from registry_tools.links import check_links
from registry_tools.model import Catalog, latest_stable, requirements
from registry_tools.validate import Resources, git, history, transition

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/example"
APPROVAL = "https://example.org/registry-test/approval"


class Sandbox(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for folder in ("data", "publications"):
            shutil.copytree(ROOT / folder, self.root / folder)
        self.standard = self.root / "data/registry/standards/fictional.yaml"
        shutil.copyfile(FIXTURE / "standard.yaml", self.standard)

    def fixture(self, version="1.0.0"):
        source = self.root / f"fixture-{version}"
        shutil.copytree(FIXTURE, source)
        (source / "standard.yaml").unlink()
        (source / "manifest.yaml").rename(source / "publication.yaml")
        for path in source.rglob("*"):
            if path.is_file():
                path.write_text(path.read_text().replace("1.0.0", version), encoding="utf-8")
        return source

    def stage(self, source, version="1.0.0"):
        return ingest(Catalog(self.root), SimpleNamespace(
            standard="fictional", version=version, source=str(source), repository=None, archive=None,
            ref=None, commit=None, directory=None, manifest=None, mapping=None,
        ))

    def release(self, version):
        self.stage(self.fixture(version), version)
        return publish(Catalog(self.root), "fictional", version, APPROVAL)

    def metadata(self, **changes):
        record = {**read(self.standard), **changes}
        self.standard.write_bytes(yaml_bytes(record))

    def test_valid_standard_metadata(self):
        self.assertEqual(Catalog(self.root).standards["ISC-9999"]["title"], "Fictional Widget Exchange")

    def test_invalid_metadata(self):
        self.metadata(status="fictional")
        with self.assertRaisesRegex(RegistryError, "status"):
            Catalog(self.root)

    def test_duplicate_id(self):
        path = self.standard.with_name("different.yaml")
        path.write_bytes(yaml_bytes({**read(self.standard), "slug": "different"}))
        with self.assertRaisesRegex(RegistryError, "duplicate identifier"):
            Catalog(self.root)

    def test_duplicate_slug(self):
        self.metadata(aliases=["ias"])
        with self.assertRaisesRegex(RegistryError, "duplicate or reserved slug"):
            Catalog(self.root)

    def test_cross_standard_reference(self):
        self.metadata(relationships=[{"type": "references", "target": "ISC-0001"}])
        Catalog(self.root)
        self.metadata(relationships=[{"type": "references", "target": "ISC-9998"}])
        with self.assertRaisesRegex(RegistryError, "unknown relationship target"):
            Catalog(self.root)

    def test_invalid_manifest(self):
        source = self.fixture()
        manifest = source / "publication.yaml"
        manifest.write_bytes(yaml_bytes({**read(manifest), "published_at": "not a date"}))
        with self.assertRaisesRegex(RegistryError, "published_at"):
            self.stage(source)

    def test_json_schema_valid_and_invalid_examples(self):
        source = self.fixture()
        self.stage(source)
        (source / "examples/invalid.json").write_text('{"marker":"this should fail the invalid fixture assertion"}')
        with self.assertRaisesRegex(RegistryError, "expected invalid"):
            self.stage(source)

    def test_invalid_schema(self):
        source = self.fixture()
        schema = source / "schemas/widget.schema.json"
        schema.write_text(schema.read_text().replace('"type": "object"', '"type": "imaginary"'))
        with self.assertRaisesRegex(RegistryError, "invalid JSON Schema"):
            self.stage(source)

    def test_missing_reference(self):
        source = self.fixture()
        schema = source / "schemas/widget.schema.json"
        schema.write_text(schema.read_text().replace("#/$defs/marker", "https://example.org/missing.json"))
        with self.assertRaisesRegex(RegistryError, "unresolved offline"):
            self.stage(source)

    def test_duplicate_canonical_resource(self):
        source = self.fixture()
        manifest = source / "publication.yaml"
        data = read(manifest)
        data["resources"][1]["canonical_path"] = "/examples/fictional/1.0.0/invalid.json"
        manifest.write_bytes(yaml_bytes(data))
        with self.assertRaisesRegex(RegistryError, "Duplicate canonical resource"):
            self.stage(source)

    def test_idempotent_ingestion_and_overwrite(self):
        source = self.fixture()
        self.assertEqual(self.stage(source), self.stage(source))
        release = publish(Catalog(self.root), "fictional", "1.0.0", APPROVAL)
        self.assertEqual(self.stage(source), release)
        with (source / "SPECIFICATION.md").open("a") as spec:
            spec.write("\nChanged text.\n")
        with self.assertRaisesRegex(RegistryError, "different content"):
            self.stage(source)

    def test_publication_integrity(self):
        release = self.release("1.0.0")
        (release / "SPECIFICATION.md").write_text("Changed")
        with self.assertRaisesRegex(RegistryError, "checksums"):
            Catalog(self.root)

    def test_protected_history(self):
        self.release("1.0.0")
        git(self.root, "init")
        git(self.root, "add", "data", "publications")
        git(self.root, "-c", "user.name=Fixture", "-c", "user.email=test@example.org", "-c", "commit.gpgsign=false", "commit", "-m", "Fixture")
        history(Catalog(self.root), "HEAD")
        self.metadata(status="working-draft")
        history(Catalog(self.root), "HEAD")
        self.metadata(status="proposal")
        with self.assertRaisesRegex(RegistryError, "Invalid lifecycle transition"):
            history(Catalog(self.root), "HEAD")
        self.metadata(status="candidate")
        shutil.rmtree(self.root / "publications/releases/ISC-9999")
        with self.assertRaisesRegex(RegistryError, "Immutable publication file"):
            history(Catalog(self.root), "HEAD")

    def test_generated_content_is_deterministic(self):
        self.release("1.0.0")
        catalog = Catalog(self.root)
        generate(catalog)
        generated = self.root / ".build/generated"
        snapshot = {path.relative_to(generated): path.read_bytes() for path in generated.rglob("*") if path.is_file()}
        generate(Catalog(self.root))
        self.assertEqual(snapshot, {path.relative_to(generated): path.read_bytes()
                                    for path in generated.rglob("*") if path.is_file()})

    def test_archive_ingestion(self):
        source = self.fixture()
        archive = self.root / "snapshot.tar.gz"
        with tarfile.open(archive, "w:gz") as bundle:
            bundle.add(source, arcname="snapshot")
        package = ingest(Catalog(self.root), SimpleNamespace(
            standard="fictional", version="1.0.0", source=None, repository=None, archive=str(archive),
            ref=None, commit=None, directory=None, manifest=None, mapping=None, strip_top=True,
        ))
        self.assertTrue((package / "checksums.sha256").is_file())

    def test_unsafe_archive_member(self):
        archive = self.root / "fixture.tar"
        with tarfile.open(archive, "w") as bundle:
            member = tarfile.TarInfo("non-regular-entry")
            member.type = tarfile.SYMTYPE
            member.linkname = "ordinary-file"
            bundle.addfile(member)
        with self.assertRaisesRegex(RegistryError, "Unsupported"):
            extract_tar(archive, self.root / "extracted")

    def test_path_traversal_is_rejected(self):
        with self.assertRaisesRegex(RegistryError, "Unsafe"):
            inside(self.root, "../ordinary-file")

    @unittest.skipUnless(shutil.which("hugo") and (ROOT / "node_modules/.bin/pagefind").exists(),
                         "run make setup with Hugo installed")
    def test_ingestion_to_static_output(self):
        for version in ("1.0.0", "1.1.0", "1.2.0", "2.0.0-rc.1"):
            self.release(version)
        annotations = self.root / "data/registry/annotations/ISC-9999"
        annotations.mkdir()
        for version, status in (("1.0.0", "superseded"), ("1.2.0", "withdrawn")):
            (annotations / f"{version}.yaml").write_bytes(yaml_bytes({
                "publication_status": status, "notice": "Synthetic administrative notice.",
            }))
        self.metadata(status="published", slug="fictional-renamed", aliases=["fictional"], publication_slug="fictional")
        self.standard.rename(self.standard.with_name("fictional-renamed.yaml"))
        draft = self.root / "publications/drafts/ISC-9999"
        draft.mkdir()
        (draft / "SPECIFICATION.md").write_text("## Fixture draft\n\nPolar test widgets.")
        catalog = Catalog(self.root)
        Resources(item for items in catalog.packages.values() for item in items)
        for folder in ("content", "themes"):
            shutil.copytree(ROOT / folder, self.root / folder)
        for filename in ("hugo.toml", "GOVERNANCE.md"):
            shutil.copyfile(ROOT / filename, self.root / filename)
        (self.root / "node_modules").symlink_to(ROOT / "node_modules")
        public = self.root / ".build/public"
        build(catalog)
        self.assertIn("/standards/fictional/1.1.0/", (public / "standards/fictional-renamed/latest/index.html").read_text())
        self.assertIn('id="FWX-REQ-001"', (public / "standards/fictional/1.1.0/index.html").read_text())
        self.assertIn("Synthetic administrative notice", (public / "standards/fictional/1.2.0/index.html").read_text())
        self.assertIn("1.1.0", (public / "releases/index.xml").read_text())
        self.assertTrue((public / "examples/fictional/1.1.0/index.html").is_file())
        self.assertTrue((public / "conformance/fictional/1.1.0/index.html").is_file())
        self.assertTrue((public / "standards/fictional/standard.json").is_file())
        self.assertIn("skos:closeMatch", (public / "vocabularies/widgets/1.1.0/terms.jsonld").read_text())
        self.assertTrue((public / "standards/fictional/1.1.0/citation.ris").is_file())
        self.assertFalse((public / "standards/ias/latest/index.html").exists())
        artifact = os.environ.get("REGISTRY_TEST_ARTIFACT")
        if artifact:
            shutil.copytree(public, artifact, dirs_exist_ok=True)
        with (public / "index.html").open("a") as page:
            page.write('<a href="/unregistered-document/">Broken</a>')
        with self.assertRaisesRegex(RegistryError, "Broken internal links"):
            check_links(public, catalog.base)


class Policies(unittest.TestCase):
    def test_stable_selection(self):
        def release(version, channel="stable", status="published"):
            return {"version": version, "channel": channel, "publication_status": status, "published_at": "2000-01-01"}
        versions = [release("1.2.0"), release("1.10.0"), release("2.0.0-rc.1", "prerelease"),
                    release("3.0.0", status="withdrawn"), release("4.0.0", status="superseded")]
        self.assertEqual(latest_stable({}, versions)["version"], "1.10.0")
        self.assertIsNone(latest_stable({}, versions[2:]))
        self.assertIsNone(latest_stable({}, []))

    def test_lifecycle_transition(self):
        transition("working-draft", "candidate")
        with self.assertRaisesRegex(RegistryError, "Invalid lifecycle transition"):
            transition("retired", "published")

    def test_requirement_ids_are_unique(self):
        heading = "### Marker {#FWX-REQ-001}"
        self.assertEqual(requirements(heading + "\n```md\n" + heading + "\n```"), ["FWX-REQ-001"])
        with self.assertRaisesRegex(RegistryError, "Duplicate normative"):
            requirements(f"{heading}\n{heading}")


if __name__ == "__main__":
    unittest.main()
