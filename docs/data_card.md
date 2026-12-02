# Data Card — Phase 1 (Draft)

## Intended use

Research and portfolio demonstration of customer-support ticket intent routing and urgency triage. Not approved for production decisions, regulated financial operations, security response, or safety-critical use.

## Sources

### BANKING77
- Identifier: `PolyAI/banking77` on Hugging Face.
- Published size: 13,083 examples; 10,003 train and 3,080 test.
- Published task: fine-grained single-domain banking intent classification, 77 labels.
- Published license: CC BY 4.0 (verify the current upstream card before reuse).
- Pipeline policy: load only `train`; leave upstream `test` unrequested and untouched in Phase 1.
- Label quality: `silver_mapped`, because original fine-grained labels are coarsened into the project's four-class taxonomy. The current provisional map covers 73 source intent types: 40 billing, 28 general, and 5 technical; these are label-type counts, not example counts.
- Important limitation: source taxonomy does not identify complaint as a distinct intent. No Banking77 examples are mapped to `complaint`.
- Excluded categories: compromised/lost/stolen card or phone incidents and retained-card ATM incidents because the target taxonomy lacks a dedicated security route.

### Customer Support on Twitter (TWCS)
- Identifier: Kaggle `thoughtvector/customer-support-on-twitter`.
- Published description: over 3 million tweets/replies; seven fields including anonymized IDs, inbound flag, timestamp, text and reply links.
- Published Kaggle license: CC BY-NC-SA 4.0. Kaggle page asks users of the full dataset/commercial applications to contact the creator.
- Pipeline policy: manually download after reviewing terms; no automated Kaggle scraping; raw CSV is never committed. Only inbound customer messages are sampled for annotation. Conversation IDs are reconstructed via parent links.
- Label quality: no source intent/urgency labels; all gold labels must be assigned by human annotators and adjudicated.
- Limitations: historical Twitter messages (primarily late 2017), platform-specific language, brand/customer selection bias, and possible residual personal information despite upstream anonymization and local masking.

## Label construction

- Canonical intents: billing, technical, complaint, general.
- Canonical urgency: low, medium, high, critical (ordered).
- Department is currently a deterministic mapping from intent, not an independently learned target.
- `silver_mapped` and `gold_human` must remain separate in all metrics and training manifests.
- Urgency is not inferred from Banking77; its urgency field remains blank.

## Preprocessing

- Exact duplicate detection uses NFKC normalization, case-folding, whitespace normalization, and SHA-256 hashes.
- TWCS processing samples inbound messages and masks common email, URL, phone, IP, account/card-number and social-handle patterns.
- PII masking is defense-in-depth, not guaranteed anonymization; manual review is mandatory.
- Conversation groups must remain within one split.
- Source/author IDs, dates and brand identifiers are not model text inputs.

## Known risks and limitations

- The four-way mapping is not a natural fit for Banking77; some coarse labels are weakly aligned. Inspect `configs/banking77_mapping.json` before interpreting results.
- Complaint data comes from human annotation of TWCS and could be underrepresented in a random sample; pilot sampling must be audited and may need controlled stratified enrichment.
- The Twitter dataset's non-commercial/share-alike terms create constraints for public, commercial, or deployed artifacts. Obtain appropriate permission/legal review before commercial use or public deployment of Twitter-derived model weights.
- Public social-media text can contain sensitive or identifying content. Masking may miss names and contextually identifying details.
- Label judgments are subjective; agreement and adjudication are required.
- No urgency labels exist in source datasets; urgency is a self-annotated target and its validity must be evaluated separately.

## Release policy

Do not publish raw source files or annotation exports containing personal data. Publish scripts, taxonomy, mapping, dataset manifests, aggregate statistics, and only legally shareable artifacts. Re-check source terms before every release.
