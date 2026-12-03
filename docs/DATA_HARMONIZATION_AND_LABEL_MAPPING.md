# Data Harmonization and Label-Mapping Plan

**Project:** Customer Support Ticket Intent Classifier  
**Status:** Next implementation workstream  
**Date:** 3 December 2026

---

## 1. Why this phase comes next

The classifier requires one consistent schema, but the candidate datasets use different label systems, languages, domains and text fields. They also do not all provide urgency labels.

The existing TWCS annotation pipeline has established the target taxonomy:

- Intent: `billing`, `technical`, `complaint`, `general`.
- Urgency: `low`, `medium`, `high`, `critical`.

The next phase is to create a **source registry**, **dataset adapters**, and a **conservative label-mapping layer**. Mapping must never silently force an uncertain source label into `general` or another class.

## 2. Source registry — current decision

| Source | What it contributes | Label/text coverage | Decision |
|---|---|---|---|
| Customer Support on Twitter (TWCS) | Realistic, short customer messages and thread relationships | `text`, `inbound`, `tweet_id`, `author_id`, `created_at`, reply/thread links; current project's human annotations are on a 200-row sample | **Primary target-domain source.** Continue human annotation and adjudication. Keep threads available for review; model input may be the selected message only if that is the defined task. |
| Bitext Customer Support dataset | Additional customer-service wording and fine-grained intent examples | 26,872 English rows; `instruction`, `category`, `intent`, `response`, `flags`; 27 intents and 10 categories | **Supplemental intent data.** Use `instruction` as input, never `response` as the classifier input. Treat it as hybrid/synthetic-style data and retain source identity. License is `cdla-sharing-1.0`; review the full terms before redistribution or derivative sharing. |
| BANKING77 | Fine-grained banking-service intent examples | 13,083 English examples; `text` and one of 77 banking intents; CC BY 4.0 | **Supplemental domain-specific intent data.** Map only clear labels. It does not supply urgency labels and is banking-heavy. Preserve the official test split for an external benchmark; do not merge it into the project's own test set without a documented evaluation design. |
| CFPB Consumer Complaint Database | Financial-product complaint metadata | Current database exposes product/issue/company metadata, but the CFPB release notes say complaint narratives were removed in September 2026 | **Do not use the current feed as a text-classification corpus.** Metadata alone is not customer-message text. A lawful archived narrative snapshot would require separate provenance, license/terms and privacy review. |
| Additional Kaggle customer-support datasets | Potential extra domains | Dataset not yet specified; fields, labels, license and language are unknown | **Do not ingest yet.** Select one exact dataset, inspect its card/license/schema and sample records first. |

### Source-specific cautions

#### TWCS

- The Kaggle page describes over 3 million tweets/replies and documents `tweet_id`, `author_id`, `inbound`, `created_at`, `text`, `response_tweet_id` and `in_response_to_tweet_id`.
- The Kaggle listing states CC BY-NC-SA 4.0 and says commercial use of the full dataset requires contacting the rights holder. Check the current source terms before any reuse; do not commit the raw dataset or customer text to a public repository.
- The project's own audit found 2,811,774 raw rows, 1,537,843 inbound rows and 1,511,776 unique inbound rows after deduplication. The 200-row annotation file is a curated working sample, not the whole raw corpus.

#### Bitext

- The Hugging Face dataset card lists 26,872 rows, English language, columns including `instruction`, `category`, `intent`, `response` and `flags`, and license `cdla-sharing-1.0`.
- The dataset documentation says the questions/answers were produced using a hybrid generation methodology. Treat it as auxiliary data; report results with and without it so the model's dependence on this source is visible.
- Do not train on `response` when the production input is a customer message. That would be target leakage / task mismatch.

#### BANKING77

- The Hugging Face card lists 13,083 English banking queries with 77 fine-grained intents and CC BY 4.0.
- Its labels are banking-domain intents; they are not the same as the four project labels and include no urgency field.
- Preserve the source's canonical train/test split for an external-domain benchmark. Any cross-source experiment must document whether records overlap or were used in training.

#### CFPB

- CFPB's September 2026 release notes state that complaint narratives were removed from the database. The current metadata feed therefore cannot provide the free-text customer narratives required by this text classifier.
- The CFPB also explains that its published complaints are not a statistical sample representative of all consumers' marketplace experiences. Do not treat it as a balanced general customer-support corpus.

## 3. Canonical normalized record

Every adapter should output the same fields. Keep source-specific raw columns in a separate raw snapshot or an `extras` field, not mixed into the model's feature set.

| Field | Type | Required? | Meaning |
|---|---|---:|---|
| `record_id` | string | Yes | Stable internal unique ID. Do not use row number as identity. |
| `source_dataset` | string | Yes | `twcs`, `bitext`, `banking77`, etc. |
| `source_record_id` | string | Yes | Original tweet/complaint/example ID where available. |
| `conversation_id` | string or null | No | Thread/group ID; required when the source has conversation relationships. |
| `text` | string | Yes | Text shown to the classifier. |
| `language` | string | Yes | Detected/verified language or `unknown`. |
| `intent` | string or null | No | One of the four canonical primary intents only after a reviewed mapping. |
| `urgency` | string or null | No | One of the four canonical urgency values only when a trusted label exists. |
| `intent_source_label` | string or null | No | Original source label. |
| `urgency_source_label` | string or null | No | Original source urgency label, if any. |
| `intent_mapping_status` | enum | Yes | `direct`, `mapped_high_confidence`, `needs_review`, `unmapped`, `human_adjudicated`. |
| `urgency_mapping_status` | enum | Yes | Same status vocabulary; `not_provided` where source has no urgency label. |
| `mapping_rule_id` | string or null | No | Versioned mapping rule used. |
| `label_provenance` | string | Yes | `source_label`, `human_annotator`, `human_adjudication`, etc. |
| `license_id` | string | Yes | License/terms identifier recorded at ingestion. |
| `source_version` | string | Yes | Dataset revision, release date, Kaggle version or downloaded-file hash. |
| `split_group_id` | string | Yes | Group key used to keep related examples in one split. Usually conversation/thread ID for TWCS. |
| `raw_text_sha256` | string | Yes | Hash for provenance and duplicate checks; do not log raw text publicly. |

**Null is meaningful.** If a source does not contain urgency labels, set `urgency = null` and `urgency_mapping_status = "not_provided"`. Never invent urgency to make a complete row.

## 4. Mapping policy

### 4.1 Mapping status

| Status | Meaning | Training eligibility |
|---|---|---|
| `direct` | Source label already has the exact same semantics as a canonical label | Eligible after schema validation and source/license checks |
| `mapped_high_confidence` | A documented rule maps a source label unambiguously to a canonical label | Eligible, but retain rule ID and source identity |
| `needs_review` | Label/text could fit more than one canonical class | Not eligible until human review |
| `unmapped` | No reliable mapping exists | Not eligible for that target |
| `human_adjudicated` | Human reviewer resolved the label under the annotation guide | Eligible as gold if the adjudication audit is complete |
| `not_provided` | Source does not contain this target | Mask this target's loss; do not treat as a fifth class |

### 4.2 General rules

1. Map the **semantic support need**, not sentiment or keywords alone.
2. Do not map every record from a complaint dataset to `complaint` solely because of its source.
3. A payment/refund problem can be `billing` even when the customer is angry. Use `complaint` when the primary intent is an explicit service grievance/escalation without a more specific service need taking precedence, as defined by the annotation guide.
4. A product malfunction can be `technical`; routine questions about product capabilities or account processes are more likely `general`.
5. If a rule cannot distinguish billing from technical, or a request from a grievance, set `needs_review`.
6. Never default an unknown source label to `general`.
7. Keep the original source label, mapped label, mapping rule ID and mapping status together.
8. Keep source and annotator labels separate. AI predictions are never gold labels.

## 5. Candidate mapping rules — version 0 (review required before activation)

These are **initial mapping candidates**, not approved labels. Confirm each rule against the actual source samples and the final annotation guide before enabling it in code.

### 5.1 Bitext candidate map

Input text column: `instruction`. Never use `response` as model input.

| Bitext intent | Candidate canonical intent | Status / caution |
|---|---|---|
| `complaint` | `complaint` | Candidate direct semantic match; verify instruction text and definition. |
| `check_invoice`, `get_invoice`, `payment_issue`, `check_refund_policy`, `track_refund`, `get_refund`, `check_cancellation_fee` | `billing` | Candidate high-confidence group; verify each intent's actual examples. |
| `registration_problems` | `technical` | Candidate only; confirm the text describes a functional/access failure rather than a routine registration question. |
| `recover_password` | `technical` or `general` | `needs_review` until the annotation guide resolves account-access versus information requests. |
| `create_account`, `delete_account`, `edit_account`, `switch_account`, `newsletter_subscription`, `delivery_options`, `place_order`, `change_order`, `change_shipping_address`, `set_up_shipping_address` | `general` | Candidate mapping for routine requests; inspect examples for explicit billing or grievance context. |
| `review` | `general` or `complaint` | `needs_review`; a review can be positive, neutral or negative. Do not map based on the intent name alone. |
| All other intents | — | `needs_review` / `unmapped` until examples are checked. |

### 5.2 BANKING77 candidate map

Input text column: `text`. Source target is a fine-grained intent label (77 classes), not urgency.

| BANKING77 labels / examples | Candidate canonical intent | Status / caution |
|---|---|---|
| `card_payment_fee_charged`, `cash_withdrawal_charge`, `extra_charge_on_statement`, `transaction_charged_twice`, `transfer_fee_charged`, `top_up_by_bank_transfer_charge`, `top_up_by_card_charge`, `wrong_amount_of_cash_received`, `wrong_exchange_rate_for_cash_withdrawal` | `billing` | Strong billing candidates; sample-check before activation. |
| `request_refund`, `Refund_not_showing_up` | `billing` | Candidate billing mapping; preserve the exact source label spelling. Human-review if text is actually an escalation/complaint. |
| `card_not_working`, `contactless_not_working`, `virtual_card_not_working` | `technical` | Strong functionality-failure candidates. |
| `top_up_failed`, `failed_transfer`, `declined_card_payment`, `card_payment_not_recognised`, `cash_withdrawal_not_recognised` | — | `needs_review`; could be transaction/billing, security, or technical depending on the message. |
| `age_limit`, `supported_cards_and_currencies`, `country_support`, `visa_or_mastercard`, `card_arrival`, `card_delivery_estimate`, `get_physical_card`, `order_physical_card`, `change_pin`, `edit_personal_details`, `transfer_timing` | `general` | Candidate routine information/process requests; inspect text for actual failure or grievance. |
| Any label | `complaint` | Do not infer from label family or negative wording alone. Requires explicit complaint/escalation semantics in the text or human annotation. |
| Remaining labels | — | `needs_review` / `unmapped` until reviewed. |

### 5.3 TWCS labels

TWCS has no native `billing` / `technical` / `complaint` / `general` intent label and no native urgency label. The current 200-row sample has human annotation fields, so use the project's human annotation/adjudication process rather than a source-label lookup.

- Preserve inbound/outbound direction; classifier examples should be customer messages, not company replies, unless the task is explicitly redesigned.
- Keep `tweet_id`, `author_id`, `in_response_to_tweet_id`, `response_tweet_id` and reconstructed conversation/thread identity for grouping and review.
- The current sample's `review_required` cases must not be automatically turned into gold labels merely because the model returned a prediction.

### 5.4 CFPB

Do not create a text mapping adapter for the current feed while public complaint narratives are unavailable. Product/issue metadata may be useful for separate aggregate analysis, but it is not a substitute for customer text. If an authorized historical narrative archive is proposed, create a separate source entry and re-review its availability, privacy and terms.

## 6. Urgency mapping policy

Only map urgency when the source contains a trusted urgency label or a human annotator has assigned one under the project's guide.

| Source | Urgency availability | Rule |
|---|---|---|
| TWCS working annotations | Present on annotated rows; not complete for all 200 | Use only validated human labels; adjudicate disagreements. |
| Bitext | Not provided | `urgency = null`; mask urgency loss. |
| BANKING77 | Not provided | `urgency = null`; mask urgency loss. |
| CFPB current feed | No customer narrative / project urgency target | Do not derive urgency from metadata. |

Do not infer `high` or `critical` from anger, profanity, exclamation marks, sentiment polarity or source dataset. Urgency must reflect defined impact and time sensitivity. A rule/lexicon score can be evaluated as a baseline but is not a label source.

## 7. Model target contract

For the current release:

```text
shared text encoder
    ├── intent head: 4 logits -> softmax -> billing / technical / complaint / general
    └── urgency head: 4 logits -> softmax -> low / medium / high / critical
```

- Use cross-entropy for each head.
- Apply a loss mask when the corresponding target is null or not gold-approved.
- Compute class weights from the training split only.
- Log each head's sample count and loss separately.
- Do not switch to a multi-label sigmoid head unless the annotation policy and gold data support multiple intents per ticket.

## 8. Split and leakage policy

1. Deduplicate exact and near-duplicate text before splitting; preserve the duplicate group ID.
2. For TWCS, split by conversation/thread group, not by individual tweet. Related tweets and replies must not cross train/validation/test.
3. Consider an author/customer group check to reduce repeated-user leakage where feasible.
4. Stratify using available human-approved intent and urgency labels, while respecting group constraints.
5. Keep a source-aware evaluation report. A model trained with Bitext/Banking77 should still be evaluated on a held-out TWCS test set to measure target-domain behavior.
6. Do not use test data for mapping-rule design, threshold tuning, calibration or prompt iteration.
7. If the approved gold set remains small, use group-aware cross-validation for development and reserve a final untouched test set when sample size permits.

## 9. Data quality gates before a row enters training

A record is training-eligible for a target only when:

- Source/license/provenance is recorded.
- Text is present and passes the PII/cleaning checks.
- Duplicate and split-group checks pass.
- Language is within the declared model scope.
- Target label is `direct`, `mapped_high_confidence` after validation, or `human_adjudicated`.
- The label has no unresolved hold/adjudication status.
- For urgency, a trusted urgency label exists; otherwise that target is masked.

Maintain separate counts for `eligible_intent`, `eligible_urgency`, `needs_review`, `unmapped`, `held`, and `duplicate`. Do not collapse them into a single row count.

## 10. Implementation plan — the next workstream

### Work item A — freeze the taxonomy guide

- Review the exact definitions/examples in `configs/labels.yaml`.
- Decide priority rules for overlaps such as billing + complaint.
- Define urgency anchors with observable customer impact and time sensitivity.
- Define unsupported-language and out-of-scope handling.

### Work item B — create source registry and mapping config

Create:

- `configs/data_sources.yaml`: dataset IDs/URLs, revision, license, fields, language, download date/hash, allowed use and inclusion decision.
- `configs/source_label_mapping.yaml`: source label -> canonical intent, mapping status, rationale, rule ID and version.

Do not embed undocumented mappings as `if` statements scattered through adapters.

### Work item C — implement adapters and canonicalization

Create:

- `src/data/adapters/twcs.py`
- `src/data/adapters/bitext.py`
- `src/data/adapters/banking77.py`
- `src/data/label_mapping.py`
- `src/data/validate_canonical.py`

Each adapter should output the canonical record schema and preserve provenance. CFPB is excluded from text ingestion unless an authorized narrative source becomes available.

### Work item D — tests

Add tests for:

- Every explicit mapping rule.
- Unknown labels returning `unmapped` / `needs_review`, never defaulting to `general`.
- Missing urgency staying null.
- PII/empty-text handling.
- Duplicate IDs and duplicate text groups.
- Source provenance and license metadata.
- Conversation-level split leakage.

### Work item E — audit and approve

Produce a mapping audit with counts by source, original source label, canonical label, mapping status and language. Human-review every `needs_review` mapping sample before admitting it into the training set.

---

## 11. Sources and license references

- [TWCS Kaggle dataset card — fields and CC BY-NC-SA 4.0 license](https://www.kaggle.com/thoughtvector/customer-support-on-twitter)
- [Bitext Hugging Face dataset card — fields, size, English language and CDLA-Sharing-1.0](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset)
- [Bitext dataset README — intent/category definitions and fields](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset/blob/main/README.md)
- [BANKING77 Hugging Face dataset card — 13,083 English examples, 77 intents, CC BY 4.0](https://huggingface.co/datasets/PolyAI/banking77)
- [CFPB Consumer Complaint Database API release notes — September 2026 narrative removal](https://cfpb.github.io/api/ccdb/release-notes.html)
- [CFPB published data fields](https://www.consumerfinance.gov/complaint/data-use/)
- [CFPB data-use caveats](https://www.consumerfinance.gov/data-research/consumer-complaints/)
