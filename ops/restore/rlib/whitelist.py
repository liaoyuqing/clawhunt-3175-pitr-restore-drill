"""Bastion-only access policy for temporary restore instances.

The drill instance must never be reachable from the internet: the runbook says
the whitelist may contain the bastion subnet and nothing else. Every generated
rule file is produced here and asserted before the instance is handed out.
"""

from __future__ import annotations

import ipaddress
import json
from datetime import datetime, timezone

from .errors import WhitelistError

DEFAULT_BASTION = "10.20.5.0/24"
POLICY_NAME = "bastion-only"


def normalize_cidrs(values) -> list[str]:
    """Return a sorted, de-duplicated list of network strings.

    Raises :class:`WhitelistError` for anything that is not a valid network.
    """
    networks = []
    for value in values:
        text = str(value).strip()
        if not text:
            raise WhitelistError("empty CIDR in the whitelist")
        try:
            network = ipaddress.ip_network(text, strict=False)
        except ValueError as exc:
            raise WhitelistError(f"invalid CIDR {text!r}: {exc}") from exc
        networks.append(network)
    networks = sorted(set(networks), key=lambda n: (n.version, int(n.network_address), n.prefixlen))
    return [str(n) for n in networks]


def assert_bastion_only(cidrs, allowed=None) -> list[str]:
    """Fail unless every CIDR is inside one of the bastion networks.

    ``allowed`` defaults to the configured bastion subnets. A rule such as
    ``0.0.0.0/0`` is rejected because it is not a subnet of the bastion range.
    """
    allowed_nets = [ipaddress.ip_network(a, strict=False) for a in (allowed or [DEFAULT_BASTION])]
    normalized = normalize_cidrs(cidrs)
    if not normalized:
        raise WhitelistError("the whitelist is empty; the bastion subnet must be present")
    offenders = []
    for text in normalized:
        network = ipaddress.ip_network(text)
        if not any(network.subnet_of(a) for a in allowed_nets if a.version == network.version):
            offenders.append(text)
    if offenders:
        raise WhitelistError(
            "whitelist contains addresses outside the bastion subnets: " + ", ".join(offenders),
            details={"offenders": offenders,
                     "allowed": [str(a) for a in allowed_nets]},
        )
    return normalized


def pg_hba_fragment(cidrs, *, database: str = "all", user: str = "all",
                    method: str = "scram-sha-256") -> str:
    """Render a pg_hba.conf fragment that only admits the given networks."""
    lines = [
        "# --- restore drill: bastion-only access (managed by ops/restore) ---",
        "# every entry below is generated from the drill whitelist",
    ]
    for cidr in normalize_cidrs(cidrs):
        lines.append(f"host    {database:<12}{user:<12}{cidr:<20}{method}")
    lines.append("# --- end of restore drill fragment ---")
    return "\n".join(lines) + "\n"


def security_group(instance: str, cidrs, *, region: str = "cn-north-test-1",
                   port: int = 5432) -> dict:
    """Cloud security-group document equivalent to the pg_hba fragment."""
    normalized = assert_bastion_only(cidrs)
    return {
        "security_group_name": f"sg-{instance}",
        "region": region,
        "policy": POLICY_NAME,
        "ingress": [
            {"protocol": "tcp", "port": port, "source": cidr,
             "description": "bastion jump host only"}
            for cidr in normalized
        ],
        "egress": [],
    }


def build_artifact(instance: str, cidrs, *, backend: str, region: str = "cn-north-test-1",
                   port: int = 5432, generated_at: datetime | None = None) -> dict:
    """Build the machine readable whitelist artifact for one instance."""
    normalized = assert_bastion_only(cidrs)
    stamp = (generated_at or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "instance": instance,
        "backend": backend,
        "generated_at": stamp,
        "policy": POLICY_NAME,
        "allowed_cidrs": normalized,
        "denied_cidrs": ["0.0.0.0/0", "::/0"],
        "pg_hba_fragment": pg_hba_fragment(normalized),
        "security_group": security_group(instance, normalized, region=region, port=port),
    }


def render_text(artifact: dict) -> str:
    """Human readable whitelist report used as drill evidence."""
    lines = [
        f"instance: {artifact['instance']}",
        f"backend: {artifact['backend']}",
        f"generated_at: {artifact['generated_at']}",
        f"policy: {artifact['policy']}",
        f"allowed_cidrs: {', '.join(artifact['allowed_cidrs'])}",
        f"denied_cidrs: {', '.join(artifact['denied_cidrs'])}",
        "",
        "pg_hba.conf fragment:",
        artifact["pg_hba_fragment"].rstrip("\n"),
        "",
        "security group:",
        json.dumps(artifact["security_group"], indent=2, ensure_ascii=False),
        "",
    ]
    applied = artifact.get("pg_hba")
    if applied:
        lines.extend([
            "pg_hba.conf written before start:",
            str(applied.get("text", "")).rstrip("\n"),
            "",
            "pg_hba_file_rules reported by the running server:",
            json.dumps(applied.get("server_rules") or [], indent=2, ensure_ascii=False),
            "",
        ])
    return "\n".join(lines)


def load_artifact(path) -> dict:
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or "allowed_cidrs" not in data:
        raise WhitelistError(f"{path} is not a whitelist artifact")
    return data
