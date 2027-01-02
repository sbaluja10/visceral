"""Build the complete static site, preserving the existing alpha release."""
import base64
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
HOST = "https://visceral-playground.vercel.app"
# Static launch files from dpl_5vgpS9jvxYnr9dRSRpcmBRwX6YZc, excluding playground.html.
ASSETS = {
    "OFL.txt": "afdae9053282ba66bbacbc4cb20ad20b12ef46379ac587fd464fe3ff8ce1cd4a",
    "SHA256SUMS": "4d75555d88890ca56436f2f46acd1951452571b92ec7c620235b0d7298f2d5fb",
    "confession.pdf": "cb9aaa8bcc14441a833a410804358111ca1ff0d482023b9516e7f5074e19c6c8",
    "confession.webp": "34082d0b85b213bbf32445cd80bb7d68b26f94002976bfdc7dcc825fc9a6ccf6",
    "crawler.mjs": "928b04475ead9d4d278116ba973eb2fb3d236022217d94ec4f34895cbca7b5a6",
    "crawler.py": "3dd2b7aa1e6d8bf1c4ee09838d9d4e8e226c893dfdeaaa4a341ab652f035ad1b",
    "display.woff2": "d63645f8be2c30d0838cf83bbd22242e5e6a1bf61adcd7ec6b1dceb7f0485a22",
    "drop.svg": "1f0b955eb9e80f29f83f9e0f6c55ff2153441ac86ae6008ebbf23e506f31b7f5",
    "grain.webp": "9c3a43f17188371aa53ddd211c840ee4d094fddc9dcfc6e5a14d1f258276864c",
    "hello.pdf": "2742569e9f7656c82f56fcbe676cddb5efa51ed5c9b911eda8071b3ea64ee2b7",
    "index.html": "ca45602a005c2be08030a43f19ab6c5e03235e27e2ae54d8da6cec7cc08ac0db",
    "ink.js": "bda9c68002f5f4ff0a9b7f6eefef41e5e8d1ba765a509d49c364a2c4d635959a",
    "italic.woff2": "7d0cf28008476d197aca64c84d9c2e29ef5141c5ab5907e87c3857e7061e0e00",
    "launch-results.md": "a317a74ad76682a55def4c702fb7894fe451955e67ad9558969e367b1698c307",
    "llms.txt": "15064e21394ac4bb53bd9565d6dbac24c7bab5c6546cc7a618f86bca666cc8b2",
    "masthead.webp": "e2faa3faabde9bbdeb6d08e41ce0e757e20daaa82c19369a9ffece3e8a162670",
    "site.css": "0b695be64d41f264e839753ed0e0b4376e7122adb2450f1e12a766dfc2655a14",
    "site.js": "fe56dc76ba07235e20521f42181e1b98011e06ccecef5b57aea0aa90490dcb03",
    "start.html": "85626d2bccb445dc0b4fd169dcddba8db8835123708e993fc24cabe1f5c1f170",
    "statement.js": "c733dcd6fe779c3f7c102d2fb809270c9bbccb0c632de6d59a2c481d65ab1869",
    "visceral-alpha.zip": "52c39ab1342ef237d961aee07b2839cb9368e5a12b281bd50f6acaa5b6d77a2d",
    "visceral-cover.png": "364c8f62ed8333ddea17e82974bc6e1b73bdd8f091dfb8f7f681d7885c1587cc",
    "visceral.mjs": "75db0cc75c2fe22383ef8f7b59d07a340dd36946a93b44b900cf4f1d846b998b",
    "visceral.png": "50210aa573f9b3c3cc3572741034c7c935addacb2684e465cfd866319701c860",
}
ORIGINAL = b"The playground and downloads use the newer build <code>dbd97e8</code>."
CURRENT = b"Downloads use <code>dbd97e8</code>. The playground uses <code>%s</code>."


def download(name):
    return subprocess.check_output([
        "curl", "-fsS", "--retry", "3", "--max-time", "30", "--max-filesize", "4194304",
        HOST + "/" + name,
    ])


def asset(name, data, revision):
    # Only the commit label varies between successive deployments.
    if name == "index.html":
        data = re.sub(re.escape(CURRENT).replace(b"%s", b"[0-9a-f]{12}"), ORIGINAL, data)
    if sha256(data).hexdigest() != ASSETS[name]:
        raise ValueError(f"Unexpected production bytes for {name}")
    if name == "index.html":
        if data.count(ORIGINAL) != 1:
            raise ValueError("Expected one playground build label")
        return data.replace(ORIGINAL, CURRENT % revision[:12].encode())
    return data


def branded(page, logo):
    start = page.index('<div class="brand">')
    end = page.index("</div>", start) + len("</div>")
    image = base64.b64encode(logo).decode()
    page = (page[:start] + '<a class="brand" href="index.html">'
            f'<img width="111" alt="Visceral" src="data:image/webp;base64,{image}"></a>' + page[end:])
    css = Path(__file__).with_suffix(".css").read_text()
    return (page.replace('href="/start.html"', 'href="index.html#start"')
            .replace('name="color-scheme" content="light"', 'name="color-scheme" content="dark"')
            .replace("</style>", css + "</style>", 1))


def stage(output, page, revision):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Expected a full commit SHA")
    output.mkdir()
    for name in ASSETS:
        (output / name).write_bytes(asset(name, download(name), revision))
    html = branded(page.read_text(), (output / "masthead.webp").read_bytes())
    (output / "playground.html").write_text(html)


if __name__ == "__main__":
    stage(ROOT / "build/site", ROOT / "build/playground/index.html", sys.argv[1])
