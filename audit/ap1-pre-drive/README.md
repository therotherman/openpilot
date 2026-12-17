# openpilot AP1 pre-drive audit

> **Revised 2026-12-17 (rev 2).** Robot rejected rev 1 for three reasons, and all three were right. Rev 1 named the wrong way to stop, it told the driver to test Autopark/Summon and wheel override, and it left out gates. This revision fixes those and follows the gates in `AP1_AUDIT_FINDINGS.md` (branch `ap1-audit-findings` @ `db0b9a55`).
>
> **The stop method is the brake pedal or cancelling cruise on the stalk, at once.** Gas does not hand control back: the "Disengage on accelerator" toggle defaults to off (`common/params_keys.h:35`), so openpilot keeps steering while you press the gas. A light hold on the wheel does not pause steering (`controlsd.py:100-101`, `carcontroller.py:49`: steering stops only at handsOnLevel 3). A firm override is not a reliable immediate exit either. If cruise is running and the car is not steering, brake or cancel cruise immediately. Do not wait to see whether it sorts itself out.

## Go/no-go tonight

- **Parked logging only.** Sunset in Salem was 4:31 PM, so any test after that is in the dark.
- **NO-GO tonight:** steering-only driving, rolling capture without parked evidence, longitudinal/Autospeed, Autopark, Summon, cardboard AEB, a wheel-hold test, gas-override tests, and Model X steering.
- Steering-only waits for a dry daylight session with every gate below passed.

## Gates, in order (each must pass before the next)

1. **Harness and build.** Harness continuity checked; install and on-device build finished on steady power; panda flashed from this build.
2. **Safety mode and relay.** pandaStates shows safetyModel teslaLegacy (39), safetyParam with the HW1 flag and no longitudinal flag; no relay malfunction and no rx-check faults while parked. A relay fault means stop and unplug.
3. **Fingerprint.** Car recognized as TESLA_MODEL_S_HW1, not dashcam or mock; canValid true; seatbelt, brake, gear and EAC values sane while parked.
4. **Longitudinal off.** `AlphaLongitudinalEnabled` is off **and** CarParams `openpilotLongitudinalControl` is False after the car is recognized. The Developer toggle can show from an old CarParams, so check the param itself.
5. **CAN census with lengths.** Parked, log every message on buses 0, 1 and 2. Lengths must be exact: 0x045, 0x108, 0x155, 0x20a, 0x368, 0x370, 0x2b9 = 8 bytes; 0x488 = 4 bytes. Note which bus 0x348 arrives on and whether its counter steps cleanly. Any length mismatch blocks rolling tests.
6. **Full rlogs.** Route recording on, raw CAN kept, for every step.
7. **Daylight, dry, empty.** Not met tonight.
8. **Rolling factory capture (daylight only).** Low speed, single pull: watch EPAS eacStatus and eacErrorCode across the 1.5 s 0x488 source switch. Then double pull. Capture how long the type-1 frame takes to appear. Brake and stalk cancel must turn cruise off.
9. **Calibration.** Needs a straight drive above 15 mph (`calibrationd.py:24`), in daylight. If it already shows calibrated before that drive, treat it as a fault.
10. **Only then, steering-only.** Hands on, foot over the brake. Double stalk-down; brake or cancel at once if it does not steer.

## Driver rules during any engagement

- **Double stalk-down arms openpilot for 10 s** (`values.py:217`). Nothing disarms it, including brake or other stalk moves. Any pull in those 10 s goes to openpilot.
- **For 1.5 s after a pull, neither system steers** while the panda decides. Keep hands on.
- **No stalk speed adjustments within about 2 s of engaging.** Two speed-downs inside the window count as a double-down.
- **If anything restarts, goes blank or stops steering while cruise is on, brake or cancel cruise now.**
- **Engage only once openpilot can engage** (calibrated, no alerts). If openpilot refuses at the moment it takes over, it cancels Tesla cruise every loop and does not retry.

Rev 1 text follows, with its wrong items corrected in place.

**Scope:** therotherman/openpilot, branch `ap1-autospeed-1.0` @ 6ccc6ab, with its opendbc submodule therotherman/opendbc @ 164418b (the submodule pin matches that branch's HEAD) [Certain]. Panda submodule xnor-tech/panda @ a797998 was not inspected.

**Headline:** almost all of the AP1 safety code (the new panda mode `opendbc/safety/modes/tesla_legacy.h`, 444 lines, plus carstate/carcontroller) was written on 2026-12-16. Its own commit messages and AP1.md call the stalk logic, the EPAS frame-source switch, the Autopark latch and speed control untested on a real car or capture-unproven [Certain]. Treat the first session as a parking-lot test, not a road drive.

**Tests:** the panda safety C code compiles clean with gcc `-Werror` in debug (`-DALLOW_DEBUG`) and release builds [Certain]. The safety unit tests were **not** run in this audit (pycapnp missing in the audit environment).

Line numbers below refer to opendbc @ 164418b unless a file path says otherwise.

## Must-check before driving (blockers)

1. **Keep "openpilot Speed Control (Experimental)" OFF.** A source branch is not a release build, so the toggle is live, and the panda honors the longitudinal flag in ALLOW_DEBUG builds. With it on, openpilot replaces the stock DAS_control and the first AEB frame may be dropped. See `tesla_legacy.h` 320–332 (fwd hook), 352–360 (init), `opendbc/car/tesla/interface.py` `_get_params_sx`. AP1.md itself calls this a NO-GO. [Certain]
2. **Run the safety unit tests** after `./setup.sh`: `pytest opendbc/safety/tests/test_tesla_hw1.py opendbc/safety/tests/test_tesla_hw23.py opendbc/safety/tests/test_tesla.py`. All must pass. [Certain they were not run in this audit]
3. **Driver-selection state machine (who steers).** Panda: `tesla_legacy.h` 10–48, 52–68, 116–126, 157–166. Python mirror: `opendbc/car/tesla/carstate.py` 60–102. The panda times windows in microseconds from CAN arrival; Python counts 100 Hz frames (`values.py` 215–217). Near the edges (double-down near 1.0 s, decision window 1.5 s, or a laggy card loop) the two can disagree [Likely]. Python comma / panda factory gives Controls Mismatch (safe direction). Python factory / panda comma means openpilot sends nothing **and** the panda blocks the camera's 0x488, so nothing steers while the car may still show Autosteer [Likely]. Check in the lot: single pull = TACC only, double pull = Tesla Autosteer, double stalk-down = openpilot. Compare the carlog line "tesla hw1 driver mode" with what the car does.
4. **EPAS frame-source switch at engagement.** When cruise engages, the panda stops forwarding the camera's DAS_steeringControl (0x488) and openpilot's frames take over with their own counter `(frame//2)%16` and an id-sum checksum (`teslacan_legacy.py`, `carcontroller.py`; `tesla_legacy.h` 22, 311–318). A counter jump may make EPAS fault or ignore commands; code comments say capture-unproven [Guessing on EPAS behavior]. Engage slowly in the lot and watch for EPAS eacErrorCode or "Autosteer unavailable".
5. **No CAN integrity checks on received messages.** Every HW1 rx check sets `ignore_checksum` and `ignore_counter` (`tesla_legacy.h` 407–416), so only message rate is checked. A frozen or repeated frame with a stale brake, gas or cruise value would not be caught [Certain the checks are off]. Upstream's modern Tesla mode checks both. Not a lot-test blocker; a road blocker until decided.
6. **Panda firmware matches this opendbc.** `SAFETY_TESLA_LEGACY` (39) exists only in this fork (`declarations.h`). Confirm pandaStates shows safetyModel teslaLegacy and safetyParam 8 (HW1, no longitudinal). If it shows silent/elm327, or a panda or Controls Mismatch alert appears, stop. [Likely the panda build picks up opendbc_repo; not verified]
7. **Rx-check rates partly unproven** (`tesla_legacy.h` 407–416): 0x045 stalk at 10 Hz ("rate unproven"), 0x370 at 25 Hz, 0x108 at 100 Hz, 0x2b9 at 25 Hz, 0x488 at 50 Hz. A wrong rate fails the rx check, so openpilot can't engage (safe, but ends the test). Verify in cabana on a recorded route.

## Should-check

8. **Steer ratio mismatch.** Panda safety uses 15.0 (`tesla_legacy.h` 177–183); Python's Model S HW1 uses a learned 14.0 (`values.py` 93). If the real ratio is about 14, the panda underestimates road-wheel angle, so its lateral accel/jerk cap is about 7% looser than nominal [Likely]. Python stays inside it. Consider a per-model ratio in safety.
9. **Cruise cancel injection.** Without speed control, openpilot sends a DAS_control cancel with stock counter + 1 while the stock frame is still forwarded (`tesla_legacy.h` 377–380, `check_relay = false`; `carcontroller.py` cancel branch). Same approach as upstream modern Tesla, unproven on the AP1 drive inverter [Likely]. Check cancel works with no cruise/DI fault.
10. **Ignition** from GTW_status 0x348 on bus 0 or 1, counter check only, no checksum (`ignition.h`). Low risk; confirm ignition follows the car [Certain no checksum].
11. **Autopark latch.** Panda assumes Autopark at startup until DAS_control says otherwise (`tesla_legacy.h` 362) and blocks all openpilot TX while latched. DAS_accState values 5/6/7/11 untested on a real car (commit b685f82). Check openpilot can engage after a fresh boot. **Do not test Autopark or Summon this session.**
12. **vehicle_moving** comes from cruise state != STANDSTILL, not wheel speed (`tesla_legacy.h` 114). Same as upstream modern Tesla.
13. **Steering override** stops openpilot steering only at handsOnLevel 3 (`carcontroller.py:49`); a lighter hold does not pause it. **Do not test wheel override.** The stop method is brake or stalk cancel.
14. **Multiple pandas.** Extra pandas get SILENT (`openpilot/selfdrive/pandad/panda_safety.cc`); internal sorts first; unsupported pandas skip flash and health checks (`openpilot/selfdrive/pandad/pandad.py`). HW1 needs only the internal panda; leave any external panda unplugged.
15. **Radar.** HW1 Bosch radar parser 10 Hz, 10 s startup grace; radarUnavailable stays false so a missing radar faults as a CAN error (fail-safe) (`radar_interface.py`, `interface.py`).

## Checked and OK

- Every signal the panda reads matches the DBC bit layout (`opendbc/dbc/tesla_can.dbc`): EPAS 0x370 handsOnLevel/eacStatus/eacErrorCode/angle, ESP_B 0x155 speed, BrakeMessage 0x20a driverBrakeStatus (2 = APPLIED), DI_state 0x368 4-bit cruiseState, DI_torque1 0x108 pedalPos, STW_ACTN_RQ DN_1ST 32 / DN_2ND 8, GTW_status driveRailReq and counter, DAS_control fields. [Certain]
- In OFF and FACTORY modes the panda refuses every openpilot message and forwards camera steering and DAS_control untouched (`tesla_legacy.h` 199–205, 311–318). [Certain from code]
- openpilot cannot send an AEB event; accel limited to +2.0 / -3.48 m/s^2; set speed <= 145 kph; jerk bounded (`tesla_legacy.h` 237–296). [Certain]
- Driver monitoring and controls code untouched versus openpilot 1.0 (5df3948). [Certain]
- No debug bypasses or disabled safety checks in the fork's own diffs, apart from item 5. [Likely; keyword scan plus reading the safety diff]

## Pre-drive procedure

Replaced by the gates and driver rules at the top of this file. Rev 1 step 5 (brake, firm wheel override, stalk cancel and gas each hand control back at once) was wrong and must not be used: only the brake pedal and stalk cancel are exits.

## How to verify this audit

- `git -C opendbc_repo diff 66b4002 164418b -- opendbc/safety opendbc/car/tesla` shows every fork change reviewed.
- `git diff 5df3948 6ccc6ab -- . ':!opendbc_repo'` shows openpilot-side changes.
- Build check used: `gcc -fPIC -Wall -Wextra -Werror -nostdlib -fno-builtin -std=gnu11 -Wfatal-errors -Wno-pointer-to-int-cast -O0 -fsingle-precision-constant [-DALLOW_DEBUG] -I <opendbc root> -c opendbc/safety/tests/libsafety/safety.c`.

## Not done

Safety unit tests, process replay and MISRA/cppcheck not run in rev 1 or rev 2. Robot reports HW1 safety 61 OK / 4 skipped, full safety 4,277 OK / 432 skipped, Tesla Python 26 OK. Claude has not reproduced those counts, because pycapnp is not installed on Claude's machine. xnor-tech/panda firmware build not inspected.
