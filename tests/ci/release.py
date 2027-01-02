"""Validate a new release tag against the distribution built from that commit."""
from pathlib import Path
import re
import sys
import tomllib


def validate(tag, version):
    match = re.fullmatch(r"v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)((?:a|b|rc)(?:0|[1-9]\d*))?", tag, re.ASCII)
    if not match or tag != "v" + version:
        raise ValueError(f"Expected a canonical version tag matching v{version}, got {tag!r}")
    return bool(match[4])


if __name__ == "__main__":
    version = tomllib.loads(Path("python/pyproject.toml").read_text())["project"]["version"]
    prerelease = validate(sys.argv[1], version)
    print(f"version={version}")
    print(f"prerelease={str(prerelease).lower()}")
