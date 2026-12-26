# SupportIQ — Data Retention, Erasure and Privacy Governance Proposal

**Document ID:** SIQ-RET-001  
**Version:** 0.1.1  
**Status:** Owner-approved product retention schedule — applicable privacy/legal validation remains a production gate  
**Stage:** 1.3.9 — Data lifecycle and privacy governance  
**Related documents:** SIQ-PRD-001 v0.3.0, SIQ-DEC-001 v0.4.0, SIQ-DOM-001 v0.2.0, SIQ-DB-001 v0.2.0, SIQ-PHYS-001 v0.1.3, SIQ-API-001 v0.3.0, SIQ-TAX-001 v0.1.1, SIQ-TEST-001 v0.1.0  
**Prepared:** 2026-12-26  
**Legal baseline checked:** 2026-12-26; India-first planning assumption; not legal advice

> This proposal supplies a practical default retention schedule for owner review. Statutory applicability depends on SupportIQ's legal entity, role for each processing activity, hosting/service model, customer sector, data-subject location and applicable sectoral/contractual requirements. The proposed product periods are not represented as statutory periods. Indian privacy counsel must validate the final policy and customer Data Processing Agreement (DPA) before production use.

## 1. Executive recommendation

Adopt a data-class-specific retention schedule with:
- A defined purpose and clock-start event for every class.
- The shortest period that still supports the stated service, security, legal and contractual purpose.
- Prompt deletion of credentials, tokens and revoked authentication factors.
- A proposed 24-month default for closed ticket content, prediction evidence and ordinary tenant business-audit history, subject to customer contract, sector-specific law and documented legal holds.
- A minimum 180-day rolling ICT security/operations log window for covered entities under the existing CERT-In Directions.
- A separate one-year security-log safeguard baseline for the relevant personal-data access/security logs when DPDP Rule 6(1)(e) becomes effective on 2027-05-13.
- Encrypted rolling backups with a proposed 35-day expiry window, deletion replay after restore, and short-lived exports.
- A tenant-termination process with a controlled export window, primary-store deletion, backup expiry and narrowly scoped lawful evidence retention.
- No use of private tenant ticket content or human reviews for cross-tenant training/model improvement by default (OD-011).

The policy must distinguish ordinary business records, security logs, raw ICT telemetry, immutable prediction/review evidence, backup copies and data retained under a legal hold. One retention period must not be applied to every table or log.

## 2. Product and legal scope

### 2.1 Product data boundary

SupportIQ MVP currently includes:
- Global User identity and verified email/mobile identifiers.
- Tenant Memberships, role assignments, invitations, credentials, sessions and MFA factors.
- Workspace registration/verification metadata.
- Manually created ticket subject/body and operational status.
- Classification attempts, immutable PredictionSnapshots, taxonomy references and HumanReviews.
- Human Assignment records and tenant audit events.
- Platform security events, application/ICT logs, backups and administrative exports.

Attachments, public intake, external ticketing integrations, bulk import and customer-facing intake remain out of MVP. If introduced later, each needs its own data inventory, access controls and retention rule before implementation.

### 2.2 Processing-role allocation

The role must be assessed per processing activity; a contract label alone does not determine legal status.

| Processing activity | Working role assumption for design | Contract / design requirement |
|---|---|---|
| Customer end-user ticket subject/body, ticket metadata, prediction and human review | Customer is expected to determine business purposes and act as Data Fiduciary/controller; SupportIQ acts as processor/service provider on documented instructions. | DPA must specify purpose, data categories, instructions, access, security, subprocessors, rights-request assistance, breach support, retention, return and deletion. Confirm per customer/sector. |
| Workspace administrator/member account, SupportIQ authentication and platform security telemetry | SupportIQ may determine some independent account/security purposes and may be a separate Data Fiduciary/controller for those activities. | Publish SupportIQ's own notice/purpose/legal basis and responsible contact; separate these records from tenant ticket data. Validate the actual role with counsel. |
| Cloud, email, observability and backup vendors | Subprocessors where they process data on SupportIQ's behalf; some vendors may independently determine limited purposes. | Maintain subprocessor register, contracts, locations, transfer/access controls, retention/deletion commitments and downstream deletion evidence. |
| Public research/training datasets | Separate dataset steward/licence and project governance role; not customer ticket processing under the ordinary support purpose. | Keep source revision, licence, mapping, annotation and consent/provenance separate. Existing TWCS/Banking77/Bitext candidate mappings are not approved production gold labels. |

Do not assume SupportIQ owns a customer's legal retention decision for ticket content. The product default is a standard contract position; customer-specific statutory or sectoral requirements must be resolved before that tenant is activated for real data.

### 2.3 Jurisdiction assumption and scope boundary

This first policy pass is India-first because the project is being designed from India. It is not a complete global privacy schedule. Before accepting customers or processing data in another country/sector, add the applicable jurisdictional annex (for example, EU/EEA GDPR, UK GDPR, US state privacy, financial/health/telecom rules) and resolve conflicts through legal review.

For GDPR-scope processing, storage limitation and data minimisation under Article 5, and erasure rights and exceptions under Article 17, require a separate applicability assessment; do not transplant the India schedule as a universal rule.

## 3. India regulatory baseline and effective dates

### 3.1 DPDP Act and Rules — phased commencement

The Digital Personal Data Protection Act, 2023 commencement notification dated 2025-11-13 stages the Act's provisions. Sections 3–5, Section 6(1)–(8) and (10), Sections 7–10 and Sections 11–17, among others, commence eighteen months after publication: **2027-05-13**. The Digital Personal Data Protection Rules, 2025 use a matching phased commencement: Rules 3, 5–16, 22 and 23 commence eighteen months after publication on **2027-05-13**. As of this proposal date (2026-12-26), the core Section 8 erasure obligations and Rule 6/Rule 8 provisions discussed below are forthcoming, not yet in force. Re-check Gazette amendments and commencement notifications before production launch.

Relevant forthcoming requirements for the design:
- DPDP Act Section 8(7) requires erasure when consent is withdrawn or the specified purpose is no longer being served, whichever is earlier, unless retention is necessary for compliance with another law; the Data Fiduciary must cause its processor to erase data it supplied for processing.
- DPDP Rules 2025 Rule 6(1)(c) requires visibility of access through logs, monitoring and review to detect unauthorised access, investigate and remediate.
- Rule 6(1)(e) requires logs and personal data to be retained for one year for detecting unauthorised access, investigation, remediation and continued processing after compromise, unless another law requires otherwise. Design this as a separate security-evidence class, not as a reason to keep every ticket or every application log for one year.
- Rule 7 provides breach-intimation requirements, including a 72-hour detailed intimation to the Board after awareness, subject to the rule's conditions. Incident handling must preserve the relevant evidence.
- Rule 8(1) and the Third Schedule specify purpose-deemed-no-longer-served periods for particular classes of Data Fiduciaries (including specified large e-commerce, online gaming and social-media categories). Do not treat the Third Schedule's three-year entries as a universal retention period for every SaaS provider.
- Rule 8(3)'s one-year retention of personal data, associated traffic data and processing logs is expressly tied to purposes in the Seventh Schedule (State/instrumentality purposes). Do not cite it as a general one-year requirement for all private SaaS processing.

The final legal mapping must confirm whether SupportIQ, each customer and each subprocessor are Data Fiduciaries/Data Processors for the relevant activity, and whether a specific sectoral or other law overrides the default schedule.

### 3.2 CERT-In Directions — existing cyber-log requirement

CERT-In's Directions dated 2022-04-28 require covered service providers, intermediaries, data centres, body corporates and government organisations to enable logs of ICT systems and maintain them securely for a rolling **180 days**. The Directions state that logs are to be maintained within Indian jurisdiction and made available to CERT-In with an incident report or when directed. CERT-In's published FAQ says logs may also be stored outside India if the entity can produce them to CERT-In in a reasonable time. It also expects successful and unsuccessful events relevant to incident analysis to be recorded.

Design rule:
- Treat SupportIQ's Indian operating entity as within the covered-body-corporate/service-provider analysis; legal counsel must confirm the exact entity/territorial application.
- Maintain a 180-day searchable/available rolling ICT-log window at minimum.
- Prefer an India-resident log copy for the conservative initial deployment. Any offshore-only or offshore-primary design must be reviewed against the Direction and FAQ production-time requirement before launch.
- Do not place ticket bodies, passwords, session secrets, setup/reset tokens, TOTP secrets or recovery codes into logs.
- Record both successful and unsuccessful security-relevant events with synchronized timestamps and a request/correlation identifier.
- Design incident response to support the applicable six-hour CERT-In reporting window for reportable cyber incidents. Contractual confidentiality terms do not remove statutory reporting obligations.

The Direction separately requires data centres, VPS providers, cloud service providers and VPN service providers (as defined for that Direction) to retain specified subscriber/customer registration information for five years or longer after cancellation/withdrawal of registration. Do not automatically apply that special provider-record rule to every SaaS customer table. Confirm whether SupportIQ itself operates a covered data-centre/VPS/cloud/VPN service or only consumes a third-party cloud provider; the provider's own records and SupportIQ's customer-account records are distinct.

### 3.3 Other applicable laws and contracts

The schedule is subordinate to a verified legal obligation, court/regulatory order, customer-sector rule, financial/health/telecom requirement, tax/accounting obligation or contract that actually applies to the relevant entity and record. Do not retain every tenant's tickets merely because some customers may operate in regulated sectors. Use a documented tenant/record-specific legal schedule and preserve only what is required.

## 4. Proposed MVP retention schedule

The periods below are **recommended product defaults for owner/legal review**, not blanket statutory periods. The final contract must permit a shorter lawful period or a longer documented mandatory period where applicable. Where SupportIQ is a processor, the customer's documented instruction and DPA control customer-content retention, subject to applicable law.

| Data class | Clock starts / trigger | Proposed default | Deletion / treatment | Basis and notes |
|---|---|---:|---|---|
| Global User profile and verified email/mobile identifiers | Account becomes eligible for deletion after the User has no active Membership in any Tenant and no remaining SupportIQ account/security purpose. | Active account; then 30-day closure window. | Disable access promptly; delete credentials/secrets promptly; delete or irreversibly anonymize identifiers at the end of the 30-day window unless a specific legal hold/obligation applies. Do not delete a global User who still has an active Membership elsewhere. | Product recommendation. Account deletion and identity-global uniqueness need coordinated workflow. |
| Tenant Membership profile and role history | Membership termination/removal. | Active Membership; then 30 days for offboarding/appeal/export administration. | Disable the Membership immediately; remove personal profile fields after the window or anonymize them in retained audit rows. Preserve only minimum actor-reference material needed for approved audit/security retention. | Product recommendation; customer contract/sector rules may override. |
| Password hashes and active credential state | Account disablement/deletion or credential replacement. | While credential is active. | Delete the old password hash immediately after successful credential replacement; delete all credential hashes promptly when the account is finally deleted. Never retain plaintext passwords. | Security design; no historical password value is retained. |
| Browser session token hashes and active session state | Session expiry or revocation. | Until expiry/revocation; then purge token hash within 30 days. | Revoke immediately on logout, password reset/change, account suspension and relevant security event. Retain a separate minimal security event record under the security-log schedule; do not retain a reusable session token. | Product recommendation. |
| Invitation/setup/reset token hashes and MFA recovery-code hashes | Token consumption, revocation, expiry or recovery-code use. | Until one-time consumption/revocation/expiry. | Delete the secret hash promptly on consumption/revocation/expiry; keep only non-secret event metadata under the security-event schedule. For an invitation, retain the approved 24-hour expiry; password-reset expiry remains an authentication-detail decision. | SIQ-PHYS-001/OD-006/OD-012 security rules. Never log raw token/code. |
| TOTP shared secret and active factor material | Factor enrollment confirmation and factor revocation. | While factor remains enrolled. | Store encrypted; delete cryptographic material immediately on factor revocation or User deletion. Remove consumed/replaced recovery hashes immediately. Retain only non-secret enrollment/recovery audit metadata. | Security necessity; no plaintext backup/log copy. |
| Workspace registration and company-verification metadata | Registration rejected/withdrawn or workspace activated. | Pending request: 12 months after final decision; active workspace: while required for workspace administration/verification. | Delete uploaded verification material promptly after a decision if any is collected by an approved process; MVP should prefer a verified external reference/status and avoid storing identity documents. Retain minimal decision/evidence-reference metadata for 12 months, unless a legal requirement needs longer. | Product recommendation; exact company verification evidence/legal basis is a separate onboarding detail. |
| Ticket subject/body and tenant-provided ticket metadata | Ticket is finally closed/resolved; reopen resets clock after subsequent final closure. | 24 months after final closure. Open/in-progress tickets are retained while genuinely active; review tickets with no activity for 24 months rather than retaining them indefinitely without review. | Delete or irreversibly anonymize ticket content at expiry. Preserve only non-identifying aggregates where re-identification risk has been assessed. Customer DPA may specify a shorter/longer lawful period. | Product default proposal; not a universal legal period. Ticket inactivity/auto-closure behavior needs a product decision. |
| PredictionSnapshots, PredictionOutputLabels and ClassificationAttempts | Parent Ticket retention expiry; attempts that do not produce a Ticket result are separately aged from completion/failure. | Follow the 24-month closed-ticket period; orphaned failed attempts: 90 days after completion. | Delete/anonymize with the parent Ticket; keep taxonomy/model version identifiers only where non-personal and useful. Do not retain customer text or derived personal data for future training by default. | Product recommendation; immutable during operational life, but immutability does not override lawful erasure. |
| HumanReviews and review labels/reasons | Parent Ticket final closure. | Follow the 24-month closed-ticket period. | Delete/anonymize with parent Ticket; review reason must not include unnecessary personal data. Keep only non-identifying aggregate quality metrics if approved. | Product recommendation; OD-011 cross-tenant model improvement remains OFF by default. |
| Assignment history and Ticket status/history events | Parent Ticket final closure. | Follow the 24-month closed-ticket period. | Delete/anonymize with parent Ticket unless required for a scoped legal hold/customer contract. Keep status/assignment event metadata minimal. | Product recommendation; preserve operational audit while Ticket exists. |
| Tenant business-audit events (non-security) | Event timestamp. | 24 months from event. | Retain minimal actor/target/action/time metadata; pseudonymize actor identifiers where the relevant identity has been erased and audit purpose still exists. Do not copy ticket body, credentials or message content into audit metadata. | Product recommendation; longer retention only with documented law/sector/contract requirement. |
| Platform security and personal-data access logs | Event timestamp. | 1 year for relevant access/security logs; revalidate after DPDP Rule 6(1)(e) commencement on 2027-05-13. | Restrict to security personnel; tamper-evident storage; remove unnecessary fields; erase at expiry unless an incident/legal hold requires longer. | Forthcoming DPDP Rules 2025 Rule 6(1)(e) security safeguard requirement. One year is for this security-evidence purpose, not every data class. |
| General ICT/infrastructure/application logs (firewall, network, web, DB, system, SSH, etc.) | Event timestamp. | Rolling 180 days minimum for covered entities; retain relevant personal-data security logs for 1 year where Rule 6(1)(e) applies. | Use structured redaction; no ticket body or secrets. Make logs available for CERT-In requests; prefer an India-resident copy pending legal confirmation of the FAQ's offshore-storage clarification. | Existing CERT-In 2022 Directions; 1-year overlay for relevant personal-data security logs under forthcoming DPDP Rule 6. |
| Incident-response evidence / legal investigation material | Incident opened/identified and case closed. | 1 year after incident closure as a product default, or longer where regulator/law/hold requires. | Separate incident case from ordinary tenant audit; preserve only evidence necessary for investigation, regulator response and remediation. Review scope quarterly while held. | Product default proposal; CERT-In/other statutory direction may require timely production or a longer, case-specific period. |
| Tenant audit exports and generated downloadable files | Export generation. | 7 days. | Private, tenant-scoped, short-lived links; automatically delete generated file at expiry; log creation/download/deletion without recording file contents. Customer's downloaded copy is outside SupportIQ's control. | Product security recommendation. |
| Backups and database snapshots | Backup creation. | 35-day rolling retention. | Encrypt, access restrict and test restore. Deleted records may remain inaccessible in a backup only until its scheduled expiry; do not restore them into live service without replaying deletion/erasure records. No ad hoc long-lived backup copies. | Proposed recovery window, not statutory minimum. RPO/RTO and infrastructure capability must validate it. |
| Caches, search indexes, temporary files and derived copies | Primary-record deletion/erasure event. | Purge within 24 hours, where technically controllable. | Propagate deletion tombstones to caches/indexes/derived stores; verify completion. | Product recommendation; include subprocessors and asynchronous jobs in the deletion workflow. |
| Subprocessor copies | Customer instruction/primary retention expiry or subprocessor contract trigger. | No longer than SupportIQ's approved processing purpose and DPA instruction, subject to a mandatory security/legal hold. | Flow down retention/deletion obligations; obtain deletion/return confirmation; inventory replicas, logs, backups and support copies. | DPA / processor governance requirement; map subprocessor-specific backup expiry. |
| Tenant termination | Tenant termination effective date. | 30-day export/retrieval window; primary-store purge within 30 days after that window; backup copies expire within the next 35-day backup cycle. | Disable workspace access at termination; provide controlled export; delete primary tenant content, indexes and derived copies; keep only separately justified legal/security evidence, tenant-isolated and inaccessible for ordinary product use. | Product recommendation. DPA and tenant-specific legal holds may change the sequence. |

### 4.1 Why the schedule separates the two log periods

The CERT-In 180-day period is a rolling minimum for ICT-system logs for covered entities. DPDP Rule 6(1)(e), when effective, calls for one-year retention of logs and personal data for the specified security-safeguard purpose. Therefore:
- Keep ordinary covered ICT logs for at least 180 days.
- Keep relevant personal-data access/security logs for one year where Rule 6(1)(e) applies.
- Avoid a blanket one-year retention of all ticket content, every application event or every customer record merely because Rule 6 refers to one-year security evidence.
- Keep a field inventory for each log stream so the security-evidence class is identifiable and minimised.

### 4.2 Retention exceptions and legal holds

A legal hold must:
- Be approved by Legal/authorized compliance owner, tied to a specific matter and legal authority.
- Identify exact Tenant, data classes, date range, people/resources, systems and reason.
- Preserve the smallest set of data necessary; do not freeze an entire Tenant's account by default.
- Restrict access, log all hold access and prevent ordinary purge jobs from deleting in-scope records.
- Be reviewed at least every 90 days for scope and continued necessity (proposed governance cadence).
- Be released promptly when the basis ends; normal retention resumes and expired data is purged.
- Record why a deletion request cannot be fully completed while a valid legal hold/statutory duty remains, and delete unrelated data.

No retention extension may be justified solely by “might be useful later”, product analytics, model training or speculative litigation.

## 5. Deletion, anonymization and tenant termination workflow

### 5.1 Deletion request / retention expiry

1. Authenticate the requester and establish authority (Data Principal, Tenant Owner/customer contact, legal representative or verified instruction from the customer Data Fiduciary).
2. Determine the processing role for the affected record: SupportIQ as Data Fiduciary or Data Processor acting on customer instruction.
3. Identify all data classes, linked records, tenants, processors, backups and legal holds.
4. Stop new processing not needed to fulfil the request; suspend training/research use (already OFF by default).
5. Delete or irreversibly anonymize primary records according to the approved class schedule.
6. Propagate to prediction/review children, status/assignment history, search indexes, caches, exports, temporary files and subprocessors.
7. Enqueue backup deletion tombstones and ensure the next restore replays them before exposing restored data.
8. Keep a minimal non-content deletion-completion record: request ID, verified authority, data classes, completion timestamps, systems/processors, exceptions and hold references.
9. Notify the requester/customer of completion or the narrow reason for a lawful exception, subject to security restrictions.
10. Verify and report processor/subprocessor completion; retain only the deletion evidence permitted by the schedule.

Anonymization must be assessed for practical re-identification risk. Hashing, pseudonymization, tokenization or removal of a name alone does not automatically make a record anonymous.

### 5.2 Tenant termination sequence

- On termination, block ordinary tenant access and revoke tenant sessions/invitations.
- Confirm Owner/customer contact and provide a secure export opportunity for 30 days under the proposed default.
- At the end of the export window, start primary-store deletion within the next 30 days.
- Delete or anonymize ticket, prediction, review, assignment, membership and tenant business data; preserve only separately approved legal/security records.
- Remove search/index/cache/temporary copies within 24 hours of primary deletion where technically controllable.
- Expire encrypted backups on the rolling 35-day schedule and replay tombstones after any restore.
- Obtain subprocessor deletion/return confirmations under the DPA.
- Retain a minimal termination/deletion certificate; it must not contain ticket bodies, passwords, tokens or unnecessary PII.
- Do not promise instant eradication from immutable backups; disclose the bounded backup expiry window in the customer contract and privacy notice after legal approval.

## 6. Privacy and security controls required alongside retention

### 6.1 Data minimization and product UX

- Ticket form should instruct users not to include passwords, payment-card numbers, authentication codes, government identifiers or unrelated sensitive information.
- Add server-side length/input limits and validation; avoid requesting customer end-user identity/contact details in the MVP unless the approved use case requires them.
- No attachment storage in MVP. If attachments are later approved, add content scanning, access logging, file-type/size controls, retention, export and deletion requirements first.
- Do not log ticket subject/body, full model prompt, complete model output payload, email content, password reset links, invitation links, session tokens, TOTP secrets or recovery codes.
- Redact or tokenize personal data in diagnostics and observability traces.
- Restrict tenant content to authorized tenant roles and resource scope; platform support access requires a separately approved, time-bound and audited access process.

### 6.2 Access, encryption and processor controls

- Encrypt personal data in transit and at rest; separate key material and rotate according to a reviewed key-management policy.
- Restrict production data and log access by least privilege; distinguish tenant audit readers, platform security readers, backup operators and ordinary app runtime.
- Use separate production, support, analytics, training and backup access paths.
- Require processor/subprocessor agreements with purpose limitation, confidentiality, security, incident assistance, data-subject-request support, return/deletion, audit/assurance and onward-processor controls.
- Ensure a customer can obtain a machine-readable export of tenant data and a deletion/termination confirmation under its contract.
- Cross-tenant model improvement/training stays OFF by default (OD-011). No ticket body, prediction or HumanReview may be promoted into a shared training corpus without a new explicit governance decision and lawful basis/authorization.

### 6.3 Rights and request handling

The final product/privacy notice and API must define the applicable rights and response process for:
- Access/copy and information about processing.
- Correction/completion/update.
- Erasure/deletion, subject to legal retention exceptions.
- Consent withdrawal where consent is the legal basis.
- Grievance handling and escalation to the appropriate contact/authority.
- Customer instructions when the customer is the Data Fiduciary and SupportIQ is processor.

Build one privacy-request register with identity verification, authority, scope, deadline, status, exception/legal-hold reason, processor propagation and completion evidence. Do not expose another person's or another Tenant's data in response to a request.

## 7. Audit and accountability requirements

Keep at least three distinct records:
1. **Tenant business audit:** membership/role changes, ticket state, reviews, assignments and exports. No ticket body or secrets.
2. **Platform security audit:** login/failed login, MFA events, session revocation, privileged access, support access, security settings, incident actions and legal-hold administration.
3. **ICT operational/security logs:** infrastructure, network, application and database event streams used for incident detection and response.

For each record family document event fields, PII content, access group, integrity controls, retention clock and deletion behavior. Do not solve the tension between immutable evidence and lawful erasure by granting broad UPDATE/DELETE privileges to the application runtime. Use a separately authorized and audited retention/deletion process with narrow scope.

## 8. Implementation requirements and test criteria (design only)

Before coding the retention subsystem, the approved final design must specify:
- A central data-class registry with class code, purpose, controller/processor role, clock-start event, period, legal basis/contract reference, permitted exceptions and deletion mechanism.
- Per-record timestamps or derivable clock-start events; do not rely on created_at for every class where closed_at, consumed_at, revoked_at, termination_at or event time controls expiry.
- A scheduled retention worker with idempotent batches, retry, observability, tenant scope and deletion tombstones.
- Legal-hold tables and authority workflow with scope, approval, review date and release.
- Cascading/explicit deletion graph for Tenant, Ticket, attempts, prediction, human review, assignment, audit, indexes, caches, exports and subprocessors.
- Backup inventory, encryption, lifecycle expiry, restore controls and tombstone replay.
- Tenant-scoped export format, short TTL and completion audit.
- DPA/subprocessor inventory and retention attestations.
- Operational alerting for failed/overdue deletion and incident logs approaching retention expiry.

Required integration tests:
- Retention clock is calculated from the correct business event, including reopen/reclose and tenant termination.
- Tenant A purge never affects Tenant B records; RLS and composite keys remain active during purge/export.
- Open tickets and records under legal hold are not deleted prematurely.
- Expired ticket/prediction/review/assignment history is deleted as a coherent set.
- Consumed/revoked credentials and MFA secrets are purged; security metadata remains only for its approved period.
- Security logs remain available for the full applicable 180-day/one-year windows; ordinary non-security ticket content is not retained merely to satisfy a log obligation.
- Backups expire on schedule; restoring a backup cannot resurrect a deleted record into active service.
- Search indexes, cache, exports and subprocessor copies receive deletion tombstones.
- A failed deletion is retried and escalated; the request is not marked complete until required targets are verified.
- Legal hold blocks only the defined scope and is released when the hold ends.
- Deletion certificate contains no raw ticket data, credential or unnecessary personal data.

## 9. Owner decisions requested

Please approve or revise these proposals explicitly:

1. **Default closed-ticket content period:** 24 months after final closure, subject to customer DPA, shorter lawful request and sector-specific overrides.
2. **Predictions, human reviews, assignments and status history:** follow the parent Ticket's 24-month closed-ticket period; failed/orphaned inference attempts expire after 90 days.
3. **Identity and membership:** preserve active global identities while they have any active Membership; after last Membership/account closure, use a 30-day offboarding window, then delete/anonymize identifiers unless a documented legal/security purpose requires a minimum record.
4. **Authentication secrets:** revoke sessions promptly; purge session token hashes within 30 days after terminal state; delete invitation/reset/recovery secret hashes on consumption/revocation/expiry; delete TOTP secrets immediately when the factor is revoked.
5. **Tenant business audit:** 24 months from event, minimal metadata only.
6. **Security/access logs:** one year for relevant personal-data access/security evidence when DPDP Rule 6(1)(e) takes effect on 2027-05-13; separately maintain the CERT-In 180-day rolling ICT-log window for covered entities.
7. **Backups:** encrypted 35-day rolling expiry, deletion tombstones and restore replay.
8. **Exports:** seven-day file expiry.
9. **Tenant termination:** 30-day export window, primary-store deletion within 30 days thereafter and residual backup expiry within 35 days.
10. **Legal holds and statutory/sector/contract overrides:** narrow scope, approved authority, 90-day review cadence and deletion as soon as the basis ends.
11. **Processor/subprocessor policy:** customer DPA instructions govern customer ticket data where SupportIQ is processor; require deletion/return confirmation.
12. **Jurisdiction:** approve an India-first MVP schedule only; other jurisdictions/sectors require annexes before onboarding those customers.

## 10. Open legal and operational validation items

Before production:
- Indian privacy counsel confirms SupportIQ's Data Fiduciary/Data Processor role per data class and each customer contract.
- Counsel confirms applicability and implementation date of DPDP Act/Rules provisions, CERT-In scope, log-location/production interpretation and any subsequent Gazette amendment.
- Counsel determines whether SupportIQ itself is a covered cloud/VPS/data-centre/VPN service provider for the special five-year subscriber-registration record rule, distinct from its use of a third-party cloud provider.
- Review customers' sectors (financial services, insurance, healthcare, telecom, public sector, etc.) for additional retention, recordkeeping, localization, secrecy or audit obligations.
- Confirm countries of establishment, customer location, data-subject location, hosting regions, support access locations and cross-border transfer/subprocessor arrangements.
- Validate the 24-month ticket/audit defaults, export window, termination sequence, backup period and processor deletion commitments against customer expectations and contractual obligations.
- Publish the final retention schedule, privacy notice, rights/grievance contact, DPA and subprocessor list.
- Test deletion and backup restore behavior before any production personal data is accepted.

No real customer data may enter production until OD-010 is approved and the applicable legal/privacy review is complete.

## 11. Official source references checked on 2026-12-26

1. **Digital Personal Data Protection Act, 2023 — India Code / official text:** https://www.indiacode.nic.in/bitstream/123456789/22037/1/a2023-22.pdf
   - Section 8(7): erasure when consent is withdrawn or purpose no longer served, subject to retention required by law.
2. **DPDP Act commencement notification, G.S.R. 843(E), 2025-11-13 — Gazette of India:** https://egazette.gov.in/WriteReadData/2025/267647.pdf
   - Phased commencement; Sections 7–10 and related provisions start eighteen months after publication (2027-05-13).
3. **Digital Personal Data Protection Rules, 2025, G.S.R. 846(E), 2025-11-13 — Gazette of India:** https://egazette.gov.in/WriteReadData/2025/267650.pdf
   - Rule 1 commencement schedule; Rule 6(1)(c),(e) security logging and one-year retention of relevant logs/personal data; Rule 8 and schedules.
4. **CERT-In Directions under IT Act Section 70B, 2022-04-28:** https://www.cert-in.org.in/PDF/CERT-In_Directions_70B_28.04.2022.pdf
   - Paragraph (iv): rolling 180-day ICT logs for covered entities; paragraph (v): specified five-year subscriber/customer records for data-centre, VPS, cloud and VPN service providers.
5. **CERT-In FAQ on Cyber Security Directions, May 2022:** https://www.cert-in.org.in/PDF/FAQs_on_CyberSecurityDirections_May2022.pdf
   - Q7/Q11: categories of covered entities; Q24: six-hour incident reporting clarification; Q25: body-corporate scope; Q35: offshore storage may be used where logs can be produced to CERT-In in reasonable time; Q37: illustrative ICT-log types and successful/unsuccessful events.
6. **EU GDPR, consolidated official EUR-Lex text:** https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/
   - Articles 3, 5 and 17 apply only where GDPR territorial/material scope is met; separate jurisdictional annex/legal review required.

This document is a product/security design proposal, not a legal opinion. Recheck all official sources and applicable sectoral requirements immediately before final approval and production launch.

## 12. Approval boundary

OD-010 remains **partially resolved** until the owner explicitly approves the retention periods/triggers, deletion/anonymization behavior, backup/export/termination treatment, legal-hold process, role allocation and India-first jurisdiction assumptions, and applicable privacy/legal review is complete.

Approval of a product schedule does not certify legal compliance, replace customer DPAs or override a mandatory sectoral/regulatory retention requirement. SIQ-PHYS-001 v0.1.3 remains the approved physical-schema baseline; any required retention fields/tables/privileges or deletion workflow changes must be documented as a separate physical-schema revision before DDL.


## 13. Owner approval record — 2026-12-26

**Owner approval:** Approved. The owner accepts the proposed data-class retention periods and clock-start triggers, deletion/anonymization behavior, legal-hold process, backup/export/tenant-termination treatment, working processing-role allocation and India-first planning assumptions as SupportIQ's product-policy baseline.

**Remaining production gate:** Applicable privacy/legal review is still required. Counsel must validate SupportIQ/customer/subprocessor roles per processing activity, the entity and territorial scope of CERT-In and DPDP requirements, sector-specific and contractual overrides, cross-border/log-location treatment, DPA wording and conflicts with customer instructions. The schedule must be revised if that review identifies a mandatory change. Owner approval is not a legal opinion and does not make forthcoming statutory provisions effective before their notified commencement.

OD-010 is owner-approved at the product-policy level and partially resolved overall until applicable privacy/legal validation and any resulting revisions are complete. No real customer data may enter production before that gate. SIQ-PHYS-001 v0.1.3 remains the approved physical-schema baseline; any retention-driven schema changes require a separate reviewed revision before DDL.
