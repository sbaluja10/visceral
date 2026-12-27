"""Run actual reader commits in a disposable Blood package. Requires local Git objects."""

import base64
import os
import shutil
import subprocess
import tempfile
import zlib
from pathlib import Path

from content_readers import READERS, ROOT

HERE = Path(__file__).resolve().parent
SOURCES = {
    **READERS,
    "streams.blood": "468ac2bb377ba7f76ac2b013561e1b7d9e0cfeb4",
    "tj.blood": "a5906daf23d819f0c127367e305fe6065908ea3b",
    "instructions.blood": "56caf0ddad11691bdc562f8838a9eefe9c073a87",
    "ascii85.blood": "f7f8f715fb73967abc80bacd04acc85e5d9192de",
}


def main():
    with tempfile.TemporaryDirectory(prefix="visceral-pipeline-") as tmp:
        package = Path(tmp)
        for name in ("package.blood", "package.lock"):
            shutil.copy(ROOT / name, package)
        src = package / "src"
        shutil.copytree(ROOT / "src", src)
        for name, commit in SOURCES.items():
            spec = f"{commit}:src/{name}"
            print(spec, flush=True)
            source = subprocess.check_output(["git", "show", spec], cwd=ROOT)
            if (src / name).exists() and (src / name).read_bytes() != source:
                raise ValueError(f"{name} has landed with changes. Review the adapter.")
            (src / name).write_bytes(source)
        for name in ("objects", "page_content"):
            shutil.copy(HERE / f"{name}.blood.in", src / f"{name}.blood")
        tests = package / "tests"
        tests.mkdir()
        shutil.copy(HERE / "pipeline_tests.blood.in", tests / "pipeline_tests.blood")
        fixtures = package / "fixtures"
        fixtures.mkdir()
        for name in ("hello.pdf", "hello-flate.pdf"):
            shutil.copy(ROOT / "fixtures/synthetic" / name, fixtures)
        data = rb"BT/R#32 9 Tf(x)Tj<4c>Tj[(a)-20<42>3.5(\051)]TJ ET%ok"
        encoded = base64.a85encode(zlib.compress(data)) + b"~>"
        (fixtures / "chain").write_bytes(b">>stream\r\n" + encoded + b"endstream ")
        subprocess.run(
            ["blood", "--frozen", "test", "--engine", "native", "--show-output"],
            cwd=package, env={**os.environ, "BLOOD_NO_VERDICT_CACHE": "1"}, check=True,
        )


if __name__ == "__main__":
    main()
