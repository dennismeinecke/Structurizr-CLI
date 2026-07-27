# Architecture as Code — reference implementation

A working example of the whole loop: one real system modelled in Structurizr
DSL, architecture standards written as executable rules, both enforced in CI,
diagrams produced as build output.

The model is the source of truth. Diagrams are generated views of it and are
never edited by hand.

## Run it

Requires Java 17+ and Python 3.9+. Nothing else — the validator is stdlib only.

```bash
git clone <this repo> && cd <this repo>
./validate.sh
```

That downloads the pinned Structurizr CLI, parses the model, exports the
workspace and diagrams to `build/`, tests the rules, and enforces the
standards. Roughly fifteen seconds cold, four seconds warm. It is the same
command CI runs, which is the point: a developer never learns about a
violation from a review board.

To see a failure, delete the `dataClassification` property from the Trade
Ledger container in `workspace.dsl` and run it again. You get:

```
ERROR   ARC-005  Trading Platform / Trade Ledger  Data store has no dataClassification property.
```

Every finding names the standard it violates and where. No finding is a
matter of opinion.

## Layout

```
workspace.dsl                        the model — the only hand-authored artifact
governance/STANDARDS.md              the standards catalog, one row per rule
governance/validate_architecture.py  the rules, executable
governance/test_rules.py             proof each rule fires when its standard breaks
.github/workflows/architecture.yml   the four gates, on every push and PR
validate.sh                          identical run, locally
build/                               generated — diagrams, workspace JSON, report
```

## The gates

1. **Parse.** Does the model satisfy Structurizr's own schema.
2. **Export.** Produce the workspace JSON and the Mermaid diagrams.
3. **Test the rules.** A validator nobody tests is a validator nobody trusts.
4. **Enforce the standards.** Errors fail the build. Warnings are reported.

On a pull request the findings are posted as a single comment that updates in
place, so the discussion happens where the change is, not in a separate tool.

## Notes from building it

**Implied relationships.** Structurizr derives parent-level relationships from
child ones. Those rollups carry `linkedRelationshipId` and do not inherit
properties, so the first version of ARC-007 reported every ADR reference as
missing — twice. Rules judge declared edges only. Worth knowing before you
write your own.

**Warnings before errors.** Every new standard ships advisory and is promoted
once the override rate on real submissions is near zero. Rules that arrive
blocking get exceptions written against them on day one.

**Where this stops.** The rules check presence, form, and consistency. They do
not judge whether a design is *good*, and `governance/STANDARDS.md` lists what
is deliberately left to a reviewer. Anything whose failure is silent and whose
blast radius is regulatory — control mapping, classification correctness —
stays with a human.

## Where it goes next

- Drift detection: reconcile the model against Terraform state and cloud
  resource tags, and report elements that exist in one and not the other.
- Model maintenance in the same PR as the change it describes, so the model
  cannot go stale by omission.
- LLM assistance layered on top, drafting the gap narrative for findings the
  deterministic rules surface — advisory, cited, and never issuing a decision.
