## RENAMED Requirements

- FROM: `### Requirement: Protected main enforces manual green merges`
- TO: `### Requirement: Protected main enforces green merges`

## MODIFIED Requirements

### Requirement: Protected main enforces green merges
The default branch MUST require the current aggregate CI status, linear history, administrator enforcement, and disabled force pushes. Routine dependency updates MAY merge themselves under the shared Renovate policy once those checks pass. Major updates MUST wait for a person.

#### Scenario: Green current dependency pull request
- **WHEN** a routine dependency pull request is current with the default branch and all required checks pass
- **THEN** Renovate merges it without a person

#### Scenario: Green major dependency pull request
- **WHEN** a major dependency pull request passes all required checks
- **THEN** it waits for a person to merge it

#### Scenario: Failed or stale dependency pull request
- **WHEN** a dependency pull request is stale or a required check fails
- **THEN** branch protection blocks its merge for every actor, including administrators

#### Scenario: Force push attempt
- **WHEN** an actor attempts to force push the default branch
- **THEN** branch protection rejects the update
