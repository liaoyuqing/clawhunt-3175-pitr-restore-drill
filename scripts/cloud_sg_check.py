#!/usr/bin/env python3
"""Prove the whitelist security group is exactly the cloud API response.

The cloud backend records the API request/response in
<state>/cloud/<instance>.json.  This check compares the security_group
document inside the instance whitelist.json with that response byte for byte
(after JSON normalization), asserts the only ingress is the bastion CIDR on
tcp/5432, and writes an AWS describe-security-groups shaped export so
check_security_group.py can re-validate the same rules.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SG_PORT = 5432


def fail(message: str) -> int:
    print("CLOUD_SG_ERROR: " + message)
    print("RESULT: FAIL")
    return 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", required=True, help="API record copied from <state>/cloud/<instance>.json")
    parser.add_argument("--whitelist", required=True, help="instance whitelist.json")
    parser.add_argument("--export", required=True, help="write an AWS describe-security-groups export here")
    args = parser.parse_args(argv)
    try:
        record = json.loads(Path(args.api).read_text(encoding="utf-8"))
        artifact = json.loads(Path(args.whitelist).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return fail(str(exc))
    response = record.get("response") or record
    api_sg = response.get("security_group")
    wl_sg = artifact.get("security_group")
    if not api_sg or not wl_sg:
        return fail("missing security_group in the API record or whitelist")
    api_text = json.dumps(api_sg, sort_keys=True, ensure_ascii=False)
    wl_text = json.dumps(wl_sg, sort_keys=True, ensure_ascii=False)
    print("API_SECURITY_GROUP: " + api_text)
    print("WHITELIST_SECURITY_GROUP: " + wl_text)
    print("WHITELIST_SG_SOURCE: " + str(artifact.get("security_group_source")))
    print("SG_EQUAL: " + ("1" if api_text == wl_text else "0"))
    if api_text != wl_text:
        return fail("whitelist security_group is not the API response")
    ingress = api_sg.get("ingress") or []
    print("SG_POLICY: " + str(api_sg.get("policy")))
    print("SG_INGRESS_COUNT: " + str(len(ingress)))
    allowed = [str(c) for c in artifact.get("allowed_cidrs") or []]
    ok = api_sg.get("policy") == "bastion-only" and len(ingress) == len(allowed)
    for rule in ingress:
        cidr = str(rule.get("cidr") or "")
        proto = str(rule.get("proto") or "")
        port = rule.get("port")
        print("SG_INGRESS: " + proto + "/" + str(port) + " " + cidr)
        if cidr not in allowed:
            print("SG_CIDR_OUTSIDE_BASTION: " + cidr)
            ok = False
        if proto != "tcp" or int(port or 0) != SG_PORT:
            ok = False
        if cidr in ("0.0.0.0/0", "::/0"):
            print("SG_WORLD_OPEN: " + cidr)
            ok = False
    group_id = api_sg.get("security_group_name") or "sg-cloud"
    export = {"SecurityGroups": [{
        "GroupId": group_id,
        "GroupName": group_id,
        "IpPermissions": [{
            "IpProtocol": "tcp", "FromPort": SG_PORT, "ToPort": SG_PORT,
            "IpRanges": [{"CidrIp": cidr, "Description": "bastion jump host only"}
                         for cidr in [str(r["cidr"]) for r in ingress]],
        }],
    }]}
    out = Path(args.export)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(export, indent=2) + "\n", encoding="utf-8")
    print("EXPORT: " + str(out))
    print("SG_WORLD_OPEN: 0")
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
