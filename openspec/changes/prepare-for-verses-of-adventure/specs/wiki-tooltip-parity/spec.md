## REMOVED Requirements

### Requirement: Game tooltip evidence covers the build

**Reason**: The tooltip parity check is removed. Each run rendered about 3,000 pages locally, about 20 minutes, and every change to a generated page, data module, or template required a new run. On release day it found no wiki defect: its only failure was a fault in its own comparison, and the tooltip defects were found by page review.

**Migration**: Review tooltips against the game through page review and the game code. The design's list of deliberate differences (D14 of `adopt-data-backed-wiki`) still defines what a tooltip shows.

### Requirement: Incomplete tooltip evidence is reported

**Reason**: Removed with the tooltip parity check.

**Migration**: None.

### Requirement: Game markup is checked before comparison

**Reason**: Removed with the tooltip parity check.

**Migration**: None.

### Requirement: Every wiki tooltip is compared with its game source

**Reason**: Removed with the tooltip parity check.

**Migration**: Page review compares tooltips with the game where a change touches them.

### Requirement: Tooltip comparison reports complete coverage and differences

**Reason**: Removed with the tooltip parity check.

**Migration**: None.

### Requirement: Comparison exceptions are narrow and visible

**Reason**: Removed with the tooltip parity check.

**Migration**: D14 of `adopt-data-backed-wiki` lists the deliberate differences.

### Requirement: Player-dependent exclusions remain field-scoped and visible

**Reason**: Removed with the tooltip parity check.

**Migration**: None.

### Requirement: Tooltip input publication requires current-build parity

**Reason**: Removed with the tooltip parity check. Deploys no longer wait for a parity report.

**Migration**: Deploys keep their live render, revision, and link checks.

### Requirement: Local parity supplements existing live publication checks

**Reason**: Removed with the tooltip parity check.

**Migration**: None.
