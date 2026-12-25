# SupportIQ — Canonical Taxonomy Catalogue Proposal

**Document ID:** SIQ-TAX-001  
**Version:** 0.1.1  
**Status:** Owner-approved canonical taxonomy baseline — OD-009 resolved; implementation remains gated  
**Stage:** 1.3.8 — Canonical taxonomy and routing catalogue  
**Related documents:** SIQ-PRD-001 v0.3.0, SIQ-DEC-001 v0.4.0, SIQ-DP-001 v0.1.0, SIQ-DOM-001 v0.2.0, SIQ-DB-001 v0.2.0, SIQ-PHYS-001 v0.1.3, SIQ-API-001 v0.3.0  
**Prepared:** 2026-12-26

> The owner approved all nine recommendations in SIQ-TAX-001 v0.1.0 on 2026-12-26. Version 0.1.1 records that decision. The approved initial product catalogue is `supportiq-core-1.0.0`. This is a product/design approval: source-dataset mappings, training-data labels, model readiness, final OpenAPI schemas and executable implementation remain separate gates.

## 1. Executive recommendation

Approve a compact, platform-managed, versioned MVP taxonomy with:

- Four primary intent labels: `billing`, `technical`, `complaint`, `general`.
- Four urgency labels: `low`, `medium`, `high`, `critical`.
- Four department labels used as routing recommendations: `billing_finance`, `technical_support`, `customer_relations_escalations`, `general_support`.
- Exactly one intent and one urgency label for a successful classification.
- Zero or one department recommendation. Department is derived deterministically from the approved intent-to-department mapping; it is not an independent model prediction in this MVP.
- No tenant-defined labels or department overrides.
- No fallback of unknown or ambiguous cases to `general`. Such cases remain unmapped/needs-review; the department may be absent.

**Proposed catalogue version identifier:** `supportiq-core-1.0.0` (candidate only; not effective until approved).

This recommendation keeps the existing four-class PRD scope while resolving the conflicting definitions and department semantics in the repository configuration.

## 2. Existing repository baseline and inconsistencies

The proposal is grounded in the following checked-in files on the Stage 1 branch:

| Source | Current content | Design implication |
|---|---|---|
| `docs/product/PRD.md` §8.1 | Four intents (Billing, Technical, Complaint, General) and four urgency levels (Low, Medium, High, Critical). Department list/mapping still needs approval. | This is the product baseline to preserve unless the owner expands scope. |
| `configs/labels.yaml` v1.2.0 | Definitions and priority guidance for four intents; urgency definitions with ordinals 1–4; annotation metadata allows secondary intents. | Best existing source for operational definitions, but secondary-intent annotation metadata must not create multi-intent production predictions. |
| `configs/labels.json` schema v1.0.0 | Same four intent and urgency names; urgency order is 0–3; proposes four departments mapped one-to-one from intent. | Useful candidate department list, but the ordinal convention conflicts with `labels.yaml` and needs normalization. |
| `configs/source_label_mapping.yaml` | Candidate mappings only; activation is not approved for training; unknown fallback is null/unmapped; Banking77 ambiguous classes remain needs-review or excluded. | Source mappings are not gold labels and must not be treated as taxonomy authority. |
| `configs/banking77_mapping.json` v1.0.1 | Explicitly provisional silver-training mapping; 73 source intents mapped coarsely and four security-sensitive labels excluded. | Its mapping policy and coverage differ from the newer source-mapping candidate; do not merge or activate without reconciliation and sample review. |
| `configs/data_sources.yaml` | Bitext and Banking77 are supplemental intent sources without native urgency labels; TWCS has no native intent/urgency labels and requires human annotation; CFPB is marked metadata-only/excluded from current text training. | None of these sources supplies a complete, independently validated intent-plus-urgency gold set. Dataset licence and use restrictions remain in force. |

### 2.1 Conflicts to resolve

1. Intent definitions differ slightly between `labels.json` and `labels.yaml`, especially for complaint and the distinction between routine account guidance and a malfunction.
2. `labels.yaml` uses urgency ordinals 1–4, while `labels.json` uses 0–3. Business severity order and model class-index encoding must be separate concepts.
3. `labels.json` contains a one-to-one intent-to-department mapping, while the PRD leaves departments and mappings pending.
4. Annotation configuration allows secondary intents, while OD-009 requires one intent on a successful product classification.
5. Existing Banking77 mapping artifacts disagree on some labels and explicitly leave security-sensitive or ambiguous examples unmapped/excluded.
6. No source in the checked-in registry supplies native urgency labels; urgency requires a separate human-labelled and adjudicated dataset.

## 3. Proposed intent catalogue

The intent family is a single-label classification of the primary support action the customer expects. Stable codes are lowercase snake_case.

| Stable code | Display name | Definition | Positive inclusion | Exclusion / boundary |
|---|---|---|---|---|
| `billing` | Billing | A request whose primary resolution concerns a payment, charge, invoice, refund, transfer, balance, fee or transaction amount. | Duplicate charge, missing refund, disputed amount, failed or pending payment/transfer where financial resolution is requested. | Routine account guidance or payment-method information without a financial issue is `general`. |
| `technical` | Technical Support | A request whose primary resolution is diagnosing or fixing a software, hardware, application, device, access, connectivity or service malfunction. | App crash, broken feature, failed login caused by a technical problem, device/service not functioning. | Routine how-to or account administration without malfunction is `general`; transaction resolution remains `billing`. |
| `complaint` | Complaint | A request whose primary support action is to address explicit dissatisfaction with prior service, an unresolved service failure, a formal grievance or an escalation request. | Explicit request to escalate or make a formal complaint; repeated unresolved service failure where grievance handling is the main requested action. | Negative sentiment, frustration or strong language alone is not enough. A customer seeking a refund or technical fix remains `billing` or `technical` unless grievance/escalation handling is the primary action. |
| `general` | General Support | A routine information, how-to, policy, account-administration or other support request not covered by Billing, Technical Support or Complaint. | Profile/account updates, routine product guidance, eligibility or feature information, non-transactional support questions. | Never use as a fallback for unknown, ambiguous, security-sensitive or out-of-scope content. |

### 3.1 Primary-intent decision rule

Choose the one primary action that would resolve the customer's request. Apply the following decision sequence:

1. If the main requested action is formal grievance handling or escalation over prior service, choose `complaint`.
2. Otherwise, if the requested resolution concerns money, payment, charge, refund, invoice, transfer or transaction amount, choose `billing`.
3. Otherwise, if the requested resolution requires fixing a malfunction or access/service failure, choose `technical`.
4. Otherwise, if the request is routine information or account administration, choose `general`.
5. If the text does not support a reliable choice, do not guess. Mark the attempt needs-review/unable-to-classify rather than assigning `general`.

This is a primary-action rule, not a sentiment classifier. The model and annotation guidance must not infer `complaint` from anger alone.

### 3.2 Multi-intent messages

The production MVP prediction contains exactly one primary intent. The current annotation configuration's secondary-intent capability may remain an internal research/adjudication note if useful, but secondary intents are not part of the successful product prediction or the initial output-label contract. A future multi-label product behavior requires a separate decision and schema review.

## 4. Proposed urgency catalogue

Urgency represents operational impact and time sensitivity, not customer sentiment, politeness or the business importance of a particular department.

| Stable code | Display name | Business ordinal | Definition |
|---|---|---:|---|
| `low` | Low | 1 | Routine request or minor inconvenience without significant immediate impact. |
| `medium` | Medium | 2 | Noticeable inconvenience or partial functionality loss where a reasonable workaround exists. |
| `high` | High | 3 | Significant disruption, broad loss of an important function, or a time-sensitive issue requiring prompt support. |
| `critical` | Critical | 4 | Active financial harm, account compromise, serious security threat, or exceptionally severe ongoing service impact requiring immediate human attention. |

### 4.1 Urgency rules

- Evaluate actual impact, scope, time sensitivity and availability of a workaround.
- Urgency is independent of intent. Any intent may carry any urgency level.
- Anger, profanity, repeated punctuation, threats to churn or use of words such as “urgent” do not by themselves establish High or Critical.
- Critical is reserved for evidence of active or imminent serious harm/security impact or exceptionally severe ongoing service impact. It is not a general “VIP” or “very unhappy” label.
- No numeric response-time SLA is implied by these ordinal levels. Operational SLAs require a separate product/operations decision.
- If evidence is insufficient, do not fabricate an urgency label. The classification is not successful and must remain needs-review/unable-to-classify until resolved.

### 4.2 Ordinal versus model encoding

Use the business ordinal 1–4 in the canonical catalogue, aligning with `configs/labels.yaml`. A model's internal class indices may be 0–3, but those indices are implementation details and must never be stored or displayed as the business ordinal. API and database fields should use the stable string code and taxonomy version.

## 5. Proposed department catalogue

Departments are platform-managed routing destinations, not new intent labels and not tenant-customizable labels in the MVP.

| Stable code | Display name | Ownership / purpose |
|---|---|---|
| `billing_finance` | Billing & Finance | Financial transactions, charges, invoices, balances, refunds and payment resolution. |
| `technical_support` | Technical Support | Application, device, access, connectivity and service malfunction resolution. |
| `customer_relations_escalations` | Customer Relations & Escalations | Formal complaints, unresolved service grievances and escalation handling. |
| `general_support` | General Support | Routine information, product guidance and account-administration requests. |

### 5.1 Recommended intent-to-department mapping

| Primary intent | Department recommendation | Mapping rule |
|---|---|---|
| `billing` | `billing_finance` | Deterministic mapping from the approved intent code. |
| `technical` | `technical_support` | Deterministic mapping from the approved intent code. |
| `complaint` | `customer_relations_escalations` | Deterministic mapping from the approved intent code. |
| `general` | `general_support` | Deterministic mapping from the approved intent code. |

The department recommendation is derived from the accepted primary intent and the active taxonomy mapping. It is not independently predicted in the initial MVP and does not create an Assignment. Assignment remains a separate explicit human action under SIQ-TICKET-001 and SIQ-RBAC-001.

### 5.2 Unmapped and security-sensitive cases

The existing source-mapping artifacts identify lost/stolen card, compromised card, lost/stolen phone, retained-card/ATM and potentially unauthorized transactions as categories that cannot safely be mapped to the current four-department catalogue. The proposal is:

- Do not map these automatically to General Support, Technical Support or Complaint solely to avoid a null department.
- Do not fabricate a department recommendation. Return no department mapping and require human triage.
- Where there is evidence of active compromise, unauthorized financial activity or a serious security threat, the case may warrant Critical urgency; the evidence and urgency still require validated annotation policy and model readiness.
- If the message cannot be assigned one supported intent reliably, do not claim successful classification. Preserve the ticket and use the approved needs-review/unable-to-classify fallback.
- Do not add an Account Security/Fraud department to v1.0.0 without a separate owner decision on scope, operational ownership and handling responsibility. It is a plausible future taxonomy extension, not an approved current label.

This preserves the approved rule that department may be absent when no approved mapping exists and prevents a false route from being created to satisfy a non-null field.

## 6. Output contract semantics (logical only)

A successful classification result contains:

- Exactly one `intent` stable code from the active taxonomy version.
- Exactly one `urgency` stable code from the active taxonomy version.
- Zero or one `department` stable code derived from the approved mapping.
- The immutable taxonomy version identifier.
- Model/version and review-state metadata as defined by the final API design.

The following are not taxonomy labels and must remain separate workflow/quality states:

- `needs_review`
- `unable_to_classify`
- `out_of_scope`
- `pending`, `completed`, `needs_context`
- model confidence/calibration status
- Assignment state or assigned Membership

These values may appear in annotation or operational workflows, but they must not be inserted into the intent, urgency or department label families.

## 7. Source-data and model-readiness constraints

The catalogue is a product vocabulary; source mappings are separate, versioned transformations that require review.

| Source | Registry status and limitation | Allowed treatment under this proposal |
|---|---|---|
| Bitext | Supplemental intent source; source registry marks it planned/not yet downloaded or validated; no native urgency. Candidate mappings in `source_label_mapping.yaml` remain candidates. | Do not treat source intent names as gold labels until dataset revision, license terms, examples and mapped-label quality are reviewed. Human-label urgency separately. |
| Banking77 | Supplemental banking-domain intent source with 77 source classes and no native urgency. Existing mappings are explicitly provisional; several classes are ambiguous or security-sensitive. | Use only reviewed mappings for silver training or external evaluation, preserve the source split, keep ambiguous/security examples unresolved or excluded, and prevent this single-domain dataset from dominating the product distribution. |
| TWCS | Primary target-domain source in the registry, without native intent/urgency labels; project annotation/adjudication is required. Registry records CC BY-NC-SA 4.0. | Use only under the project's non-commercial licence constraints and data-governance controls; freeze an independently adjudicated gold set before using results as release evidence. |
| CFPB | Registry marks current text training excluded and metadata-only; it records that complaint narratives were removed from the current database release in September 2026. | Do not treat source metadata as customer-message text or infer Complaint from the dataset source alone. |

Required before model release:

- Freeze the exact source revisions, provenance, licence/terms and source-to-canonical mapping versions.
- Audit representative samples for every mapped source class, especially complaint, payment/funds-transfer ambiguity and security-sensitive classes.
- Keep unknown, mixed and out-of-scope examples unmapped; never default them to General.
- Build human-labelled urgency data; none of the listed sources provides native urgency labels.
- Produce independently adjudicated gold data and per-class evaluation for all four intents and four urgency levels.
- Report source-specific and class-specific metrics; avoid allowing Banking77's banking-domain distribution to define the general support distribution.
- Revisit critical-urgency readiness explicitly; the existing project documentation records no critical-urgency training/validation examples in the referenced V3 experiment.
- Do not label raw model scores as calibrated probabilities.

## 8. Taxonomy versioning and governance proposal

- Taxonomy versions are platform-managed and immutable after publication.
- Use a semantic version string such as `1.0.0`; a breaking definition/code/family change requires a major version, a compatible additive label/mapping change requires a minor version, and editorial-only metadata corrections may use a patch version. The final versioning policy must be reconciled with the release process.
- Every PredictionSnapshot and HumanReview retains the exact taxonomy version used at decision time.
- Stable codes are never silently repurposed or reused.
- Display names may be localized in future without changing stable codes, but localization is outside this approval request.
- Tenants cannot create, rename, disable or override canonical labels or department mappings in MVP.
- A taxonomy change requires owner review, an impact assessment for existing predictions/reviews, dataset mapping review, model compatibility review and an effective date.
- A taxonomy version does not itself approve a model release.

## 9. Owner-approved decision outcomes

The owner approved all nine recommendations on 2026-12-26:

1. **Intent set:** Keep exactly `billing`, `technical`, `complaint`, `general` as the MVP primary intent labels.
2. **Intent definitions:** Adopt the definitions and primary-action precedence in Section 3, especially that anger alone is not Complaint.
3. **Urgency set:** Keep `low`, `medium`, `high`, `critical` with business ordinals 1–4 and definitions in Section 4; do not define SLAs here.
4. **Department set:** Adopt the four department codes/names in Section 5.
5. **Routing:** Approve deterministic one-to-one intent-to-department recommendations, with department nullable when no approved mapping exists; this is not automatic assignment.
6. **Security-sensitive exclusions:** Keep cases without a safe supported route unmapped/needs-review; do not add Account Security/Fraud in v1.0.0 unless separately decided.
7. **Single-intent output:** Keep exactly one primary intent in a successful product prediction; secondary-intent research annotations are not product output.
8. **Unknown policy:** Never default unknown, ambiguous or out-of-scope content to `general`.
9. **Versioning:** Use `supportiq-core-1.0.0` as the proposed initial effective catalogue identifier after approval.

## 10. Approval record and implementation boundary

- **Owner response:** “approved” (explicit approval in chat, 2026-12-26).
- **Approved document:** SIQ-TAX-001 v0.1.0; approval is recorded in this v0.1.1 revision.
- **Approved scope:** All nine recommendations in Section 9, including intent/urgency definitions, four department codes and display names, deterministic intent-to-department recommendations, null/unmapped/needs-review behavior, single-primary-intent output, no unknown-to-General fallback, security-sensitive exclusions, and initial effective catalogue identifier `supportiq-core-1.0.0`.
- **OD-009 status:** Resolved at product-policy/catalogue level.
- **Separate ML/data gates:** Source-to-canonical mappings, annotation quality, dataset provenance/licensing, gold evaluation, model calibration and release readiness remain separate and are not approved by this taxonomy decision.
- **Not authorized:** Updating training artifacts, source-label mappings, executable taxonomy seed code, API implementation, DDL, Alembic migrations, runtime model behavior or production deployment.

This approval does not freeze final Pydantic/OpenAPI schemas or settle how the versioned intent-to-department mapping is physically persisted. Those are remaining design-detail tasks before implementation.


## Approval changelog — 2026-12-26

- v0.1.0 submitted the nine catalogue recommendations for owner review.
- v0.1.1 records explicit owner approval of all nine recommendations and resolves OD-009 at product-policy/catalogue level.
