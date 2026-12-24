# SupportIQ — Human Annotation Guidelines

**Version:** 2.0.0  
**Effective date:** 2026-12-24  
**Status:** Authoritative annotation policy  
**Replaces:** Version 1.1 and the draft previously stored as `annotation_guidelines_v2_draft.md`

## 1. Purpose and annotation unit

Create reliable, traceable human labels for customer-support triage. Annotate one inbound customer message per row. Use the message text and only context explicitly made available by an approved annotation protocol. Do not infer labels from a source dataset category, a model prediction, a company reply that is not shown, author identity, timestamp, brand, or reviewer history.

Every record receives:
- Exactly one **primary intent** for the four-class multi-class task.
- Zero or more **secondary intents** for the separate multi-label experiment.
- One urgency level when the evidence supports a decision.
- A scope outcome: `in_scope`, `out_of_scope`, or `needs_context`.

The primary intent determines the ordinary department suggestion. Secondary intents do not change the primary route. Security/fraud escalation is a separate safety decision and must never be suppressed by the primary intent.

## 2. Primary intent — choose exactly one

| Label | Definition | Positive evidence | Do not use when |
|---|---|---|---|
| `billing` | Help with a payment, charge, invoice, refund, transfer, cash withdrawal, fee, balance or transaction amount. | The requested resolution is financial investigation, explanation, correction or reimbursement. | A technical malfunction is explicitly the cause and fixing the system is the main request; or the main request is an explicit service grievance. |
| `technical` | Fix a demonstrated software, device, application, login, access, connectivity or system malfunction. | Crash, error, failed sign-in, broken feature, unavailable system or an explicit technical cause. | A transaction merely failed and no technical cause is stated. |
| `complaint` | Address explicit dissatisfaction with service delivery, support handling, provider behaviour/policy, a repeated unresolved failure presented as a grievance, or a formal complaint/escalation request. | The customer asks to complain/escalate or makes dissatisfaction with the provider's handling a material part of the requested action. | The customer is merely upset about a first-time issue or uses angry language without a service grievance. |
| `general` | Routine information, how-to, account administration or product/process enquiry not covered by the other labels. | Asking how a process works, whether a feature is supported, or how to update account details. | A specific financial resolution, demonstrated malfunction or explicit grievance is present. |

### 2.1 Primary-intent precedence

Apply this order to overlapping messages:

1. **Complaint** only when the grievance, service-handling dissatisfaction or escalation request is explicit and material to the requested action.
2. Otherwise **Billing** when the requested resolution is financial.
3. Otherwise **Technical** when the requested resolution is to fix a demonstrated malfunction or access problem.
4. Otherwise **General**.

A transaction failure is not automatically Technical. A disputed or unrecognised transaction is Billing unless the text explicitly identifies a technical cause or makes a service grievance the primary request. Anger alone is not enough for Complaint.

### 2.2 Boundary examples

| Message | Primary intent | Reason |
|---|---|---|
| "I don't recognise this card charge." | Billing | Financial investigation is requested. |
| "My transfer failed, but I don't know why." | Billing | No technical cause is stated. |
| "The app shows a server error whenever I submit the transfer." | Technical | A system malfunction is explicit. |
| "Your support team ignored my refund request; I want to lodge a complaint." | Complaint | Service handling and formal grievance are explicit. |
| "How long do transfers normally take?" | General | Routine information request. |
| "Can I use my watch to make payments?" | General | Product capability question. |
| "My wallet will not connect because the app returns an error." | Technical | Explicit integration malfunction. |
| "My card top-up was unsuccessful." | Billing | Failed financial action without a stated technical cause. |

These are policy examples, not additional training records. Do not copy them into training or evaluation datasets as genuine customer examples.

## 3. Secondary intents — separate multi-label task

Record zero or more additional intent labels in `secondary_intents`, using the pipe delimiter, for example `billing|technical`.

Rules:
- The primary intent is always stored separately in `intent`.
- A secondary label must be one of the same four canonical labels.
- Do not repeat the primary label.
- Do not repeat a secondary label.
- Do not add empty elements (for example, `billing||technical`).
- Add a brief, text-grounded explanation in `secondary_intent_notes` whenever one or more secondary labels are present.
- Leave both secondary fields blank when the message contains only one support issue.
- A technical cause that explains one failed payment is not automatically a second independent intent. Use a secondary label only for a distinct additional support need.
- When multiple independent issues are present, choose the primary by the customer's explicit main request or dominant requested resolution. Record the other independently supported issue(s) as secondary.
- If the primary request cannot be determined reliably, use `needs_context`; do not use secondary labels to avoid the primary decision.

Secondary intents are a separate multi-label target. They must not overwrite or change the primary multi-class label or ordinary department mapping. AI suggestions and model predictions are never adjudicated secondary labels.

## 4. Urgency — annotate independently from intent

Urgency reflects impact and time sensitivity, not sentiment. Do not infer urgency from the primary or secondary intent.

| Level | Operational definition | Typical evidence |
|---|---|---|
| `low` | Routine request with no meaningful service impairment, immediate risk or deadline. | Information request, profile update, general how-to. |
| `medium` | Noticeable inconvenience, limited/partial impairment or a problem with a reasonable workaround and no immediate serious consequence. | One feature unavailable while an alternative route works; delayed but non-critical service. |
| `high` | Significant disruption, material deadline, suspected security/financial problem or serious consequence requiring prompt human attention, but no clear evidence of ongoing immediate harm. | Lost card with possible misuse, suspected fraud without confirmed ongoing transactions, essential service blocked, payment deadline today, repeated failure with no workaround. |
| `critical` | Explicit evidence of active/ongoing account compromise, ongoing unauthorised financial activity, money currently being stolen, or another immediate severe threat requiring urgent human triage. | Someone is actively accessing the account; unauthorised transactions are continuing; explicit ongoing financial harm. |

### 4.1 Urgency rules

- A polite message can be High or Critical when its impact evidence supports that level.
- "Urgent", "ASAP", "immediately", capitals, exclamation marks, profanity or anger do **not** independently justify High or Critical.
- A lost/stolen card by itself is a security escalation and normally High when possible misuse is a concern; it is not automatically Critical without evidence of active harm.
- Suspected fraud normally warrants High and human review. Use Critical only when the message supports active/ongoing compromise or financial harm.
- Do not infer Critical from an unrecognised transaction alone unless the message indicates active/ongoing harm under the definition above.
- If impact or time sensitivity is unclear, record uncertainty and use `needs_context` where the urgency decision cannot be made reliably. Do not invent consequences.
- A programmatic urgency score is a heuristic severity score, not a probability and not a human annotation. Annotators assign the categorical urgency from evidence.

## 5. Scope and safety escalation

Choose one adjudicated scope outcome:

- `in_scope`: a sufficiently clear customer-support request covered by the four-intent taxonomy. Current gold export requires an adjudicated primary intent and urgency.
- `out_of_scope`: content outside the supported customer-support taxonomy, including security/fraud scenarios explicitly excluded by the current taxonomy where a four-class label would be misleading.
- `needs_context`: text is incomplete, ambiguous or insufficient to decide scope, primary intent or urgency reliably.

Do not use `out_of_scope` merely because a label is difficult. Use `needs_context` when the message may be in scope but evidence is insufficient.

**Safety escalation is independent of scope and intent.** Potential account takeover, lost/stolen card/device, suspected fraud, phishing, identity theft or unauthorised financial activity must be sent to a human review path. Do not force these cases into Billing, Technical, Complaint or General solely to produce a model label. A safety signal must override an otherwise high-confidence automatic department route. This policy does not introduce a fifth intent class.

For such records, preserve the safety concern in annotation notes/review flags and follow the human escalation procedure. The serving safety layer also runs independently of model intent.

## 6. Annotation workflow and rationale

1. Each reviewer labels independently before seeing other reviewers' labels or AI suggestions.
2. Hide source labels and candidate mappings during initial annotation wherever practical.
3. Choose the primary intent and urgency independently.
4. Add zero or more secondary intents only when separate issues are explicit; explain them in `secondary_intent_notes`.
5. Record the evidence and boundary reasoning in `annotation_notes`. Avoid copying a previous rationale.
6. Use `pending`, `completed`, `needs_context` or `out_of_scope` status values only.
7. A completed record requires a valid primary intent and urgency. Secondary labels are optional; when present, their explanation is required.
8. A second reviewer must work blind. AI suggestions must stay in separate `ai_assist_*` fields and must never be counted as a human reviewer.
9. Adjudication records `adjudicated_scope`, `adjudicated_intent`, `adjudicated_urgency` and `adjudicated_secondary_intents` separately from first-pass labels.
10. Never overwrite first-pass decisions or disagreement history.

Do not put customer names, full account/card numbers, passwords, OTPs, addresses or other personal/confidential data in notes. Keep source text and annotation workbooks private and out of Git.

## 7. Gold-label eligibility and quality control

A record may be exported as `gold_human` only through the validated finalization workflow after in-scope status and adjudicated labels are complete. Provisional mappings, AI suggestions, model outputs, first-pass labels or a workbook approval flag are not gold.

- Retain reviewer and guideline-version provenance.
- Double-label at least 20% where a second human is available; use blind overlap records.
- Report intent Cohen's kappa and urgency quadratic-weighted kappa on valid independent pairs.
- The Stage 1 calibration exercise uses 50 blind double-labelled records. Report the actual sample size, class support and both agreement values; do not claim the target is met from an under-supported or mathematically undefined sample.
- Target agreement is at least 0.70 for both intent Cohen's kappa and urgency quadratic-weighted kappa before scaling annotation. A failed target requires guideline review and another independently sampled calibration exercise, not retrospective label changes.
- Pilot and agreement metrics are process diagnostics, not model performance.
- Preserve the immutable source and create versioned derived files for review/adjudication.

## 8. Final instruction

Prefer a documented unresolved record over an unsupported label. Do not guess, force a taxonomy label, fabricate Critical examples, or change an annotation to improve a model metric. Human safety review takes precedence over automated routing.
