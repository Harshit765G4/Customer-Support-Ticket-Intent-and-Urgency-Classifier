## Original Spec (do not edit)

**Project Title:** Customer Support Ticket Intent Classifier

**Problem Statement:** Support teams manually read and route tickets to departments, causing delays when volume spikes.

**Proposed Solution:** Train a multi-class text classifier using fine-tuned DistilBERT to categorise incoming support tickets by intent and urgency.

**Key Features:** Text cleaning and class balancing pipeline; DistilBERT fine-tuning for multi-label classification; Intent categories: billing, technical, complaint, general; Urgency scoring based on linguistic cues; Auto-routing output with department tag; Confidence threshold for human-review flagging

**Expected Learning Outcomes:** Multi-class vs multi-label classification, handling class imbalance in text data, deploying NLP classifiers

---

## Clarifications and Extensions
(Everything below is added by me and is open to revision. Each item notes how it differs from the original.)

1. Users and decision: ...
2. Inputs / outputs: ...
3. Cost of errors: ...
(keep the rest of the skeleton here)
