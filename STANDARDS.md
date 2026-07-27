# Architecture standards

Each standard here has exactly one executable rule in `validate_architecture.py`,
and each rule has a test in `test_rules.py` proving it fires. A standard with no
rule is a preference; a rule with no standard is a surprise.

Errors block the merge. Warnings are reported and tracked but do not block —
that separation is deliberate, because a gate that blocks on taste gets routed
around.

| ID | Standard | Severity | Why |
| --- | --- | --- | --- |
| ARC-001 | Every container declares its technology. | error | A container with no stated technology cannot be assessed for patching, licensing, or support lifecycle. |
| ARC-002 | Descriptions are meaningful and contain no placeholder text. | error / warning | Placeholders are an error because they ship untruths. A short description is a warning because judging prose is not a merge gate. |
| ARC-003 | Every system and container names an owner. | error | Unowned components have no one to accept residual risk or answer an exception request. |
| ARC-004 | Every container declares a criticality of `tier-1`, `tier-2`, or `tier-3`. | error | Tier drives resiliency, monitoring, and recovery expectations downstream. |
| ARC-005 | Data stores declare a classification of `public`, `internal`, `confidential`, or `restricted`. | error | Classification drives residency, encryption, and retention. It fails silently if left implicit, so it is checked mechanically and never inferred. |
| ARC-006 | Every relationship declares a technology. | error | An unlabelled edge hides the protocol, so it hides the threat surface. |
| ARC-007 | Every relationship crossing to an external system references an ADR. | error | Trust boundary crossings are decisions of record. The rule checks that a decision exists, not whether it was a good one — that stays with a human. |
| ARC-008 | Every modelled element appears in at least one view. | warning | Elements defined and never shown are usually leftovers from a refactor. |

## Adding a standard

1. Write the row above first. If you cannot state why it matters in one sentence, it is not a standard.
2. Add the rule to `check()` in `validate_architecture.py`, citing the ID.
3. Add a negative test to `test_rules.py` that breaks the model and asserts the rule fires.
4. Ship it as a **warning** first. Promote it to `error` once the override rate on real submissions is near zero.

That last step is the whole adoption strategy. New rules arrive advisory,
earn their way to blocking, and nobody wakes up to a red build they did not
see coming.

## Deliberately not automated

Some things read like rules and are not. These stay with a reviewer:

- Whether a chosen pattern actually fits the problem.
- Whether a stated resiliency approach is coherent for the declared tier.
- Whether a boundary crossing should exist at all.
- Whether the classification assigned to a store is the *correct* one. The rule
  checks that a classification is present and from the approved set. It cannot
  check that `internal` was the right call, and pretending otherwise would put
  a regulatory judgement behind an automated pass.
