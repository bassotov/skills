"""Just enough of Chrome's own protocol to look at a page at any size. Nothing to install but a browser."""

from __future__ import annotations

import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

NAMES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "microsoft-edge", "msedge", "brave-browser")
PLACES = (
    "/Applications/{0}.app/Contents/MacOS/{0}",
    str(Path.home()) + "/Applications/{0}.app/Contents/MacOS/{0}",
)
WINDOWS = ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe", "BraveSoftware/Brave-Browser/Application/brave.exe")


# Playwright's own Chromium, which cloud sandboxes often have when there is no other.
PLAYWRIGHT = ("chromium-*/chrome-linux*/chrome", "chromium-*/chrome-mac*/*.app/Contents/MacOS/*", "chromium-*/chrome-win*/chrome.exe")
NONE = (
    "{}. Checks and share images need Chrome, Edge, Brave or Chromium. If there is one, set CHROME to its path. "
    "If not, the page itself is fine without: open site/index.html with any browser tool you have, or let them look, "
    "and see 'Without a browser' in reference/places.md"
)


def find() -> str | None:
    for name in ("CHROME", "CHROME_PATH"):
        if os.environ.get(name):
            return os.environ[name]
    for app in ("Google Chrome", "Chromium", "Microsoft Edge", "Brave Browser", "Google Chrome Canary"):
        for place in PLACES:
            if Path(place.format(app)).exists():
                return place.format(app)
    for root in filter(None, (os.environ.get(name) for name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"))):
        for path in WINDOWS:
            if (Path(root) / path).exists():
                return str(Path(root) / path)
    found = next(filter(None, map(shutil.which, NAMES)), None)
    if found:
        return found
    home = Path.home()
    for root in filter(None, (os.environ.get("PLAYWRIGHT_BROWSERS_PATH"), home / ".cache/ms-playwright", home / "Library/Caches/ms-playwright", home / "AppData/Local/ms-playwright", "/opt/pw-browsers")):
        for pattern in PLAYWRIGHT:
            # The newest one.
            for path in sorted(Path(root).glob(pattern), reverse=True):
                return str(path)
    return None


class Tab:
    """One tab of a browser of its own, which nobody sees and which knows none of your logins."""

    def __init__(self):
        browser = find()
        if not browser:
            sys.exit(NONE.format("No browser found"))
        self.folder = tempfile.mkdtemp(prefix="wrapped-")
        flags = ["--headless=new", "--remote-debugging-port=0", f"--user-data-dir={self.folder}", "--no-first-run", "--disable-gpu", "--hide-scrollbars", "--disable-extensions"]
        if sys.platform.startswith("linux") and hasattr(os, "geteuid") and os.geteuid() == 0:
            flags.append("--no-sandbox")
        if sys.platform.startswith("linux"):
            # Containers give shared memory too little room for a long page.
            flags.append("--disable-dev-shm-usage")
        try:
            self.process = subprocess.Popen([browser, *flags, "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            shutil.rmtree(self.folder, ignore_errors=True)
            sys.exit(NONE.format(f"{browser} is not a browser that starts"))
        port_file = Path(self.folder) / "DevToolsActivePort"
        for _ in range(200):
            if port_file.exists() and port_file.read_text().count("\n"):
                break
            if self.process.poll() is not None:
                break
            time.sleep(0.05)
        if not port_file.exists():
            self.close()
            sys.exit(NONE.format(f"{browser} did not start"))
        self.port = int(port_file.read_text().split()[0])
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json") as answer:
            page = next(tab for tab in json.load(answer) if tab["type"] == "page")
        self.connect("/devtools/page/" + page["id"])
        self.count = 0
        self.errors: list[str] = []
        self("Page.enable")
        self("Runtime.enable")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        self.process.terminate()
        try:
            self.process.wait(5)
        except subprocess.TimeoutExpired:
            self.process.kill()
        # Its own temporary profile, made above.
        shutil.rmtree(self.folder, ignore_errors=True)

    # A websocket, by hand.

    def connect(self, path):
        self.socket = socket.create_connection(("127.0.0.1", self.port), timeout=30)
        nonce = base64.b64encode(os.urandom(16)).decode()
        self.socket.sendall(
            f"GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {nonce}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode()
        )
        answer = b""
        while b"\r\n\r\n" not in answer:
            answer += self.socket.recv(1)
        if b" 101 " not in answer.split(b"\r\n")[0]:
            sys.exit("Chrome refused the connection")

    def read(self, length):
        body = b""
        while len(body) < length:
            part = self.socket.recv(length - len(body))
            if not part:
                sys.exit("Chrome closed the connection")
            body += part
        return body

    def send(self, text):
        body = text.encode()
        size = len(body)
        head = struct.pack("!B", 0x81)
        head += struct.pack("!B", 0x80 | size) if size < 126 else struct.pack("!BH", 0xFE, size) if size < 65536 else struct.pack("!BQ", 0xFF, size)
        mask = os.urandom(4)
        self.socket.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(body)))

    def receive(self):
        body = b""
        while True:
            first, size = self.read(2)
            size &= 0x7F
            if size == 126:
                size = struct.unpack("!H", self.read(2))[0]
            elif size == 127:
                size = struct.unpack("!Q", self.read(8))[0]
            part = self.read(size)
            if first & 0x0F in (0, 1):
                body += part
                if first & 0x80:
                    return json.loads(body)

    def __call__(self, method, **params):
        self.count += 1
        self.send(json.dumps({"id": self.count, "method": method, "params": params}))
        while True:
            answer = self.receive()
            if answer.get("method") == "Runtime.exceptionThrown":
                detail = answer["params"]["exceptionDetails"]
                self.errors.append(detail.get("exception", {}).get("description") or detail["text"])
            if answer.get("id") == self.count:
                if "error" in answer:
                    raise RuntimeError(f"{method}: {answer['error']['message']}")
                return answer["result"]

    # What the scripts need.

    def run(self, script):
        result = self("Runtime.evaluate", expression=script, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"].get("exception", {}).get("description", "the script failed"))
        return result["result"].get("value")

    def open(self, url, width, height, scale=1.0, dark=False):
        self.errors.clear()
        self("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=scale, mobile=False)
        self("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark" if dark else "light"}])
        self("Page.navigate", url=url)
        for _ in range(200):
            time.sleep(0.05)
            if self.errors:
                raise RuntimeError(f"the page has an error: {self.errors[0]}")
            if self.run(f"location.href === {json.dumps(url)} && 'ready' in document.documentElement.dataset"):
                return
        raise RuntimeError(f"{url} did not get ready")

    def picture(self, file: Path, whole=False, size=None):
        """What is in the window, a part of it from the top left, or the whole page."""
        params = {"format": "jpeg", "quality": 90} if file.suffix == ".jpg" else {"format": "png"}
        if whole:
            width, height = self.run("[innerWidth, Math.ceil(document.documentElement.getBoundingClientRect().height)]")
            params.update(captureBeyondViewport=True, clip={"x": 0, "y": 0, "width": width, "height": height, "scale": 1})
        elif size:
            params.update(clip={"x": 0, "y": 0, "width": size[0], "height": size[1], "scale": 1})
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(base64.b64decode(self("Page.captureScreenshot", **params)["data"]))
        return file

    def pdf(self, file: Path, width, height):
        made = self("Page.printToPDF", printBackground=True, preferCSSPageSize=False, paperWidth=width / 96, paperHeight=height / 96, marginTop=0, marginBottom=0, marginLeft=0, marginRight=0)
        file.write_bytes(base64.b64decode(made["data"]))
        return file
