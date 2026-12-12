# Human Annotation Guidelines — Version 1.1

## Purpose

Create a human-reviewed **gold** set for primary intent and ordinal urgency. The first modeling task is single-label intent classification. The `secondary_intents` and `secondary_intent_notes` fields are collected for a later, separately reported multi-label experiment; they do not change the primary label.

## Unit of annotation

Annotate one inbound customer message (one row). The annotation context is the message text only unless a separate, approved context-viewing procedure is adopted. Do not infer intent or urgency from the brand, author, timestamp, source ID, or a company reply that is not included in the annotation interface.

## Primary intent — choose exactly one

| Label | Use when | Do not use when |
|---|---|---|
| `billing` | The customer wants help with a payment, charge, invoice, refund, transfer, cash withdrawal, or transaction amount. | The word “payment” is only incidental and the requested action is fixing an app malfunction. |
| `technical` | The customer wants a malfunction, software/device problem, or login/access failure fixed. | The customer merely asks how a feature works or how to change a setting. |
| `complaint` | The customer explicitly expresses dissatisfaction with service delivery, describes repeated/unresolved failure as a grievance, or requests escalation/formal complaint handling. | The customer is frustrated, uses profanity, or reports a first-time issue without a service grievance. |
| `general` | Routine information, account administration, how-to questions, or requests outside the other categories. | A clear billing, technical, or complaint intent is present. |

### Precedence for overlap

1. `complaint` only when the grievance/escalation condition is explicit and material to the requested action.
2. Otherwise `billing` when the required resolution is transaction/payment-related.
3. Otherwise `technical` when the required resolution is fixing a malfunction/access problem.
4. Otherwise `general`.

If two distinct tasks remain necessary, record one primary intent and describe the second in `secondary_intents` / `secondary_intent_notes`. Do not use a secondary label to avoid making the primary decision.

For the separate multi-label study, enter zero or more additional taxonomy labels in `secondary_intents`, separated with `|` (for example, `billing|technical`). Do not repeat the primary intent, use empty entries, or infer a secondary issue that is not supported by the text. These fields are research metadata only: they do not alter the primary label, routing, or current model.

## Urgency — choose one ordered level

Urgency reflects the impact and time sensitivity of the problem, not emotional intensity.

| Label | Operational definition | Typical evidence |
|---|---|---|
| `low` | Routine request, no meaningful service impairment, no time pressure. | Information request, profile update. |
| `medium` | Limited inconvenience or partial functionality issue; a reasonable workaround exists. | One feature unavailable but an alternative path works. |
| `high` | Major disruption, material time pressure, or significant consequence if delayed. | Essential service unavailable, near-term payment deadline, repeated failed recovery. |
| `critical` | Active/ongoing security or safety threat, ongoing financial harm, or exceptionally severe service disruption requiring immediate triage. | Active account takeover, ongoing unauthorized transactions. |

### Urgency rules

- Polite language can still be `critical`.
- Anger, capitals, exclamation marks, “ASAP”, or “urgent” do not independently justify `high` or `critical`.
- Use evidence in the message. Do not invent consequences that are not stated or reasonably entailed.
- If the consequence is unclear, prefer the lower level and add an uncertainty note rather than guessing.
- This is a routing urgency label, not an SLA commitment or safety guarantee.

## Assisted annotation workflow

1. Annotator 1 labels intent and urgency independently before seeing any AI suggestion.
2. An optional AI assistant may suggest candidates and a rationale in the separate `ai_assist_*` columns. It is an aid, not ground truth.
3. Annotator 1 accepts, changes, or rejects the suggestion; the final human label remains in `intent_annotator_1` / `urgency_annotator_1`.
4. Where a second human is available, Annotator 2 labels independently without seeing Annotator 1 or AI fields.
5. Disagreements are adjudicated using the written rules. Store the final decision in `adjudicated_intent` / `adjudicated_urgency`; explain difficult cases in `secondary_intent_notes`.
6. Never count an AI suggestion as a second human annotator or include it in inter-annotator agreement.

If only one human annotator is available, keep Annotator 2 fields empty. Report the limitation; do not manufacture inter-annotator agreement.

## Special cases

- Empty, unintelligible, spam-like, or non-English content: mark in notes and exclude from the four-class gold set unless the taxonomy is explicitly extended.
- Out-of-scope content is a scope decision, not a fifth intent. The annotation workbook has an `out_of_scope` status, but the current adjudication validator/finalizer does not yet export a separate adjudicated scope field. Do not finalize out-of-scope records into gold until that schema and its tests are implemented.
- Security incidents such as active compromise or lost/stolen devices: do not force them into the four-class taxonomy. Flag for schema review; the current four departments do not include a dedicated security queue.
- Message contains multiple independent problems: choose the primary requested action and record additional intents separately for the later multi-label study.
- Insufficient information to assign urgency: choose `low` only when low impact is supported; otherwise record uncertainty and adjudicate. Do not fill urgency based solely on a keyword.

## Quality-control requirements

- Pilot: 200 messages. Review ambiguity and class balance before expanding.
- Gold target: 1,500–2,000 adjudicated messages, subject to class coverage and annotation capacity.
- Double-label at least 20% where a second human is available.
- Report intent Cohen's kappa and urgency quadratic-weighted kappa on independently double-labelled examples.
- Review disagreements and revise this guideline only with a dated entry in `experiments/CHANGELOG.md`.
- Do not change labels merely to improve model metrics.
