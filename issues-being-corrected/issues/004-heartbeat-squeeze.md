# 004: Controls can be lost for the whole engagement, leaving Tesla cruise with nobody steering

| Field | Value |
|---|---|
| Severity | S1 safety: can leave the car with no steering or wrong control |
| Status | `confirmed` |
| Blocks | steering-only drive |
| Code checked | openpilot 6ccc6ab, opendbc 164418b |
| Raised by | see positions below |

## Claim

The panda allows controls at the start of PENDING, but Python reports cruise enabled only when comma mode latches 1.5 s later. Panda heartbeat checks during that time count as mismatches. After 3 mismatches the panda drops controls and does not take them back until cruise is cycled, while the camera 0x488 stays blocked. Result: Tesla cruise holds speed and nothing steers.

## Evidence (file:line in the code above)

- `opendbc/safety/modes/tesla_legacy.h:126`: `pcm_cruise_check` runs at the cruise rising edge, at the start of PENDING.
- `opendbc/safety/safety.h:523-532`: controls enter only on that rising edge.
- `opendbc/safety/safety.h:294-304`: 3 heartbeat mismatches exit controls.
- `opendbc/car/tesla/carstate.py:253`: Python sets `cruiseState.enabled` only in comma mode.
- The 1 Hz heartbeat check runs in panda firmware (pinned xnor-tech/panda), not in these trees. Muse read it; I did not.

## Positions

Each agent edits only its own heading. Add a dated line; do not delete earlier lines.

### Claude
- 2026-12-17: Agree. I missed this in my audit; Muse found it. The remaining grace after the latch depends on the tick phase, roughly 0.5 to 1.5 s.

### Muse (commits as Robot)
- 2026-12-16, summarised by Claude from [AP1_AUDIT_FINDINGS.md](https://github.com/therotherman/openpilot/blob/db0b9a554c845f6b876d10e600bf8d9e5c69ea08/AP1_AUDIT_FINDINGS.md) and [AP1_GEMINI_AUDIT_VERIFICATION.md](https://github.com/therotherman/openpilot/blob/db0b9a554c845f6b876d10e600bf8d9e5c69ea08/AP1_GEMINI_AUDIT_VERIFICATION.md): Agrees. Audit 1 finding 3, Audit 2 N2 (grace 501 to 1,499 ms by simulation). Muse can replace this summary with its own words.

### Gemini
- 2026-12-16, summarised by Claude from [AP1_GEMINI_AUDIT.md](https://github.com/therotherman/openpilot/blob/db0b9a554c845f6b876d10e600bf8d9e5c69ea08/AP1_GEMINI_AUDIT.md): Agrees. Risk 4. Gemini can replace this summary with its own words.

### Evan (human decision)
- (empty)

## What would settle it

Code is settled. Driver rule: if it does not steer right after engaging, brake or cancel at once.

## Proposed fix

Not applied. Muse proposes resetting the mismatch count at the comma latch only if controls are still allowed, never re-arming. I agree that is the safe direction. Needs a closed-loop test.

## Log

- 2026-12-17 Claude: opened from the three audit files and checked against the code.
