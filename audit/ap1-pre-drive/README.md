# openpilot AP1 pre-drive audit

Date: 2026-12-17. Read-only audit; nothing in either repo was changed.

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
11. **Autopark latch.** Panda assumes Autopark at startup until DAS_control says otherwise (`tesla_legacy.h` 362) and blocks all openpilot TX while latched. DAS_accState values 5/6/7/11 untested on a real car (commit b685f82). Check openpilot can engage after a fresh boot and stock Autopark/Summon still work plugged in.
12. **vehicle_moving** comes from cruise state != STANDSTILL, not wheel speed (`tesla_legacy.h` 114). Same as upstream modern Tesla.
13. **Steering override** disengages at handsOnLevel >= 3 (`tesla_legacy.h` 81), same as upstream. Confirm a firm override disengages.
14. **Multiple pandas.** Extra pandas get SILENT (`openpilot/selfdrive/pandad/panda_safety.cc`); internal sorts first; unsupported pandas skip flash and health checks (`openpilot/selfdrive/pandad/pandad.py`). HW1 needs only the internal panda; leave any external panda unplugged.
15. **Radar.** HW1 Bosch radar parser 10 Hz, 10 s startup grace; radarUnavailable stays false so a missing radar faults as a CAN error (fail-safe) (`radar_interface.py`, `interface.py`).

## Checked and OK

- Every signal the panda reads matches the DBC bit layout (`opendbc/dbc/tesla_can.dbc`): EPAS 0x370 handsOnLevel/eacStatus/eacErrorCode/angle, ESP_B 0x155 speed, BrakeMessage 0x20a driverBrakeStatus (2 = APPLIED), DI_state 0x368 4-bit cruiseState, DI_torque1 0x108 pedalPos, STW_ACTN_RQ DN_1ST 32 / DN_2ND 8, GTW_status driveRailReq and counter, DAS_control fields. [Certain]
- In OFF and FACTORY modes the panda refuses every openpilot message and forwards camera steering and DAS_control untouched (`tesla_legacy.h` 199–205, 311–318). [Certain from code]
- openpilot cannot send an AEB event; accel limited to +2.0 / -3.48 m/s^2; set speed <= 145 kph; jerk bounded (`tesla_legacy.h` 237–296). [Certain]
- Driver monitoring and controls code untouched versus openpilot 1.0 (5df3948). [Certain]
- No debug bypasses or disabled safety checks in the fork's own diffs, apart from item 5. [Likely; keyword scan plus reading the safety diff]

## Pre-drive procedure

1. Parked, ignition on: car recognized as TESLA_MODEL_S_HW1, no Dashcam Mode, safety model teslaLegacy param 8, no alerts. Speed control toggle OFF.
2. Record the route with raw CAN for every step below.
3. Baseline: stock TACC, stock Autosteer and FCW/AEB status the same unplugged and plugged (comma in OFF). Compare DI_aebState passively; never provoke AEB.
4. Empty lot, walking speed, spotter if possible: single pull = TACC only; cancel. Double pull = Tesla Autosteer only; cancel. Double stalk-down = openpilot after ~1.5 s.
5. openpilot engaged at low speed: brake pedal, firm wheel override, stalk cancel, and gas (expect override) each hand control back at once.
6. Watch for EPAS errors or "Autosteer unavailable" at the moment of engagement (item 4).
7. Hands on wheel, foot over brake. Only then a quiet road at low speed. No highway until items 2 and 5 are settled.
8. Save the route right after.

## How to verify this audit

- `git -C opendbc_repo diff 66b4002 164418b -- opendbc/safety opendbc/car/tesla` shows every fork change reviewed.
- `git diff 5df3948 6ccc6ab -- . ':!opendbc_repo'` shows openpilot-side changes.
- Build check used: `gcc -fPIC -Wall -Wextra -Werror -nostdlib -fno-builtin -std=gnu11 -Wfatal-errors -Wno-pointer-to-int-cast -O0 -fsingle-precision-constant [-DALLOW_DEBUG] -I <opendbc root> -c opendbc/safety/tests/libsafety/safety.c`.

## Not done

Safety unit tests, process replay and MISRA/cppcheck not run. xnor-tech/panda firmware build not inspected.
