# Legal Permissions & Confidentiality

## Default

Legal & Compliance records are private/restricted by default according to workspace membership.

## Candidate Permissions

```text
legal.read
legal.manage

matter.read
matter.create
matter.update
matter.close

notice.read
notice.create
notice.update

filing.read
filing.create
filing.update
filing.mark_filed

compliance.read
compliance.create
compliance.update
compliance.complete

contract.read
contract.create
contract.update
contract.approve

evidence.read
evidence.create
evidence.update
evidence.download

legal_document.read
legal_document.upload
legal_document.download
legal_document.share

legal_report.read
legal_report.export
```

## Confidentiality Levels

Potential:

- Standard
- Confidential
- Privileged
- Highly Restricted

## Legal Privilege

Where users classify material as privileged, the system should preserve that classification and restrict access accordingly.

PracWorkOS does not independently determine whether legal privilege applies.

## Acceptance Criteria

- role/scope permissions are supported,
- document/matter confidentiality is supported,
- privileged classification is user-controlled,
- backend enforcement is mandatory.
