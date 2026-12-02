## REMOVED Requirements

### Requirement: Tooltip input publication requires current-build parity

**Reason**: The gate forced a full local render of about 3,000 pages, about 20 minutes, after every change to a generated page, data module, or template. On release day it found no wiki defect: its only failure was a fault in its own comparison, and the tooltip defects were found by page review.

**Migration**: Run `wiki check-tooltips` when a review of tooltips against the game is wanted. Deploys keep their live render, revision, and link checks.

## MODIFIED Requirements

### Requirement: Local parity supplements existing live publication checks

The parity check SHALL run locally without writing to the live wiki. It SHALL not replace the live render, revision, and link checks of a deploy.

#### Scenario: Parity passes before a live revision conflict

- **WHEN** local parity passes but a live revision check fails
- **THEN** the deploy still refuses the write
- **AND** the parity run itself writes no live page
