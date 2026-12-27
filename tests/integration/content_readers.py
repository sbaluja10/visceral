"""Optional local integration. Only the three pinned Git blobs leave their branches."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
READERS = {
    "literal.blood": "d672ac362679ae88302aa5cfe7bdbaec79c8e6af",
    "name.blood": "398dd182df65780630317549d73b2644d24613f6",
    "hex_strings.blood": "e133c3cd3cd3d276269da341243e31a5214897ed",
}


def main():
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp)
        for name in ("package.blood", "package.lock"):
            shutil.copy(ROOT / name, target)
        shutil.copytree(ROOT / "src", target / "src")
        for name, commit in READERS.items():
            spec = f"{commit}:src/{name}"
            print(spec, flush=True)
            source = subprocess.check_output(["git", "show", spec], cwd=ROOT)
            (target / "src" / name).write_bytes(source)

        shutil.copy(Path(__file__).with_name("objects.blood.in"), target / "src/objects.blood")
        tests = target / "tests"
        tests.mkdir()
        shutil.copy(ROOT / "tests/specification/content_tests.blood", tests)
        shutil.copy(ROOT / "tests/specification/pipeline_bytes_tests.blood", tests)
        shutil.copy(Path(__file__).with_suffix(".blood.in"), tests / "reader_tests.blood")
        subprocess.run(
            ["blood", "--frozen", "test", "--engine", "native", "--show-output", "-k", "content tokens"],
            cwd=target, env={**os.environ, "BLOOD_NO_VERDICT_CACHE": "1"}, check=True,
        )


if __name__ == "__main__":
    main()
