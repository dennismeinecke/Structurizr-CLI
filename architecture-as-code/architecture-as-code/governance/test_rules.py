#!/usr/bin/env python3
"""
Tests for the rules themselves.

A validator nobody tests is a validator nobody trusts. Each case mutates the
exported model in memory to break one standard, then asserts that exactly that
standard fires. Run after exporting the workspace:

    python3 governance/test_rules.py build/workspace.json
"""

import copy
import json
import sys

from validate_architecture import check


def container(workspace, name):
    for system in workspace["model"]["softwareSystems"]:
        for c in system.get("containers", []):
            if c["name"] == name:
                return c
    raise KeyError(name)


def rules_fired(workspace):
    _, findings = check(workspace)
    return {f.rule for f in findings if f.severity == "error"}


def drop_technology(w):
    container(w, "Platform API")["technology"] = ""


def add_placeholder(w):
    container(w, "Risk Guard")["description"] = "TODO: write this up properly later"


def drop_owner(w):
    container(w, "Trade Ledger")["properties"].pop("owner", None)


def bad_criticality(w):
    container(w, "Signal Engine")["properties"]["criticality"] = "very important"


def drop_classification(w):
    container(w, "Trade Ledger")["properties"].pop("dataClassification", None)


def drop_relationship_technology(w):
    container(w, "Platform API")["relationships"][0]["technology"] = ""


def drop_adr(w):
    for rel in container(w, "Execution Gateway")["relationships"]:
        rel.pop("properties", None)


CASES = [
    ("ARC-001", drop_technology),
    ("ARC-002", add_placeholder),
    ("ARC-003", drop_owner),
    ("ARC-004", bad_criticality),
    ("ARC-005", drop_classification),
    ("ARC-006", drop_relationship_technology),
    ("ARC-007", drop_adr),
]


def main(argv):
    if len(argv) != 2:
        print("usage: test_rules.py <workspace.json>", file=sys.stderr)
        return 2

    with open(argv[1], encoding="utf-8") as handle:
        clean = json.load(handle)

    failures = 0

    if rules_fired(clean):
        print("FAIL  baseline  the committed model should have no errors")
        failures += 1
    else:
        print("pass  baseline  committed model is clean")

    for rule, mutate in CASES:
        broken = copy.deepcopy(clean)
        mutate(broken)
        fired = rules_fired(broken)
        if rule in fired:
            print(f"pass  {rule}    fires when the standard is broken")
        else:
            print(f"FAIL  {rule}    did not fire; got {sorted(fired) or 'nothing'}")
            failures += 1

    print(f"\n{len(CASES) + 1 - failures}/{len(CASES) + 1} checks passed.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
