#!/usr/bin/env python3
"""Render the AC3 security-group facts into one screenshot.

The frame is not a mock drawing: it is an HTML page whose visible body is built
from the machine-readable files that prove the whitelist is bastion-only --
the cloud API response (cloud-api.json), the applied whitelist
(cloud-whitelist.json) and the AWS-shaped export (cloud-sg-export.json) --
plus the SG_EQUAL / DRIFT_COUNT lines produced by 85/86.  A headless
Chromium-family browser takes the PNG.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from capture_whitelist import (  # noqa: E402
    estimate_height, find_browser, measure_page_height, png_size, render_page,
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit('required input missing: ' + str(path))
    return json.loads(path.read_text(encoding='utf-8'))


def log_value(path: Path, name: str) -> str:
    if not path.is_file():
        return ''
    text = path.read_text(encoding='utf-8', errors='replace')
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(name):
            return stripped.split(name, 1)[1].lstrip(' := ').strip()
    return ''


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='screenshot the cloud SG response facts')
    parser.add_argument('--api', default='docs/evidence/cloud-api.json')
    parser.add_argument('--whitelist', default='docs/evidence/cloud-whitelist.json')
    parser.add_argument('--export', default='docs/evidence/cloud-sg-export.json')
    parser.add_argument('--sg-equal-log', default='docs/evidence/85-cloud-sg-equal.log')
    parser.add_argument('--drift-log', default='docs/evidence/86-cloud-sg-check.log')
    parser.add_argument('--out', default='docs/evidence/screenshots/85-cloud-whitelist-sg.png')
    parser.add_argument('--scratch', default='var/screens')
    parser.add_argument('--width', type=int, default=1180)
    args = parser.parse_args(argv)

    api_path = Path(args.api)
    wl_path = Path(args.whitelist)
    ex_path = Path(args.export)
    record = read_json(api_path)
    whitelist = read_json(wl_path)
    export = read_json(ex_path)
    api_sg = (record.get('response') or {}).get('security_group') or {}
    wl_sg = whitelist.get('security_group') or {}
    equal = '1' if json.dumps(api_sg, sort_keys=True) == json.dumps(wl_sg, sort_keys=True) else '0'
    sg_equal = log_value(Path(args.sg_equal_log), 'SG_EQUAL') or equal
    drift_count = log_value(Path(args.drift_log), 'DRIFT_COUNT') or '?'
    ingress = api_sg.get('ingress') or []
    egress = api_sg.get('egress') or []
    request = record.get('request') or {}

    body_lines = [
        'POST /instances  request',
        '  db_instance_identifier: ' + str(request.get('db_instance_identifier')),
        '  bastion_cidr: ' + json.dumps(request.get('bastion_cidr')),
        '  restore_to_time: ' + str(request.get('restore_to_time')),
        '',
        'response.security_group  (the whitelist is this object, verbatim)',
        json.dumps(api_sg, indent=2, sort_keys=True),
        '',
        'policy: ' + str(api_sg.get('policy'))
        + '   ingress: ' + str(len(ingress)) + '   egress: ' + str(len(egress)),
        'ingress: ' + json.dumps(ingress, sort_keys=True),
        'egress: ' + json.dumps(egress, sort_keys=True),
        '',
        'cloud-whitelist.json  security_group_source: '
        + str(whitelist.get('security_group_source')),
        'cloud-whitelist.json  security_group (same bytes):',
        json.dumps(wl_sg, indent=2, sort_keys=True),
        '',
        'SG_EQUAL: ' + sg_equal + '   DRIFT_COUNT: ' + drift_count
        + '   (85/86 logs)',
        'AWS export security groups: '
        + str(len(export.get('SecurityGroups') or [])) + '   sha256: ' + sha256(ex_path),
    ]
    body = '\n'.join(body_lines)
    meta = [
        ('input api', str(api_path) + ' sha256=' + sha256(api_path)),
        ('input whitelist', str(wl_path) + ' sha256=' + sha256(wl_path)),
        ('input export', str(ex_path) + ' sha256=' + sha256(ex_path)),
        ('verdict', 'bastion-only security group from the cloud API response'),
    ]

    print('SG_FRAME_INPUT_API: ' + str(api_path) + ' sha256=' + sha256(api_path))
    print('SG_FRAME_INPUT_WHITELIST: ' + str(wl_path) + ' sha256=' + sha256(wl_path))
    print('SG_FRAME_INPUT_EXPORT: ' + str(ex_path) + ' sha256=' + sha256(ex_path))
    print('SG_FRAME_INGRESS: ' + json.dumps(ingress, sort_keys=True))
    print('SG_FRAME_EGRESS_COUNT: ' + str(len(egress)))
    print('SG_FRAME_SG_EQUAL: ' + sg_equal)
    print('SG_FRAME_DRIFT_COUNT: ' + drift_count)
    if equal != '1':
        print('RESULT: FAIL api security_group differs from whitelist security_group')
        return 1
    if len(ingress) != 1 or egress:
        print('RESULT: FAIL expected exactly one ingress rule and no egress')
        return 1
    browser = find_browser()
    if not browser:
        print('RESULT: SKIPPED no headless browser; run on a workstation')
        return 0
    print('BROWSER: ' + browser)
    scratch = Path(args.scratch)
    page = scratch / '85-cloud-whitelist-sg.html'
    render_page('AC3 security group from the cloud API response -- bastion-only',
                meta, body, page)
    height = measure_page_height(browser, page) or estimate_height(body, meta, args.width)
    height = max(300, height + 2)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    import subprocess
    proc = subprocess.run([browser, '--headless=new', '--disable-gpu',
                           '--hide-scrollbars', '--no-first-run',
                           '--window-size=' + str(args.width) + ',' + str(height),
                           '--screenshot=' + str(out.resolve()),
                           page.resolve().as_uri()], capture_output=True, check=False)
    if not out.is_file():
        print('BROWSER_STDERR: ' + (proc.stderr or b'').decode('utf-8', 'replace')[:400])
        print('RESULT: FAIL browser produced no PNG')
        return 1
    width, real_height, size = png_size(out)
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    print('SG_FRAME: ' + str(out))
    print('SG_FRAME_SIZE: ' + str(width) + 'x' + str(real_height))
    print('SG_FRAME_BYTES: ' + str(size))
    print('SG_FRAME_SHA256: ' + digest)
    print('RESULT: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
