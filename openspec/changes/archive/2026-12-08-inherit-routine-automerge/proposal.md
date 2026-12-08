## Why

Commit e8b62b43d removed this repository's merge overrides so that the shared Renovate preset owns merge policy. Since then Renovate merges routine updates once the required checks pass, as it did with #343 on 2026-12-08. The accepted spec still says dependency automation must not automerge, so it describes behavior the repository chose to drop.

## What Changes

- State that routine dependency updates merge themselves under the shared policy once the protected checks pass, and that majors wait for a person.

## Capabilities

### Modified Capabilities

- `dependency-management`: routine updates follow the shared automerge policy instead of a manual merge.

## Impact

Only the accepted spec changes. Branch protection and Renovate configuration already behave this way.
