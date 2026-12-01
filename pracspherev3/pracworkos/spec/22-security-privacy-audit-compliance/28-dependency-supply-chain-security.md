# Dependency & Supply Chain Security

## Risks

- vulnerable Python packages
- vulnerable npm packages
- compromised transitive dependency
- malicious package replacement
- unsafe build action
- leaked package token

## Controls

- lockfiles
- reviewed dependency updates
- vulnerability scanning
- source provenance where practical
- minimal CI permissions
- pinned CI actions/versions
- no untrusted install scripts where avoidable

## Acceptance Criteria

- dependencies are locked,
- vulnerabilities are scanned,
- CI permissions are minimal,
- dependency changes are reviewable.
