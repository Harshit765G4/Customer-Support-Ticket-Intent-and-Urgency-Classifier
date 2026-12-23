> **Superseded on 2026-12-24.** This historical reviewer-calibration draft is retained for provenance only. The authoritative policy is [Human Annotation Guidelines v2.0.0](annotation_guidelines.md). Do not use this draft to annotate or adjudicate records.

# SupportIQ — Human Annotation Guidelines
**Draft for reviewer calibration**

## 1. Purpose

Assign one primary customer-support intent and, when supported by the message, one independent urgency level.

Review the actual customer message. Do not blindly copy the Banking77 source label, mapping candidate, or previous reviewer decision.

Every label must be supported by the words in the message.

## 2. Intent categories

Use exactly one primary intent:

### Billing
Use when the main problem concerns money or a financial transaction.

Examples:
- Card payment declined.
- Unrecognised card charge or cash withdrawal.
- Missing money or incorrect transaction amount.
- Failed transfer or top-up.
- Refund, fee, payment or balance dispute.

A suspected unauthorised transaction is Billing when the customer is primarily seeking help with the financial transaction or missing money.

### Technical
Use when the main problem is a demonstrable technical or system issue.

Examples:
- Application crashes or displays an error.
- Login or connectivity malfunction.
- Wallet or card integration fails because of a technical error.
- A transfer or payment fails with an explicitly stated system malfunction.

Do not label every unsuccessful transaction Technical. When there is no evidence of a technical cause, use Billing for a financial transaction problem.

### Complaint
Use when the customer is explicitly complaining about the provider's service, behaviour, handling or policy.

Examples:
- Customer wants to lodge a formal complaint.
- Customer is dissatisfied with how support handled an earlier issue.
- Customer requests escalation because the provider has failed to resolve a complaint.

A customer having a problem does not automatically make the message a Complaint. A failed payment or disputed transaction is not automatically a Complaint.

### General
Use for informational questions, routine requests and product or process enquiries where there is no specific failed transaction, technical malfunction or explicit grievance.

Examples:
- Asking how long transfers normally take.
- Asking whether a feature or payment method is supported.
- Asking how a service works without reporting a failure.

## 3. Boundary rules

Apply these rules consistently:

| Customer message | Intent |
|---|---|
| "I don't recognise this card charge." | Billing |
| "My transfer failed, but I don't know why." | Billing |
| "My transfer failed with an application system error." | Technical |
| "Your support team ignored my refund request. I want to complain." | Complaint |
| "How long do transfers usually take?" | General |
| "Can I use my Apple Watch to pay?" | General |
| "My Apple Pay wallet will not connect because of an error." | Technical |
| "My card top-up was unsuccessful." | Billing |

When a message has more than one issue, choose the primary actionable request. When the primary intent cannot be established, do not guess: mark it for context review.

## 4. Urgency categories

Urgency must be annotated independently from intent.

**Low**
- Routine information request.
- No immediate financial, account-security or service risk.

**Medium**
- An unresolved issue or inconvenience.
- The customer needs assistance, but no immediate threat or deadline is evident.

**High**
- A potentially serious financial or account-security problem requiring prompt attention.
- Examples include a lost card with possible unauthorised use, a suspected fraudulent transaction, or significant funds being inaccessible.

**Critical**
- Clear evidence of ongoing account takeover, active unauthorised transactions, imminent irreversible financial harm, or another immediate emergency.
- There must be explicit evidence in the text.

The words "urgent", "ASAP", capital letters or an angry tone do not automatically make a case Critical.

Never infer urgency from the intent category. Do not invent Critical examples to balance the dataset.

If urgency cannot be reliably established, leave it unlabelled or masked according to the project schema and record why.

## 5. Scope decisions

Every record must also receive a scope decision:

- `in_scope`: A sufficiently clear customer-support message covered by the project.
- `out_of_scope`: The message is not a relevant customer-support request.
- `needs_context`: The message is too ambiguous or incomplete to classify reliably.

Do not use `out_of_scope` simply because the intent is difficult. Use `needs_context` when more information is needed.

## 6. Rationale requirements

Every annotation must have a short explanation supported by the message.

A good rationale:
- Identifies the actual customer problem.
- Refers only to evidence present in the text.
- Explains why the selected intent is the best fit.
- Does not assume facts that the customer did not provide.

Do not:
- Invent a failed transaction, fraud, error or customer emotion.
- Claim that an ATM withdrawal occurred when the text does not say so.
- Treat Apple Watch as proof of Apple Pay usage.
- Copy a previous rationale without checking the text.

## 7. Independent review and adjudication

1. Reviewers must annotate independently before seeing another reviewer's decision.
2. The original source label and candidate mapping should be hidden during the initial annotation wherever possible.
3. All disagreements and doubtful records must go to a second reviewer.
4. An adjudicator must resolve disagreements and document the reason.
5. Preserve the original reviewer label, second-review label and final adjudicated label.
6. A single review marked approved is not sufficient evidence of an adjudicated gold label.

Use the current annotation schema's permitted status values. Do not introduce new status values without updating and testing the schema.

## 8. Gold-label eligibility

A record can be promoted to `gold_human` only when:

- It is `in_scope`.
- Its intent label is supported by the message.
- Any urgency label is independently supported, or is correctly left masked.
- Reviewer disagreement has been resolved.
- The final decision and rationale are recorded.
- The annotation guideline version and reviewer provenance are retained.

Records with unresolved disagreements, `needs_context`, unsupported labels or missing provenance must not be promoted to gold.

## 9. Final instruction

Accuracy is more important than completing every row.

Do not guess, do not force a label, and do not change a label just to balance category counts.

When uncertain, document the uncertainty and request adjudication.