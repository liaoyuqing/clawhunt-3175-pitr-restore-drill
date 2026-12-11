#!/usr/bin/env python3
"""Render the whitelist evidence to PNG screenshots with a real browser.

The restore drill proves three things about the temporary instance's network
position, and a reader should be able to see them rather than reconstruct them
from prose:

    whitelist-json.png    the whitelist.json the drill generated, as it sits on disk
    whitelist-check.png   the terminal output of ops/restore/whitelist_check.py
    pg-hba-fragment.png   the pg_hba.conf fragment inside that same artifact

Each PNG is a screenshot of a read-only HTML page that contains nothing but
the bytes of the real file or the real command output, taken by a headless
Chromium-family browser. The page is written to var/screens (scratch, never
committed) and the JSON that feeds it is docs/evidence/whitelist.json, the
artifact the drill produced. Nothing is drawn by hand and nothing is retyped:
the header on every page records the source path, its size and its sha256.

If no Chromium-family browser is installed the script prints a SKIPPED line
and exits 0, so a drill on a bare server still completes.

Usage:
    python scripts/capture_whitelist.py --whitelist docs/evidence/whitelist.json
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

BROWSER_CANDIDATES = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/usr/bin/google-chrome",
)

PAGE_CSS = """
html, body { margin: 0; padding: 0; background: #0f172a; }
body { font-family: Consolas, "Cascadia Mono", "DejaVu Sans Mono", monospace; }
.title { background: #1e293b; color: #e2e8f0; padding: 14px 20px 12px 20px;
         font-size: 17px; font-weight: 600; border-bottom: 1px solid #334155; }
.meta { background: #172033; color: #94a3b8; padding: 8px 20px; font-size: 12.5px;
        line-height: 1.6; border-bottom: 1px solid #223047; }
.meta b { color: #cbd5e1; font-weight: 600; }
pre { margin: 0; padding: 18px 20px 24px 20px; color: #e2e8f0; font-size: 13.5px;
      line-height: 1.62; white-space: pre-wrap; word-break: break-word; }
.ok { color: #4ade80; }
"""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def find_browser() -> str | None:
    override = os.environ.get("RESTORE_BROWSER", "").strip()
    if override:
        return override if Path(override).is_file() else None
    for candidate in BROWSER_CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    for name in ("msedge", "chrome", "chromium", "chromium-browser", "google-chrome"):
        found = shutil.which(name)
        if found:
            return found
    return None


def render_page(title: str, meta_lines, body: str, path: Path) -> None:
    meta = "".join("<div><b>" + html.escape(label) + "</b> "
                   + html.escape(value) + "</div>" for label, value in meta_lines)
    document = ("<!doctype html><html><head><meta charset=\"utf-8\">"
                "<title>" + html.escape(title) + "</title>"
                "<style>" + PAGE_CSS + "</style></head><body>"
                "<div class=\"title\">" + html.escape(title) + "</div>"
                "<div class=\"meta\">" + meta + "</div>"
                "<pre>" + html.escape(body) + "</pre>"
                "<script>window.addEventListener('load',function(){"
                "document.title='scroll-'+Math.ceil("
                "document.documentElement.scrollHeight);});</script>"
                "</body></html>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(document, encoding="utf-8")


def png_size(path: Path) -> tuple:
    data = path.read_bytes()
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit("not a PNG: " + str(path))
    width, height = struct.unpack(">II", data[16:24])
    return width, height, len(data)


def measure_page_height(browser: str, page: Path) -> int | None:
    """Ask the browser how tall the rendered page really is.

    Guessing from the number of lines is fragile: the browser picks a
    fallback font, wraps long lines and adds its own leading, so a computed
    window can clip the last lines. The page reports its own scrollHeight
    through the document title and --dump-dom hands that back for free.
    """
    proc = subprocess.run([browser, "--headless=new", "--disable-gpu",
                           "--no-first-run", "--virtual-time-budget=3000",
                           "--dump-dom", page.resolve().as_uri()],
                          capture_output=True, check=False)
    dom = (proc.stdout or b"").decode("utf-8", "replace")
    match = re.search(r"<title>scroll-(\d+)</title>", dom)
    return int(match.group(1)) if match else None


def estimate_height(body: str, meta_lines, width: int) -> int:
    """Pick a window tall enough that the rendered page is never clipped.

    The <pre> wraps long lines, so the height follows the number of wrapped
    lines rather than the number of newlines. The character width is
    measured conservatively (a fallback font is wider than Consolas) and a
    little slack is added so the last line and its padding stay visible.
    """
    chars_per_line = max(80, int((width - 56) / 10.0))
    wrapped = 0
    for line in body.split("\n"):
        wrapped += max(1, -(-len(line) // chars_per_line))
    meta_height = 26 + 21 * len(meta_lines)
    return int(46 + meta_height + 30 + wrapped * 27 + 46)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="capture_whitelist.py",
        description="screenshot the whitelist artifacts with a headless browser",
    )
    parser.add_argument("--whitelist", default="docs/evidence/whitelist.json")
    parser.add_argument("--out-dir", default="docs/evidence/screenshots")
    parser.add_argument("--scratch", default="var/screens")
    parser.add_argument("--width", type=int, default=1180)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    whitelist = Path(args.whitelist)
    if not whitelist.is_file():
        raise SystemExit("whitelist artifact not found: " + str(whitelist))
    raw = whitelist.read_bytes()
    document = json.loads(raw.decode("utf-8"))

    check_cmd = [sys.executable, "ops/restore/whitelist_check.py",
                 "--file", str(whitelist)]
    check = subprocess.run(check_cmd, cwd=str(ROOT), capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           check=False)
    check_output = ((check.stdout or "") + (check.stderr or "")).rstrip("\n")
    print("CHECK_COMMAND: python ops/restore/whitelist_check.py --file " + str(whitelist))
    print("CHECK_EXIT: " + str(check.returncode))
    print("CHECK_STDOUT_LINES: " + str(len(check_output.splitlines())))

    browser = find_browser()
    if not browser:
        print("BROWSER: none found")
        print("RESULT: SKIPPED no headless browser; run on a workstation to "
              "regenerate the screenshots")
        return 0
    print("BROWSER: " + browser)

    out_dir = Path(args.out_dir)
    scratch = Path(args.scratch)
    source_meta = [("source", str(whitelist)),
                   ("bytes", str(len(raw))),
                   ("sha256", sha256(raw)),
                   ("generated_at", str(document.get("generated_at"))),
                   ("instance", str(document.get("instance")))]
    shots = []

    json_body = raw.decode("utf-8")
    shots.append(("whitelist-json", "whitelist.json -- bastion-only whitelist artifact",
                  source_meta, json_body))

    terminal_body = ("$ python ops/restore/whitelist_check.py --file "
                     + str(whitelist) + "\n\n" + check_output
                     + "\n\nEXIT=" + str(check.returncode))
    shots.append(("whitelist-check", "whitelist_check.py -- live terminal output",
                  source_meta + [("command", "python ops/restore/whitelist_check.py --file "
                                  + str(whitelist))], terminal_body))

    fragment = str(document.get("pg_hba_fragment", "")).rstrip("\n")
    hba_body = ("# file: pg_hba.conf (fragment carried inside whitelist.json)\n"
                + fragment)
    shots.append(("pg-hba-fragment", "pg_hba.conf fragment -- bastion subnet only",
                  source_meta, hba_body))

    if check.returncode != 0:
        print("RESULT: FAIL whitelist_check.py exited " + str(check.returncode))
        return 1

    captured = []
    for name, title, meta, body in shots:
        page = scratch / (name + ".html")
        render_page(title, meta, body, page)
        height = measure_page_height(browser, page)
        if not height:
            height = estimate_height(body, meta, args.width)
            print("SCREENSHOT_LAYOUT: estimate fallback used")
        height = max(240, height + 2)
        print("SCREENSHOT_LAYOUT: " + str(args.width) + "x" + str(height))
        png = out_dir / (name + ".png")
        png.parent.mkdir(parents=True, exist_ok=True)
        if png.exists():
            png.unlink()
        proc = subprocess.run([browser, "--headless=new", "--disable-gpu",
                               "--hide-scrollbars", "--no-first-run",
                               "--window-size=" + str(args.width) + "," + str(height),
                               "--screenshot=" + str(png.resolve()),
                               page.resolve().as_uri()],
                              capture_output=True, check=False)
        if not png.is_file():
            print("BROWSER_STDERR: " + (proc.stderr or "").decode("utf-8", "replace")[:400])
            print("RESULT: FAIL browser produced no PNG for " + name)
            return 1
        width, real_height, size = png_size(png)
        print("SCREENSHOT: " + str(png))
        print("SCREENSHOT_SIZE: " + str(width) + "x" + str(real_height))
        print("SCREENSHOT_BYTES: " + str(size))
        print("SCREENSHOT_SOURCE: " + str(whitelist) + " sha256=" + sha256(raw)[:16])
        captured.append(name)

    print("RESULT: " + str(len(captured)) + " screenshots captured from "
          + str(whitelist))
    return 0


if __name__ == "__main__":
    sys.exit(main())
