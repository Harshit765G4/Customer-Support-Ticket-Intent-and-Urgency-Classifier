# Phase 1 Data Architecture

```mermaid
flowchart TD
    A[BANKING77 pinned train split] --> B[77-to-4 explicit mapping]
    B --> C[Silver export + source-label provenance]
    D[TWCS Kaggle CSV - manually supplied] --> E[Schema validation]
    E --> F[Inbound-only filter]
    F --> G[PII masking + text hash dedup]
    G --> H[SQLite conversation-parent graph]
    H --> I[Deterministic sample + annotation queue]
    I --> J[Human annotation]
    J --> K[Optional AI-assist fields]
    K --> L[Human adjudication]
    L --> M[Gold-only finalization]
    M --> N[Conversation-aware stratified split]
    N --> O[Train]
    N --> P[Validation]
    N --> Q[Frozen test - final evaluation only]
```

## Trust boundaries

- Source files remain local and Git-ignored.
- BANKING77 coarse labels are marked `silver_mapped`, not gold.
- TWCS label fields are blank until human annotation and adjudication.
- AI-assisted candidates are stored separately and excluded from gold labels.
- The splitter accepts only `gold_human` records and groups on `conversation_id`.
- The test partition is generated once per dataset version and protected by a write-once output directory and SHA-256 manifest.
