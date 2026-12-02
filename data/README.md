# Data Directory

This directory contains datasets and intermediate artifacts
used by the Customer Support Intent Classifier.

## Structure

### raw/
Original source datasets downloaded from approved sources.

- Preserve original datasets unchanged.
- Never commit raw customer-support data.

### interim/
Temporary datasets and artifacts generated during development.

Examples:
- Annotation workbooks
- AI-assisted review outputs
- Adjudication records
- Dataset quality audit reports

AI-generated suggestions must never be treated as approved
human annotations or gold labels.

### processed/
Finalized datasets prepared for model development.

Examples:
- Human-adjudicated datasets
- Training datasets
- Validation datasets
- Frozen test datasets

## Data Governance

- Preserve source datasets and their provenance.
- Record dataset versions and checksums.
- Protect customer information and personal identifiers.
- Review dataset licensing before reuse or distribution.
- Never commit raw, interim, or processed data to Git.