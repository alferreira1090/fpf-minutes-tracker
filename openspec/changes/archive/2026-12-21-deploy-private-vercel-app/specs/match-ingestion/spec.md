## ADDED Requirements

### Requirement: Hosted report uploads
The hosted upload view SHALL let the owner select up to 50 reports at once and accept files up to 5 MiB each, retaining the chosen competition label and one outcome per file. A file exceeding the supported size, or an interrupted transfer, SHALL NOT prevent valid reports in the same selection from being imported. Partial transfers SHALL NOT create matches and SHALL expire if left unfinished.

#### Scenario: Upload exceeds a single request's capacity
- **WHEN** the owner submits valid reports whose combined size exceeds the host's per-request limit, including a valid report of 5 MiB
- **THEN** each supported report is processed and reported independently without the batch being rejected for its total size

#### Scenario: One file is too large or fails to transfer
- **WHEN** one selected file exceeds 5 MiB or its transfer fails while other selected reports are valid
- **THEN** that file has a clear outcome and can be selected again, and the other files can still be imported

### Requirement: Hosted match and source persistence
The hosted app SHALL keep match facts, identity audit records and original report bytes available across requests, function instances and redeployments. A successful import or update SHALL commit complete match and participation facts, with no duplicate match on re-upload. Reports awaiting a side selection SHALL be available to complete that selection across requests. Stored sources SHALL be private and used as data only.

#### Scenario: Confirm the club side after a new instance starts
- **WHEN** a report needs side confirmation and the next request reaches a new instance
- **THEN** the owner can confirm the side without re-uploading the report

#### Scenario: Correct or clear a duration after redeployment
- **WHEN** the owner corrects or clears an existing match duration after redeployment
- **THEN** the original report is available and the match and player statistics are recomputed without losing their source traceability

#### Scenario: Re-upload replaces hosted facts
- **WHEN** the owner re-uploads an existing match, including overlapping requests for the same match
- **THEN** there is one match with one complete set of participation and identity audit records and any existing duration correction remains in effect
