#!/usr/bin/env python3
"""Exercise the AC3 cloud control-plane contract against the local stub.

The demo starts the mock cloud API on an ephemeral loopback port, creates a
temporary instance with a bastion CIDR, reads the security group back,
asserts that its ingress contains only that CIDR and that the default
security group is not bound, then deletes the instance. It prints every
request and the full JSON response so the log is evidence, not a claim.

The mock is an interface stub (the order allows an interface stub or mock).
The data plane is separately proven by the real PostgreSQL 16 physical PITR
drill; this script only replaces the cloud control plane.

Usage:
    python scripts/cloud_api_demo.py --screenshot docs/evidence/screenshots/73-ac3-cloud-sg.png
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

from capture_whitelist import (  # noqa: E402
    estimate_height,
    find_browser,
    measure_page_height,
    png_size,
    render_page,
)
from mock_cloud_api import DEFAULT_BASTION, create_server  # noqa: E402


def request_json(method: str, url: str, payload=None):
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            status = response.status
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        status = exc.code
        body = json.loads(exc.read().decode("utf-8"))
    return status, body


def png_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def capture_screenshot(path: Path, response: dict, width: int = 1180) -> dict:
    body = ("$ POST /instances\n"
            + json.dumps({"name": response["instance"]["name"],
                          "bastion_cidr": response["instance"]["security_group"]["ingress"][0]["cidr"]},
                         indent=2, ensure_ascii=False)
            + "\n\nHTTP 201\n"
            + json.dumps(response, indent=2, ensure_ascii=False)
            + "\n\n# 数据面：真实 PostgreSQL 16 物理 PITR 另行实测（24/25/26 号证据）\n"
            + "# 本页只是 mock 控制面接口桩，不是生产控制台")
    meta = [("title", "mock 云 API 响应（接口桩）"),
            ("note", "非生产控制台；接口桩仅替代控制面，数据面为真实 PG16 物理恢复"),
            ("source", "scripts/mock_cloud_api.py + scripts/cloud_api_demo.py"),
            ("instance", response["instance"]["name"]),
            ("security_group", response["instance"]["security_group"]["name"])]
    page = path.with_suffix(".html")
    render_page("mock 云 API 响应（接口桩）", meta, body, page)
    browser = find_browser()
    if not browser:
        page.unlink(missing_ok=True)
        raise RuntimeError("no Chromium-family browser found; set RESTORE_BROWSER")
    height = measure_page_height(browser, page) or estimate_height(body, meta, width)
    height = max(320, height + 2)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    import subprocess
    proc = subprocess.run([browser, "--headless=new", "--disable-gpu",
                           "--hide-scrollbars", "--no-first-run",
                           "--window-size=" + str(width) + "," + str(height),
                           "--screenshot=" + str(path.resolve()),
                           page.resolve().as_uri()], capture_output=True, check=False)
    page.unlink(missing_ok=True)
    if not path.is_file():
        raise RuntimeError("browser produced no PNG: " + (proc.stderr or b"").decode("utf-8", "replace")[:300])
    real_width, real_height, size = png_size(path)
    return {"width": real_width, "height": real_height, "bytes": size,
            "sha256": png_sha256(path), "browser": browser}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="AC3 mock cloud API demonstration")
    parser.add_argument("--bastion-cidr", default=DEFAULT_BASTION)
    parser.add_argument("--instance", default="ac3-demo")
    parser.add_argument("--screenshot", default=None)
    parser.add_argument("--width", type=int, default=1180)
    args = parser.parse_args(argv)

    server = create_server("127.0.0.1", 0, args.bastion_cidr)
    host, port = server.server_address[:2]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = "http://" + str(host) + ":" + str(port)
    print("MOCK_CLOUD_API_ENDPOINT " + base)
    print("MOCK_CLOUD_API_MODE interface-stub (not a production console)")
    print("BASTION_CIDR " + args.bastion_cidr)

    name = args.instance
    created, response = request_json("POST", base + "/instances",
                                     {"name": name, "bastion_cidr": args.bastion_cidr})
    print("REQUEST POST /instances " + json.dumps({"name": name, "bastion_cidr": args.bastion_cidr},
                                                   ensure_ascii=False))
    print("RESPONSE_STATUS " + str(created))
    print("RESPONSE_JSON:")
    print(json.dumps(response, indent=2, ensure_ascii=False))

    fetched_status, fetched = request_json("GET", base + "/instances/" + name)
    print("REQUEST GET /instances/" + name)
    print("RESPONSE_STATUS " + str(fetched_status))
    print("RESPONSE_JSON:")
    print(json.dumps(fetched, indent=2, ensure_ascii=False))

    ingress = fetched.get("instance", {}).get("security_group", {}).get("ingress", [])
    cidrs = [rule.get("cidr") for rule in ingress]
    default_bound = bool(fetched.get("instance", {}).get("security_group", {}).get("default_sg_bound"))
    internet = [cidr for cidr in cidrs if cidr in ("0.0.0.0/0", "::/0")]
    print("INGRESS=" + json.dumps(cidrs, ensure_ascii=False))
    print("DEFAULT_SG_BOUND=" + ("true" if default_bound else "false"))
    print("INTERNET_RULES=" + json.dumps(internet))

    deleted_status, deleted = request_json("DELETE", base + "/instances/" + name)
    print("REQUEST DELETE /instances/" + name)
    print("RESPONSE_STATUS " + str(deleted_status))
    print("RESPONSE_JSON:")
    print(json.dumps(deleted, indent=2, ensure_ascii=False))

    gone_status, gone = request_json("GET", base + "/instances/" + name)
    print("REQUEST GET /instances/" + name + " after delete")
    print("RESPONSE_STATUS " + str(gone_status))
    print("RESPONSE_JSON:")
    print(json.dumps(gone, indent=2, ensure_ascii=False))

    checks = [
        ("create_201", created == 201),
        ("get_200", fetched_status == 200),
        ("ingress_only_bastion", cidrs == [str(args.bastion_cidr)]),
        ("default_sg_not_bound", not default_bound),
        ("no_internet_rule", not internet),
        ("delete_200", deleted_status == 200 and bool(deleted.get("deleted"))),
        ("get_after_delete_404", gone_status == 404),
    ]
    for label, ok in checks:
        print("ASSERT " + label + "=" + ("1" if ok else "0"))
    failed = [label for label, ok in checks if not ok]
    if failed:
        print("RESULT FAIL " + ",".join(failed))
        server.shutdown(); server.server_close()
        return 1

    if args.screenshot:
        shot = capture_screenshot(Path(args.screenshot), fetched, args.width)
        print("SCREENSHOT " + str(args.screenshot))
        print("SCREENSHOT_SIZE " + str(shot["width"]) + "x" + str(shot["height"]))
        print("SCREENSHOT_BYTES " + str(shot["bytes"]))
        print("SCREENSHOT_SHA256 " + shot["sha256"])
        print("SCREENSHOT_BROWSER " + shot["browser"])

    print("RESULT PASS")
    server.shutdown(); server.server_close()
    print("EXIT=0")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # keep a machine-readable failure line
        print("RESULT FAIL " + str(exc), file=sys.stderr)
        raise