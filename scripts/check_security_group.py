#!/usr/bin/env python3
"""Compare an AWS security-group export with the drill whitelist.

The drill writes whitelist.json and a pg_hba fragment, but a local fixture is
not proof of the cloud side.  Before a production drill the operator exports
the real group and this script fails closed on any difference:

    aws ec2 describe-security-groups --group-ids <id> > sg.json
    python scripts/check_security_group.py --export sg.json \
        --expected docs/evidence/whitelist.json

Only the expected CIDR/port combinations (including the bastion source) may
appear as allow rules.  Extra rules, duplicate rules and missing rules are
printed as DRIFT lines and make the process exit 1.  The sample fixtures under
docs/evidence/samples are explicitly marked as non-production.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import sys
from collections import Counter
from pathlib import Path


def normalize_protocol(value) -> str:
    text = str(value or "tcp").strip().lower()
    return {"6": "tcp", "17": "udp", "1": "icmp", "-1": "all"}.get(text, text)


def normalize_port(value) -> str:
    if value is None:
        return "all"
    text = str(value).strip()
    if text in ("", "-1", "all"):
        return "all"
    if "-" in text:
        return text
    return text


def normalize_source(value) -> str:
    text = str(value or "").strip()
    if not text:
        return "none"
    if text.startswith("sg-") or text.startswith("pl-"):
        return text
    try:
        return str(ipaddress.ip_network(text, strict=False))
    except ValueError:
        return text


def expected_rules(path: Path) -> tuple[list[dict], list[str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    allowed = [normalize_source(c) for c in data.get("allowed_cidrs", [])]
    ingress = data.get("security_group", {}).get("ingress", [])
    rules = []
    for raw in ingress:
        # whitelist.json from the cloud backend stores the API response shape
        # (cidr/proto); the local fixtures use source/protocol. Accept both.
        rules.append({
            "protocol": normalize_protocol(raw.get("protocol", raw.get("proto"))),
            "port": normalize_port(raw.get("port")),
            "source": normalize_source(raw.get("source", raw.get("cidr"))),
            "description": str(raw.get("description", "")),
        })
    return rules, allowed


def observed_rules(data: dict) -> tuple[list[dict], list[str]]:
    groups = data.get("SecurityGroups") or data.get("security_groups") or []
    if not isinstance(groups, list):
        raise ValueError("SecurityGroups is not a list")
    observed = []
    ids = []
    for group in groups:
        group_id = str(group.get("GroupId") or group.get("GroupName") or "unknown")
        ids.append(group_id)
        for permission in group.get("IpPermissions", []) or []:
            protocol = normalize_protocol(permission.get("IpProtocol"))
            port = ("all" if protocol == "all"
                    else normalize_port(permission.get("FromPort"))
                    if permission.get("FromPort") == permission.get("ToPort")
                    else normalize_port(str(permission.get("FromPort")) + "-"
                                        + str(permission.get("ToPort"))))
            if permission.get("FromPort") is None and permission.get("ToPort") is None:
                port = "all"
            entries = []
            for range_ in permission.get("IpRanges", []) or []:
                entries.append((normalize_source(range_.get("CidrIp")),
                                str(range_.get("Description", ""))))
            for range_ in permission.get("Ipv6Ranges", []) or []:
                entries.append((normalize_source(range_.get("CidrIpv6")),
                                str(range_.get("Description", ""))))
            for pair in permission.get("UserIdGroupPairs", []) or []:
                entries.append((normalize_source(pair.get("GroupId")),
                                str(pair.get("Description", ""))))
            for prefix in permission.get("PrefixListIds", []) or []:
                entries.append((normalize_source(prefix.get("PrefixListId")),
                                str(prefix.get("Description", ""))))
            for source, description in entries:
                observed.append({"protocol": protocol, "port": port,
                                 "source": source, "description": description,
                                 "group": group_id})
    return observed, ids


def evaluate(export: Path, expected: Path, label: str) -> int:
    print("CHECK: " + label)
    print("EXPORT: " + str(export))
    print("EXPECTED: " + str(expected))
    try:
        export_data = json.loads(export.read_text(encoding="utf-8"))
        rules, allowed = expected_rules(expected)
        observed, ids = observed_rules(export_data)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("SECURITY_GROUP_ERROR: " + str(exc))
        print("SECURITY_GROUP_RESULT: CONFIG_ERROR")
        return 2

    print("SG_COUNT: " + str(len(ids)))
    print("SG_IDS: " + (", ".join(ids) or "-"))
    print("EXPECTED_RULES: " + str(len(rules)))
    print("OBSERVED_RULES: " + str(len(observed)))
    config_ok = True
    for rule in rules:
        source = rule["source"]
        if source.startswith("sg-") or source.startswith("pl-"):
            print("EXPECTED_RULE: " + rule["protocol"] + "/" + rule["port"]
                  + " " + source + " (security-group/prefix-list source)")
            continue
        print("EXPECTED_RULE: " + rule["protocol"] + "/" + rule["port"]
              + " " + source)
        try:
            candidate = ipaddress.ip_network(source, strict=False)
        except ValueError:
            print("EXPECTED_CONFIG_ERROR: invalid CIDR " + source)
            config_ok = False
            continue
        in_bastion = False
        for parent in allowed:
            try:
                if candidate.subnet_of(ipaddress.ip_network(parent, strict=False)):
                    in_bastion = True
            except (ValueError, TypeError):
                continue
        if allowed and not in_bastion:
            print("EXPECTED_CONFIG_ERROR: source " + source + " is not inside allowed_cidrs")
            config_ok = False
    if not rules:
        print("EXPECTED_CONFIG_ERROR: security_group.ingress is empty")
        config_ok = False

    expected_keys = {(r["protocol"], r["port"], r["source"]) for r in rules}
    observed_keys = Counter((r["protocol"], r["port"], r["source"]) for r in observed)
    matched = sum(min(observed_keys[key], 1) for key in expected_keys)
    print("MATCHED_RULES: " + str(matched))
    drift = 0
    for rule in observed:
        key = (rule["protocol"], rule["port"], rule["source"])
        if key not in expected_keys:
            print("DRIFT_EXTRA: " + rule["protocol"] + "/" + rule["port"]
                  + " " + rule["source"] + " description="
                  + (rule["description"] or "-") + " group=" + rule["group"])
            drift += 1
    for key in expected_keys - set(observed_keys):
        print("DRIFT_MISSING: " + key[0] + "/" + key[1] + " " + key[2])
        drift += 1
    for key, count in observed_keys.items():
        if key in expected_keys and count > 1:
            print("DRIFT_DUPLICATE: " + key[0] + "/" + key[1] + " " + key[2]
                  + " count=" + str(count))
            drift += count - 1
    print("DRIFT_COUNT: " + str(drift))
    ok = config_ok and drift == 0 and matched == len(expected_keys)
    print("SECURITY_GROUP_RESULT: " + ("PASS" if ok else "DRIFT"))
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="check_security_group.py",
        description="fail closed when a cloud security-group export drifts from the whitelist",
    )
    parser.add_argument("--export", required=True,
                        help="AWS describe-security-groups JSON export")
    parser.add_argument("--expected", default="docs/evidence/whitelist.json",
                        help="whitelist.json carrying security_group.ingress")
    parser.add_argument("--drift-export", default=None,
                        help="optional known-good/bad fixture; run both cases for CI evidence")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    expected = Path(args.expected)
    export = Path(args.export)
    if args.drift_export:
        print("=== PASS CASE ===")
        pass_code = evaluate(export, expected, "pass-fixture")
        print("PASS_CASE_EXIT: " + str(pass_code))
        print("=== DRIFT CASE ===")
        drift_code = evaluate(Path(args.drift_export), expected, "drift-fixture")
        print("DRIFT_CASE_EXIT: " + str(drift_code))
        ok = pass_code == 0 and drift_code == 1
        print("SELF_TEST_RESULT: " + ("PASS" if ok else "FAIL"))
        return 0 if ok else 1
    return evaluate(export, expected, "export")


if __name__ == "__main__":
    sys.exit(main())
