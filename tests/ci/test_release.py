"""Exercise release boundaries offline, including the workflow's shell commands."""
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from textwrap import dedent
import unittest
from unittest.mock import patch

from playground import production
from tests.ci import release


WORKFLOWS = production.ROOT / ".github/workflows"
MAIN = (WORKFLOWS / "main.yml").read_text()
RELEASE = (WORKFLOWS / "release.yml").read_text()
SHA = "a" * 40


class Site(unittest.TestCase):
    def test_successive_deployments_change_only_the_playground_and_label(self):
        original = {"index.html": b"Before " + production.ORIGINAL + b" After",
                    "masthead.webp": b"image", "visceral-alpha.zip": b"kit"}
        hashes = {name: sha256(data).hexdigest() for name, data in original.items()}
        with TemporaryDirectory() as directory, patch.object(production, "ASSETS", hashes):
            root = Path(directory)
            page = root / "index.html"
            page.write_text('<style></style><div class="brand">Logo</div>Wasm')
            with patch.object(production, "download", original.__getitem__):
                production.stage(root / "first", page, SHA)
                with self.assertRaises(FileExistsError):
                    production.stage(root / "first", page, SHA)
            with patch.object(production, "download", lambda name: (root / "first" / name).read_bytes()):
                production.stage(root / "next", page, "b" * 40)
            site = root / "next"
            self.assertEqual({p.name for p in site.iterdir()}, set(original) | {"playground.html"})
            self.assertEqual((site / "visceral-alpha.zip").read_bytes(), b"kit")
            self.assertEqual((site / "index.html").read_bytes(),
                             b"Before " + production.CURRENT % (b"b" * 12) + b" After")
            html = (site / "playground.html").read_text()
            self.assertIn('href="index.html"', html)
            self.assertIn("color-scheme: dark", html)
            self.assertTrue(html.endswith("Wasm"))

    def test_unexpected_bytes_fail_closed(self):
        for name in production.ASSETS:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Unexpected production"):
                production.asset(name, b"error page", SHA)

    def test_only_validated_main_can_use_the_deploy_environment(self):
        build, deploy = MAIN.split("\n  deploy:\n")
        self.assertIn("branches: [main]", build)
        self.assertIn("needs: [receipt, validate]", build)
        self.assertIn("needs.receipt.result == 'success' && needs.receipt.outputs.verified != ''", build)
        self.assertIn("needs.validate.result == 'skipped') || needs.validate.result == 'success'", build)
        self.assertIn("needs.site.result == 'success' && needs.site.outputs.current == 'true'", deploy)
        self.assertIn("vars.PLAYGROUND_DEPLOYMENT != 'paused'", deploy)
        self.assertNotIn("secrets.", build)
        self.assertNotIn("actions/checkout", deploy)
        self.assertIn("group: playground-production", deploy)
        self.assertLess(deploy.index("- *tip"), deploy.index("secrets.VERCEL_TOKEN"))
        self.assertIn("if: steps.tip.outputs.current == 'true'", deploy)
        self.assertIn("cmp -s live site/playground.html", deploy)

    def test_tip_check_skips_stale_builds_and_propagates_api_errors(self):
        check = dedent(MAIN.split("      - &tip", 1)[1].split("run: |\n", 1)[1].split("\n\n", 1)[0])
        with TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            for response, expected in (("echo old", ""), ("echo latest", "current=true\n"), ("return 1", "")):
                output.write_text("")
                command = "gh() { " + response + "; }\n" + check
                result = subprocess.run(["bash", "-e", "-c", command], capture_output=True,
                                        env={"GITHUB_SHA": "latest", "GITHUB_OUTPUT": str(output)})
                self.assertEqual(result.returncode, int(response == "return 1"))
                self.assertEqual(output.read_text(), expected)


class Wheels(unittest.TestCase):
    def test_canonical_versions_only(self):
        self.assertFalse(release.validate("v1.2.3", "1.2.3"))
        for label in ("a1", "b2", "rc0"):
            self.assertTrue(release.validate("v0.1.0" + label, "0.1.0" + label))
        for version in ("01.2.3", "1.2", "1.2.3a", "1.2.3rc01", "1.2.3+dev", "1.2.3\n"):
            with self.assertRaises(ValueError):
                release.validate("v" + version, version)
        with self.assertRaises(ValueError):
            release.validate("v0.1.0", "0.1.0a1")

    def test_publication_is_separate_from_builds(self):
        build, publish = RELEASE.split("\n  publish:\n")
        self.assertIn("tags: ['v*']", build)
        self.assertIn("github.event.created && !github.event.deleted", build)
        self.assertIn('git merge-base --is-ancestor "$GITHUB_SHA" origin/main', build)
        self.assertNotIn("contents: write", build)
        self.assertIn("auditwheel repair --only-plat", build)
        self.assertLess(build.index("python -I python/test_installed.py"), build.index("actions/upload-artifact"))
        self.assertIn("needs: [version, wheel]", publish)
        self.assertNotIn("actions/checkout", publish)
        self.assertIn("--verify-tag", publish)
        self.assertNotIn("--clobber", publish)

    def test_release_needs_both_wheels_and_unchanged_tag(self):
        script = dedent(RELEASE.rsplit("run: |\n", 1)[1])
        fake = """if ! command -v sha256sum >/dev/null; then
          sha256sum() { shasum -a 256 "$@"; }
        fi
        gh() {
          if [[ $1 == api ]]; then echo "$TIP"; else echo "$@" > created; fi
        }
        """
        with TemporaryDirectory() as directory:
            root = Path(directory)
            env = dict(VERSION="1.2.3a1", GITHUB_REF_NAME="v1.2.3a1", GITHUB_SHA=SHA, PRERELEASE="true")

            def run(tip):
                return subprocess.run(["bash", "-e", "-c", fake + script], cwd=root,
                                      env={**env, "TIP": tip}, capture_output=True)

            names = ["visceral_pdf-1.2.3a1-py3-none-" + p + ".whl"
                     for p in ("macosx_15_0_arm64", "manylinux_2_36_x86_64")]
            (root / names[0]).write_bytes(b"Mac")
            self.assertNotEqual(run(SHA).returncode, 0)
            (root / names[1]).write_bytes(b"Linux")
            self.assertNotEqual(run("moved").returncode, 0)
            self.assertFalse((root / "created").exists())
            result = run(SHA)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("--prerelease=true", (root / "created").read_text())
            self.assertEqual((root / "SHA256SUMS").read_text(), "".join(
                f"{sha256((root / name).read_bytes()).hexdigest()}  {name}\n" for name in names))
