# README Wi-Fi checkpoint review

- Date: 2026-11-26
- Scope: unstaged Wi-Fi status correction in `README.md` only.
- Verdict: **APPROVED**

## Review

The revised summary is consistent with the `network` area in `porting.toml`. The `pc4` device
record shows the PCIe link came up, and the `in28` finding records the subsequent QCA6390
ath11k claim and `qca6390 hw2.0` identification. These are distinct checkpoints; neither says
Wi-Fi is operational. The record describes `in32` stopping after the BHI doorbell while polling
`BHI_STATUS`, and its SMMU finding calls TRANSLATE a likely cause while explicitly saying the
device observation does not prove causation. The current BYPASS implementation and its
readbacks have not been measured on the tablet. The area remains `planned`, and scan,
association and traffic remain unverified. The README preserves these boundaries and replaces
the stale claim that PCIe step 10 still kills the machine.

Relevant sources inspected:

- `docs/evidence/2026-11-08-pc4-link-up.md` — link-up reading and explicit boundary: no Wi-Fi
  result.
- `porting.toml`, `network` findings — `in28` QCA6390 identification, `in32` MHI checkpoint,
  and the unmeasured SMMU BYPASS correction.
- `porting.toml`, `network` next action and evidence — status remains planned; no MHI boot
  result is attributed to CI.

## Traceability note

The `in32` account is recorded in the network findings and source comments, but this checkout
contains no separate saved `in32` console capture or structured evidence entry. The README
faithfully summarizes the recorded finding; retaining a capture or hash in the network record
would make that device observation independently auditable. This does not block this
documentation-only correction.

No tests or builds were run, as requested.
