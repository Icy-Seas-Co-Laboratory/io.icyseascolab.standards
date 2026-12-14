"""Assemble and verify a clean deployment artifact."""
import os
import shutil
import subprocess
import tempfile

from .generate import generate
from .io import RegistryError
from .links import check_links


def build(catalog):
    generate(catalog)
    root = catalog.root / ".build"
    target = root / "public"
    if target.is_symlink():
        raise RegistryError("Static output directory cannot be a symlink")
    with tempfile.TemporaryDirectory(dir=root) as work:
        destination = os.path.join(work, "public")
        try:
            subprocess.run(["hugo", "--destination", destination, "--noBuildLock"],
                           cwd=catalog.root, check=True)
            subprocess.run([catalog.root / "node_modules/.bin/pagefind", "--site", destination],
                           cwd=catalog.root, check=True)
        except subprocess.CalledProcessError as exc:
            raise RegistryError(f"Build tool exited with status {exc.returncode}: {exc.cmd[0]}") from exc
        check_links(destination, catalog.base)
        if target.is_dir():
            shutil.rmtree(target)
        os.rename(destination, target)
    print(f"Verified static deployment artifact: {target}")
