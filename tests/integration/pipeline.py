"""Run actual reader commits in a disposable Blood package. Requires local Git objects."""

import base64
import os
import shutil
import subprocess
import tempfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASCII85 = "3dd6cd9c8f5a53c7c32e77b89ae65e23e47136a2"


def main():
    with tempfile.TemporaryDirectory(prefix="visceral-pipeline-") as tmp:
        package = Path(tmp)
        for name in ("package.blood", "package.lock"):
            shutil.copy(ROOT / name, package)
        src = package / "src"
        shutil.copytree(ROOT / "src", src)
        spec = f"{ASCII85}:src/ascii85.blood"
        print(spec, flush=True)
        source = subprocess.check_output(["git", "show", spec], cwd=ROOT)
        if (src / "ascii85.blood").exists() and (src / "ascii85.blood").read_bytes() != source:
            raise ValueError("ASCII85 has changed. Review the filter sequence.")
        (src / "ascii85.blood").write_bytes(source)
        tests = package / "tests"
        tests.mkdir()
        shutil.copy(ROOT / "tests/specification/page_content_tests.blood", tests)
        shutil.copy(HERE / "pipeline_tests.blood.in", tests / "pipeline_tests.blood")
        fixtures = package / "fixtures"
        (fixtures / "synthetic").mkdir(parents=True)
        for name in ("hello.pdf", "hello-flate.pdf"):
            shutil.copy(ROOT / "fixtures/synthetic" / name, fixtures / "synthetic")
        data = rb"BT/R#32 9 Tf(x)Tj<4c>Tj[(a)-20<42>3.5(\051)]TJ ET%ok"
        encoded = base64.a85encode(zlib.compress(data)) + b"~>"
        (fixtures / "chain").write_bytes(b">>stream\r\n" + encoded + b"endstream ")
        subprocess.run(
            ["blood", "--frozen", "test", "--engine", "native", "--show-output"],
            cwd=package, env={**os.environ, "BLOOD_NO_VERDICT_CACHE": "1"}, check=True,
        )


if __name__ == "__main__":
    main()
