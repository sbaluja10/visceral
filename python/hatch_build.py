"""Build the pinned crawler workers from the full Visceral checkout."""
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


def platform_tag(worker):
    host = platform.system(), platform.machine()
    if host == ("Darwin", "arm64"):
        info = subprocess.check_output(["otool", "-l", worker], text=True)
        major, minor = re.search(r"minos (\d+)\.(\d+)", info).groups()
        if minor != "0":
            raise RuntimeError("Expected a whole-major macOS deployment target")
        return f"macosx_{major}_0_arm64"
    if host == ("Linux", "x86_64"):
        # Only auditwheel may promote a local build to a manylinux tag.
        return "linux_x86_64"
    raise RuntimeError("Build on Apple Silicon or glibc Linux x86-64")


class NativeWorker(BuildHookInterface):
    def initialize(self, version, build_data):
        root = Path(self.root).parent
        subprocess.run([sys.executable, "-IS", "examples/crawler.py", "--build"],
                       cwd=root, check=True)
        workers = [root / "build" / name for name in ("crawler-worker", "document-worker")]
        tags = {platform_tag(worker) for worker in workers}
        if len(tags) != 1:
            raise RuntimeError("Native workers have different deployment targets")
        build_data["pure_python"] = False
        build_data["tag"] = "py3-none-" + tags.pop()
        include = build_data["force_include"]
        for worker in workers:
            include[str(worker)] = "visceral_pdf/" + worker.name
        include[str(root / "LICENSE")] = "visceral_pdf/LICENSE"
        for name in ("adobe-glyph-list.md", "adobe-cmaps.md", "fonttools.md"):
            include[str(root / "docs" / name)] = "visceral_pdf/notices/" + name
        compiler = Path(shutil.which("blood")).resolve().parent
        for name in ("LICENSE", "THIRD-PARTY-NOTICES.md", "UNICODE-LICENSE.txt"):
            include[str(compiler / name)] = "visceral_pdf/blood/" + name
