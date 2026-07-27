#!/usr/bin/env python3
"""
Architecture standards, executed as rules against the Structurizr model.

Reads the workspace JSON produced by `structurizr export -format json` and
checks it against the standards in governance/STANDARDS.md. Every finding
cites the standard it violates.

Stdlib only, so it runs anywhere a build agent runs.

    python3 governance/validate_architecture.py build/workspace.json

Exit codes: 0 clean or warnings only, 1 one or more errors, 2 bad invocation.
"""

import json
import os
import sys
from dataclasses import dataclass, field

CRITICALITY = {"tier-1", "tier-2", "tier-3"}
CLASSIFICATION = {"public", "internal", "confidential", "restricted"}
PLACEHOLDERS = ("todo", "tbd", "xxx", "fixme", "???")
MIN_DESCRIPTION = 20


# --------------------------------------------------------------------------
# model flattening
# --------------------------------------------------------------------------

@dataclass
class Element:
    id: str
    name: str
    path: str
    kind: str                      # person | system | container | component
    description: str
    technology: str
    tags: set
    props: dict
    relationships: list = field(default_factory=list)


def _tags(raw):
    return {t.strip() for t in (raw or "").split(",") if t.strip()}


def flatten(workspace):
    """Walk the model into a flat list of elements with dotted paths."""
    elements = []
    model = workspace.get("model", {})

    def add(node, kind, path):
        el = Element(
            id=node.get("id", ""),
            name=node.get("name", ""),
            path=path,
            kind=kind,
            description=node.get("description") or "",
            technology=node.get("technology") or "",
            tags=_tags(node.get("tags")),
            props=node.get("properties") or {},
            relationships=node.get("relationships") or [],
        )
        elements.append(el)
        return el

    for person in model.get("people", []):
        add(person, "person", person.get("name", ""))

    for system in model.get("softwareSystems", []):
        sys_path = system.get("name", "")
        add(system, "system", sys_path)
        for container in system.get("containers", []):
            c_path = f"{sys_path} / {container.get('name','')}"
            add(container, "container", c_path)
            for component in container.get("components", []):
                add(component, "component", f"{c_path} / {component.get('name','')}")

    return elements


def viewed_element_ids(workspace):
    """Every element id that appears in at least one view."""
    seen = set()
    views = workspace.get("views", {})
    for key in ("systemLandscapeViews", "systemContextViews", "containerViews",
                "componentViews", "deploymentViews", "dynamicViews"):
        for view in views.get(key, []):
            for item in view.get("elements", []) or []:
                seen.add(item.get("id"))
    return seen


# --------------------------------------------------------------------------
# findings
# --------------------------------------------------------------------------

@dataclass
class Finding:
    rule: str
    severity: str                  # error | warning
    where: str
    message: str


def check(workspace):
    elements = flatten(workspace)
    by_id = {e.id: e for e in elements}
    findings = []

    def fail(rule, severity, where, message):
        findings.append(Finding(rule, severity, where, message))

    # ARC-001 — every container declares its technology
    for el in elements:
        if el.kind == "container" and not el.technology.strip():
            fail("ARC-001", "error", el.path,
                 "Container does not declare a technology.")

    # ARC-002 — descriptions are meaningful, not placeholders
    for el in elements:
        if len(el.description.strip()) < MIN_DESCRIPTION:
            fail("ARC-002", "warning", el.path,
                 f"Description is missing or shorter than {MIN_DESCRIPTION} characters.")
        haystack = f"{el.description} {el.technology}".lower()
        if any(p in haystack for p in PLACEHOLDERS):
            fail("ARC-002", "error", el.path,
                 "Placeholder text left in the model.")

    # ARC-003 — every system and container has a named owner
    for el in elements:
        if el.kind in ("system", "container") and not el.props.get("owner"):
            fail("ARC-003", "error", el.path,
                 "No owner property. Every system and container needs a named owner.")

    # ARC-004 — criticality is declared and from the approved set
    for el in elements:
        if el.kind != "container":
            continue
        tier = el.props.get("criticality")
        if not tier:
            fail("ARC-004", "error", el.path, "No criticality property.")
        elif tier not in CRITICALITY:
            fail("ARC-004", "error", el.path,
                 f"Criticality '{tier}' is not one of {sorted(CRITICALITY)}.")

    # ARC-005 — data stores carry a data classification
    for el in elements:
        if "Data Store" not in el.tags:
            continue
        classification = el.props.get("dataClassification")
        if not classification:
            fail("ARC-005", "error", el.path,
                 "Data store has no dataClassification property.")
        elif classification not in CLASSIFICATION:
            fail("ARC-005", "error", el.path,
                 f"Classification '{classification}' is not one of {sorted(CLASSIFICATION)}.")

    # ARC-006 / ARC-007 — relationship hygiene and boundary crossings.
    # Structurizr derives parent-level rollups from child relationships; those
    # carry linkedRelationshipId and do not inherit properties. Judge only the
    # declared edge, or every ADR reference gets reported twice as missing.
    for el in elements:
        for rel in el.relationships:
            if rel.get("linkedRelationshipId"):
                continue
            target = by_id.get(rel.get("destinationId"))
            label = rel.get("description") or "(unlabelled)"
            where = f"{el.path} -> {target.path if target else '?'}"

            if not (rel.get("technology") or "").strip():
                fail("ARC-006", "error", where,
                     f"Relationship '{label}' does not declare a technology.")

            if target and "External" in target.tags:
                if not (rel.get("properties") or {}).get("adr"):
                    fail("ARC-007", "error", where,
                         f"Crosses the trust boundary with no ADR reference on '{label}'.")

    # ARC-008 — no element defined but never shown in a view
    shown = viewed_element_ids(workspace)
    for el in elements:
        if el.kind == "component":
            continue
        if el.id not in shown:
            fail("ARC-008", "warning", el.path,
                 "Defined in the model but not present in any view.")

    return elements, findings


# --------------------------------------------------------------------------
# reporting
# --------------------------------------------------------------------------

RULE_TITLES = {
    "ARC-001": "Containers declare their technology",
    "ARC-002": "Descriptions are meaningful and free of placeholders",
    "ARC-003": "Systems and containers have a named owner",
    "ARC-004": "Containers declare an approved criticality tier",
    "ARC-005": "Data stores declare a data classification",
    "ARC-006": "Relationships declare a technology",
    "ARC-007": "Trust boundary crossings reference an ADR",
    "ARC-008": "Every modelled element appears in a view",
}


def to_markdown(elements, findings):
    errors = [f for f in findings if f.severity == "error"]
    warnings = [f for f in findings if f.severity == "warning"]
    counts = {}
    for el in elements:
        counts[el.kind] = counts.get(el.kind, 0) + 1

    lines = ["## Architecture validation", ""]
    inventory = ", ".join(f"{v} {k}{'s' if v != 1 else ''}"
                          for k, v in sorted(counts.items()))
    lines.append(f"Model: {inventory}.")
    lines.append("")
    lines.append(f"**{len(errors)} error(s), {len(warnings)} warning(s)** "
                 f"across {len(RULE_TITLES)} standards.")
    lines.append("")

    if findings:
        lines += ["| Standard | Severity | Where | Finding |",
                  "| --- | --- | --- | --- |"]
        for f in sorted(findings, key=lambda x: (x.severity != "error", x.rule)):
            lines.append(f"| `{f.rule}` | {f.severity} | {f.where} | {f.message} |")
        lines.append("")
        cited = sorted({f.rule for f in findings})
        lines.append("Standards cited: " +
                     "; ".join(f"**{r}** {RULE_TITLES.get(r, '')}" for r in cited))
    else:
        lines.append("No findings. The model satisfies every published standard.")

    return "\n".join(lines) + "\n"


def main(argv):
    if len(argv) != 2:
        print("usage: validate_architecture.py <workspace.json>", file=sys.stderr)
        return 2

    try:
        with open(argv[1], encoding="utf-8") as handle:
            workspace = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Could not read the exported workspace: {exc}", file=sys.stderr)
        return 2

    elements, findings = check(workspace)
    errors = [f for f in findings if f.severity == "error"]
    warnings = [f for f in findings if f.severity == "warning"]

    width = max((len(f.where) for f in findings), default=0)
    for f in sorted(findings, key=lambda x: (x.severity != "error", x.rule)):
        marker = "ERROR  " if f.severity == "error" else "warning"
        print(f"{marker} {f.rule}  {f.where.ljust(width)}  {f.message}")

    print(f"\n{len(elements)} elements checked against {len(RULE_TITLES)} standards: "
          f"{len(errors)} error(s), {len(warnings)} warning(s).")

    report = to_markdown(elements, findings)
    os.makedirs("build", exist_ok=True)
    with open("build/architecture-report.md", "w", encoding="utf-8") as handle:
        handle.write(report)

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write(report)

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
