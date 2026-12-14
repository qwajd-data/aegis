from __future__ import annotations

from aegis.paths import find_root


def test_site_catalog_matches_agent_catalog() -> None:
    root = find_root()
    names = (
        "facilities.json",
        "emissions.json",
        "corpus.json",
        "policy_rules.json",
        "pii_patterns.json",
        "tenants.json",
        "audit_sample.json",
    )
    for name in names:
        assert (root / "data" / name).read_bytes() == (root / "site" / "data" / name).read_bytes()
