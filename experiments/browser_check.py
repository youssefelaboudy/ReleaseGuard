"""Exercise the operator console against a fresh DB and a real browser."""

import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright


def main():
    with tempfile.TemporaryDirectory() as folder, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        url = f"http://127.0.0.1:{port}/"
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "releaseguard.api:app",
                "--port",
                str(port),
            ],
            env=dict(os.environ, RELEASEGUARD_DB=str(Path(folder) / "browser.db")),
        )
        try:
            for _ in range(80):
                try:
                    with urlopen(url, timeout=1):
                        break
                except OSError:
                    time.sleep(0.1)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    channel=os.getenv("RG_BROWSER_CHANNEL") or None
                )
                page = browser.new_page()
                page.goto(url)
                page.get_by_role("button", name="Create deployment", exact=True).click()
                page.get_by_role("button", name="Initialize fleet").click()
                page.locator("#fleet option").first.wait_for(state="attached")
                page.locator("#injection").select_option("broad")
                page.get_by_role("button", name="Start rollout").click()
                page.locator("#details strong").filter(has_text="recovered").wait_for(
                    timeout=20000
                )
                page.goto(url + "#demo")
                page.reload()
                page.locator("[name=agent]").select_option("3")
                page.locator("form button").click()
                page.get_by_text("Validation blocked", exact=False).wait_for()
                page.locator("[name=agent]").select_option("2")
                page.locator("form button").click()
                page.locator(".result").filter(has_text="100 exposed").wait_for()
                assert "recovered" in page.locator(".result").inner_text()
                browser.close()
        finally:
            process.terminate()
            process.wait(timeout=10)


if __name__ == "__main__":
    main()
