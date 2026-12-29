# FrontierScope | Living project handoff

Updated 2026-12-29. Start here before changing code. This document on main tracks work across branches and private release packages. The README and CODEX_HANDOFF on a particular branch describe that branch only.

## Where to resume

### 2026-12-29 — Desktop 0.17 diagnostics preview

Private FrontierScope-0.17.zip builds on the private desktop 0.16 package. Start with START_HERE.md there. Preserve newer local work. No public source or installer update. Physical connection remains read-only. No laptop installation or physical truck test in this environment.

- Active Tests compares the 13 existing previews to routine metadata and historical or imported probe evidence. Linux can exercise seven modeled exchanges against an app-owned virtual serial ECU, with reply checks, cancel and release. The other six remain visual previews. History records simulation results and ED reports with existing autosave preferences.
- P1776 mode on identified 4S021 ED uses D0 hints and live register checks for R20, R31 and R56–58, plus warm stationary comparison of R20.2. An unavailable byte stays absent. CUID and bit interpretations are provisional. No forced lockup. Inspect hits, rejects and raw state transitions on actual hardware before drawing conclusions.
- Tests passed on Linux offscreen, 170 baseline and 177 after changes. Additional GUI check confirmed virtual serial cancellation, closed port, report reload and preview gating. Layout checked at 1320×740. Windows and physical test behavior unverified.
- Next work requires verifiable evidence of command values, timing, independent physical feedback, automatic release and connection loss behavior for each actuator. No PCAP echo by itself is authorization to enable a physical command.

### 2026-12-29 — Bidirectional coverage and P1776 evidence, mobile 0.3.7 (11)

Reviewed CONSULT III+ 81.11.00 DDL1 ExternalFiles, English resources and EV records offline. Compared with the [2000 Frontier KA manual](https://www.nicoclub.com/service-manual?fsm_download=Frontier%2F2000.0+KA%2Fec.pdf) EC-59, EC-64, EC-65 and EC-416. No vendor code executed, no actuator tests, vehicle writes, app changes or APK release. These are reference identifiers, not verified wire requests. Keep live operation read-only pending separate development and validation.

#### Active Test inventory

Cross-check for variant 536. PS means a parameter support condition, not an instruction to send. AC/WS identifiers are software routine families. Suffixes and prerequisites vary by ECU. Check the exact service and its conditions before assigning any meaning to an ACK. No positive identification of variant 536 for this vehicle yet.

| EC-64 function | Routine | PS evidence (hex) |
|---|---|---|
| Injection quantity | AC001 | 81 |
| Idle air opening | AC005 | 84 or 85 |
| Simulated coolant input | AC011 | 80 |
| Spark retard | AC002 | 82 |
| Cylinder contribution | AC007 | 88 plus idle control prerequisite |
| Fuel pump relay | AC013 | 89 |
| EGR solenoid | AC014 | 8D or AD |
| Reset mixture adaptation | WS010 | 8B, state changing |
| EVAP purge duty | AC025 | 98 |
| Simulated tank temperature | AC026 | 99 |
| EVAP vent | AC027 | 9A |
| Vacuum cut bypass | AC029 | 9C |
| MAP/barometric selector | AC031 | A2 |

EC-59 also lists throttle setting assistance, base ignition timing, idle air adjustment, fuel pressure release and EVAP sealing. Do not count those as five further independent actuators. DDL1 separates PS support checks, MI monitor checks and parameter execution. Preserve unknown historical 8C/8D hardware results. Inspect availability offline before considering any live testing.

#### P1776 findings

- EV_536 DF6808 (0x5D) and DF6640 (0x1776) share dictionary 4962. Comparator DF6809 (0x94) and DF6641 (0x1775) use 4324. Strong support for the observed 5D and P1776 association. Preserve the second D1 byte separately. No universal nibble decoder inferred.
- DC039 (label 8404) is a P1776 work-support monitor. No forced TCC or OD actuation found in the three examined engine menus. DDL1 TCC_Clear_DTC refers to fault clearing, unrelated to converter control.
- DC039 requires IDR byte 19 bit 0 clear. Under the working zero-based D0 interpretation the historical sample meets this condition. It checks TCCFNCTN E/R/T via MI56/57/58 respectively, serialized bit position 3 in each (candidate mask 10 hex). Candidate roles are completion, verdict and test conditions. Verify polarity and freshness before interpreting. Never treat incomplete as passed. These are diagnostic flags, not slip or clutch position. Check these addresses with ordinary read-only MI discovery. Preserve R20.2 as a separate command status.
- Additional leads shared by 493/536 supersede generic hints. R29 purge duty (raw or half scale by IDR byte 2 bit 4), R2A tank fuel temperature (raw minus 50), R3A EVAP pressure sensor voltage (raw times 0.02), R33+34 base fuel schedule, R38+39 airflow. Validate companions, byte order and scale before decoding. Inspect the 0.3.7 group planner for missing companions. Do not present R33 alone as confirmed load.

### 2026-12-29 — Mobile 0.3.7 and field evidence reconciliation

Public v0.3.7 (11) lists the APK, latest.json and checksums. Private main now defines a fixed 27-byte candidate union, up to 20 per group, with paired-byte planning and discovery snapshots. This supersedes the 0.3.6 19-byte default finding below. Verify actual negotiated groups and exported channel union on device. RecordingService still adds R20/R31 via Targets (4S021) only. Run that preset first for the TCC lead. All Supported alone cannot settle it.

The earlier 0.3.5 complete export passed its internal checksums. ED stayed active across a failed ELM initialization and automatic retry. The retry obtained ISO 9141-2 with all 17 advertised channels represented across CSV and extended data. Neither startup order nor backgrounding is established as the cause. The attached fault report predates the drive. No additional build, installation or hardware test in this review.

### 2026-12-29 — TCC command evidence from CONSULT III+ 81.11.00

Static analysis only. No installer execution, truck test or release. The supplied package independently supports the earlier ECUTalk lead. Prioritize ED R20.2 (mask 04) for TCC SOL/V. Do not substitute EA 11, ED 1E or ED 1F. The 0.3.6 source reviewed below uses Targets (4S021) for the conditional survey. All Supported omits R20. The earlier 16-byte CSV cannot test it.

- Matched the English DDriver dictionary via ExternalFiles monitor label references to DDL1 ODX variants in BinData.7z. Variant 493 ET5359, 494 ET5619 and 536 ET5881 each require MI20 and CUID12B21. Their serialized bit position 5 is consistent with mask 04 using MSB-first positions, cross-checked against A/C and fuel pump relay positions 0 and 1 (1E.7 and 1E.6). Confirm on hardware. CUID is an availability condition, not live state. Never equate ET numbers directly to dictionary IDs.
- Variant 493 also associates OD CANCEL S/V with MI20 and CUID12B11 (candidate R20.1), and TCC SWITCH with MI31 and CUID9B21 (candidate R31.2). Vehicle applicability unconfirmed. No literal 4S021 match established. Existing D0 evidence favors the command only.
- Next test: inspect D0 and the target survey, then collect real R20 frames at warm idle, steady 2,000 RPM and return to idle. Check for repeatable ON/OFF/ON per 2000 KA EC-416, compare polarity and log any rejection separately. Show unavailable if absent. Only promote a verified command mapping with supporting evidence. Command does not prove mechanical lockup. Preserve read-only operation.
- MCD3 has PassThru and DDL1 references. This does not prove third-party J2534 legacy transport capability.

### 2026-12-29 — Android discovery correction, supersedes earlier build targets

Reviewed private Android main b11bbc6, version 0.3.6 (10). Preserve newer local work. Check current tags and OTA metadata before choosing the next unused version. This checkpoint is a source review and project update only. No build, publication or new truck test.

**Priority: connect the existing catalog to live recording and exports.** Do not ask for more manual switch trials until the existing data and references have been evaluated.

- RegisterCatalog.kt already has 24 historical ED start addresses, 16 prior negative results and 81 untested entries through 0x78. The 40 factory monitor rows are a separate inventory. Source counts are 9 shown, 3 correlated, 12 candidates, 1 scale check and 15 unmapped. Do not display 25 as verified.
- Models.kt still gives ALL_VALIDATED 19 byte addresses. RecordingService.kt starts with the selected group plus optional target survey bytes. Rotation cannot add unrequested channels. The six absent starts are 04, 09, 0C, 14, 16 and 17. The extra 01 is the second RPM byte. With 05 and 15 as additional companions, the full candidate union is 27 bytes, subject to individual validation. Preserve EXTENDED_19 as a fixed preset.
- MainViewModel initializes the historical catalog and SessionStore builds export data from a fresh seed. Wire the existing read-only discovery runner to explicit parked controls, persist actual results by profile and controller, and freeze the session snapshot at capture time. Export that snapshot even if another survey runs before export. Keep historical, newly probed, stable and observed-in-session counts distinct. Keep replay isolated.
- Build All Supported from applicable validated results. Group 00/01, 04/05 and 14/15 atomically across negotiation, fallback and rotation. ConsultRotation currently chunks non-reference bytes individually. Match the initial plan to the actual first stream. Validate each subsequent group and report missing channels with reasons. Keep 20 as the documented live payload ceiling pending evidence. The 64-byte parser bound is unrelated to verified streaming capacity.

#### Reference and validation order

1. Compare the existing EC-61/62 matrix with the [generic Nissan register tables](https://www.plmsdevelopments.com/images_ms/Generic_Nissan_ECU_Sensor_or_Data_register_table_Ver_2.pdf) and [CONSULT protocol section 3.5](https://clara.nz/docs/cars/Nissan/Consult%20%28Diagnostics%20Interface%29/Consult-Protocol-specification-issue-7.pdf). Record source, module, formula, polarity and confidence per field. Preserve conflicting evidence. Do not infer boost or active engine mounts from generic 29/2A labels. Check 3A/4A pairing before decoding.
2. Reuse existing synchronized ED and OBD data to check RPM, speed, coolant, intake temperature, load, airflow and fuel correction where scales are supported. Compare marked transitions for 13.0–4 and 1E.6–7 where evidence exists. Keep generic EA 08.0 (O/D), 0C (gear) and 11 (TCC duty) separate from ED. EA accessibility remains unresolved. Never derive lockup from an RPM drop alone.
3. Keep D1 raw 5D 05 and OBD P1776 as a candidate association. Verify the model-year table and encoding independently before merging faults. No clears, writes or actuator commands.

#### Acceptance before release

- Add synthetic tests covering the 19-byte preset, six missing starts, 27-byte all-accepted case, 20/19/16-byte capacities, rejected companion, disabled rotation, cancellation, persistence, replay isolation and export after a later survey. Check union of actual CSV channels against negotiated groups, timestamps, omissions and per-channel rates. Never fill absent samples with stale data.
- Run core tests and Android build. Report actual results separately from outstanding hardware checks. Preserve signing and anonymous OTA. Keep captures private. Update this handoff with the commit, remaining unmapped rows and any specific physical test still needed.

### 2026-12-29 — Next build, CONSULT faults and recording reliability

Verified private Android main declares 0.3.4 (versionCode 8). Start from that tree or newer work. Target 0.3.5 (9) if unused. These requirements supersede the earlier private-binary OTA plan. Preserve the documented anonymous updater using frontierscope-mobile-apk for signed APKs and public release metadata only. Keep Android source and CI private. No phone tokens, login or URL setup. No new build or field test performed for this checkpoint.

1. Faults tab — add 14-pin CONSULT engine only, existing 16-pin generic OBD-II only, and Combined. Each solo mode works without the other adapter. Lock against recording and overlapping scans. Run combined scans sequentially with bounded timeouts, independent outcomes, cancellation and cleanup. Preserve the successful result if the other fails.
2. Port desktop 0.16 consult.py codes() and describe() as an experimental read-only engine D1 operation. Reuse validated ED initialization, send D1, expect 2E, start F0, read one FF length payload frame (1–64 bytes) independently of monitor register count, then stop 30 and drain using existing cleanup even on failure. Preserve raw bytes and timing. Treat exact 55 00 as a provisional no-fault indicator limited to this D1 set. Show other complete pairs as raw code and counter bytes. Keep unknown, malformed, unsupported, incomplete and timed-out responses distinct from clean results. Hardware support on the target ECU remains unverified. No clearing, writes, active tests or additional module probes.
3. Compare verified equivalent codes only. Preserve source, module, status and timestamp. Keep unverified pairs separate. Never infer generic P-codes from byte appearance or claim a complete all-clear from partial coverage. Retain scan history, raw responses and redacted private export.
4. Preserve startup and lifecycle logs independently of byte traffic. Isolate reader failures, support per-adapter reconnects and mark gaps. Compare concurrent and staggered startup before changing defaults. Keep existing discovery defaults, marker timing and data formats. Provide one complete private session ZIP and investigate the ED 16-byte limit before changing it.
5. Test simulated D1 frames, timeout, rejection, malformed length, embedded delimiters, cleanup, mixed outcomes, contention, reconnect, export and long-running logging. Run existing regressions, lint and build. Verify migration, signer and OTA. Report parked hardware results separately from simulation. First field check is an ED-only scan, then OBD-only, then combined. Never induce a fault to validate a mapping.

### 2026-12-29 — Android diagnostic logging issue

A handset screenshot shows a dual-start VP11 0100 UNABLE TO CONNECT while ED produced data. A separate user-stopped session exported less than a second of diagnostic history despite running over a minute. It cannot establish the cause of the earlier error. RecordingService on private main exports the same 600-line buffer used for per-byte ED traffic. Preserve redacted startup, adapter replies, errors and lifecycle entries separately from the rolling byte trace. Test that they survive a full-rate ED stream, checkpoint and final export. Track each adapter independently and preserve healthy capture on peer failure. Startup order remains an unproven hypothesis.

### Historical private OTA proposal — superseded by 0.3.4

Requested design only. This supersedes earlier instructions to configure or host latest.json manually. Continue from private Mobile 0.3.2 (versionCode 6, reported commit b335a17) or newer work. Preserve diagnostics, recording, user settings, package ID and signing identity.

- Automate publishing from the private build workflow on an approved version tag. Run tests and lint, sign the upgrade APK, derive release metadata and SHA-256 from the final artifact, stage a draft, verify assets and publish a versioned stable GitHub Release only after all checks pass. Keep signing material out of Git, APKs and logs.
- Use a private GitHub release repository for binaries. Keep the public project limited to sanitized documentation for this work. Confirm the private destination and publishing access before release. Never fall back to public distribution. Keep Drive optional for backups.
- Ship the release source preconfigured. Use one-time authorization with revocable, read-only access or an authenticated backend. Never embed a shared GitHub token in the app. Keep publisher credentials separate. Handle expired access with a clear reconnect action.
- On launch and periodically when enabled, check for a newer stable Android release. Retain Check now and an automatic-check opt-out. Ignore drafts, prereleases, unrelated assets and equal or older versionCodes. Show version, release notes and Update. No URL entry, manual JSON maintenance or Drive downloads in routine use.
- Download on user action. Verify size, SHA-256, package ID, signing certificate and increased versionCode before opening the Android installer for user approval. Defer installation during recording or scanning. Keep the current app and data intact if any check fails.
- Plan a one-time private upgrade for existing manual-feed installs. Test that migration and then a second upgrade through GitHub Releases. Verify authentication failures, offline operation, interrupted downloads, corrupt artifacts, wrong signer, downgrade rejection and preservation of recordings, mappings and folder grants. Record actual device results separately from offline checks.

### 2026-12-29 — Android 0.3.2 built privately, delivery pending

Antigravity reports android-0.3.2 commit b335a17, versionCode 6, based on 0.3.1 with manual OTA retained. Preserve this source for future development. The latest private Drive package found during review was 0.3.1. The new artifacts, signer and tests have not been independently verified.

Reported changes include All Supported defaults, opt-in migration for existing selections, 17 advertised Mode 01 PIDs with extended JSONL beside desktop-compatible CSV, mixed-rate polling and channel statistics. ED is capped at 16 bytes and omits R29, R2A and R3A in the full group. The builder also reports stricter DTC parsing, adapter ownership locking and full saved scan history. Reported offline results are 39 tests passed including four capture regressions, lint with 10 warnings and zero errors.

The packaged 0.3.2 latest.json has a placeholder URL. Use the GitHub Releases plan above for the next build. Confirm upgrade from 0.3.1 and selection migration. Parked checks pending for ED at the cap, VP11 coverage and rates, extended export and reopen, scan contention, retained reports and screen-off recording.

### Earlier 0.3.2 discovery requirements

Original development baseline — FrontierScope Mobile 0.3.1 (versionCode 5) with opt-in verified manual OTA updates. Start from that private source or newer work retaining OTA. Do not rebase onto 0.2.1 or the separate 0.3.0 build. Preserve any work already in progress. Check which historical fault scanner issues remain before applying fixes.

2026-12-29 — Confirmed the 0.3.1 source archive and APK are present in private Drive. The release manifest versionCode is 5 and its SHA-256 matches the APK metadata. OTA installation has not been independently tested.

Release requirements — Keep the updater UI, user consent, update feed settings, package ID, signing identity, integrity checks and capture lockouts. Choose a versionCode higher than all existing builds. Generate latest.json from the final signed APK and verify its version, size, URL and checksum. Test an in-place upgrade from 0.3.1 preserving sessions, mappings, selections and folder grants. Verify same or older builds are rejected. Keep release material private.

Discovery scope — No AI integration, desktop changes or ECU writes in this task.

1. Default Live and discovery recording to All Supported for each enabled adapter. Keep display selection independent of recording. Resolve All dynamically on connection. Preserve explicit custom selections per vehicle and adapter across restart and upgrade. Migrate untouched defaults and offer one-tap reset to All. If legacy preferences are ambiguous, preserve them and offer the change once.
2. ELM Mode 01 — use advertised PID bitmaps. The desktop VP11 snapshot advertised 17 PIDs, 11 covered by the Android 0.2.1 continuous preset. Add coverage for 01, 03, 13, 14, 15 and 1C. Handle status flags, sensor presence, both oxygen sensor fields and unavailable values correctly. Capture static metadata at startup, refresh status periodically and poll changing data continuously. Show advertised, decoded, actively polled, static and unavailable counts. Preserve unknown identifiers without inventing values.
3. CONSULT ED — default to all validated readable registers for the selected ECU within verified frame limits. Respect rejection and preserve paired bytes and timing. If a single stream cannot fit, disclose omitted registers and offer tested groups. No blind address sweeps. Keep independent ED and ELM readers on one monotonic clock.
4. Use measured round-trip times to prioritize dynamic channels while guaranteeing slower signals get turns. One ELM request at a time. Show actual per-channel Hz, age and stale status. Preserve raw timing for alignment. A desktop observation of roughly 400 ms per request is a planning estimate. Test slow replies, timeouts, disconnects and starvation.
5. Provide per-channel checkboxes, All, Clear, focused presets and a persistent custom selection. Prevent empty recording starts. Show what will be recorded before starting and what the ECU accepts after connection.

Acceptance — test fresh install, upgrade, reconnect with changed capabilities, custom selection persistence, the 17-PID fixture, rejected registers, mixed-rate polling and session round-trip. Preserve existing CSV compatibility, marker timing, four private capture regressions and recording recovery. Run core tests, lint and debug build. Report hardware checks separately. Deliver private signed upgrade APK, source ZIP, hashes, changelog and test matrix. Update this checkpoint with verified results.

### Previous build review

2026-12-28 — Reviewed private Android 0.2.1 (versionCode 4), uploaded after experimental 0.3.0 (versionCode 3). Historical baseline only. The 0.3.1 release combines diagnostics and OTA. Both source ZIP hashes and Drive APK checksums match their manifests. The fixture verifier passed 15,617 groups. Builder reports 27 tests passed. Independent Gradle and handset checks remain pending.

Source review confirmed profile and simulation filtering, two-pass evidence scoring, ordered event/checkpoint writes, marker controls, zero-sample diagnostics and read-only Faults. Next fixes

- ObdDtc.parseDtcResponse treats bare 43 and truncated 43 01 as valid empty. Require a complete protocol-appropriate payload and validate CAN counts. Add regression tests for truncated, padded empty and mixed good/bad replies. Avoid false all-clear reports.
- Lock VP11 ownership both ways across connection startup, scan and recording. Verify scan-first, recording-first and simultaneous taps.
- FaultsScreen computes staleness only on entry or timestamp change. Refresh while visible and flag retained results after a failed rescan. Let users reopen and export full saved reports beyond the eight previews.
- Verify upgrade, parked scans, marker recovery, app switching and screen lock on device. Preserve private distribution.

## Prior review

2026-12-28 — Private Android 0.2.0 debug APK and source delivered. Checksums match the supplied manifest. Reviewed source and compared all 33 marker labels and state lists against the brief. Fixture verifier passed four captures (15,617 groups). Antigravity reports 22 tests passed. Independent Android build, upgrade, real vehicle capture and background continuity remain unverified.

## Android 0.2.1 handoff

Historical instructions for 0.2.1 only. Use the current baseline above for new work. Keep the desktop project unchanged. Preserve the package ID, signing identity, stored recordings, mappings, folder grants and CSV compatibility. Maintain read-only vehicle access.

Field update — The user reports that the VP11 communication error has not recurred. Switching apps was a possible coincidence. Background behavior remains unverified. Leave initialization, automatic protocol selection and timing unchanged unless new evidence warrants a change.

### Release priorities

1. Protect vehicle evidence. In MainViewModel.recomputeCrossSessionEvidence filter by vehicle profile and exclude simulation before discarding metadata. Keep demo analysis separate. In Analyzer.aggregateCrossSessionEvidence count all eligible trials, including misses before the first match. Exclude unavailable bits, duplicate trials and insufficient windows. Test every ordering of three clean matches and one eligible miss. All must produce the same counts and fail repeatability. Three clean independent matches should still qualify as a candidate. Test mixed simulation, duplicate imports and unrelated profiles.
2. Protect recordings. In RecordingService and SessionStore use one ordered writer per session for event revisions, undo, checkpoints and finalization. Capture tap time before queueing. Prevent stale writes and drain pending edits before export. Report write failures and distinguish saved locally, export pending, exported and failed. Always release resources. Exercise rapid mark/undo across a 10-second checkpoint, immediate stop, restart and reopen. Verify the exported history matches the local journal. Test storage failure and retry.
3. Finish live marker controls. Wire toggleMarkerHidden, moveMarkerOrder and saveCustomProfile into the UI. Preserve all 33 defaults and timestamped one-tap marking. Verify persistence after restart and keep retrospective edits distinguishable.
4. Improve diagnostics. Retain a redacted startup trace even with zero samples, including the 0100 result, stoppedReason, elapsed time and lifecycle transitions. Distinguish absent prompt, unusable response and transport disconnect. No speculative protocol changes. Document paired stop behavior on adapter loss and preserve partial data.

### Generic OBD-II trouble codes (requested for 0.2.1)

Add a Fault Codes screen for a parked, read-only scan using the 16-pin VP11 ELM adapter. Support ELM-only operation without a 14-pin cable or an active recording. Keep Nissan-specific CONSULT diagnostics separate. Do not imply full ABS, airbag or body module coverage.

- Show check-engine light status and reported stored code count (01 01), stored codes (03), pending codes (07) and permanent codes (0A) where available. Treat permanent codes as optional on this truck. Offer freeze-frame data (02) where supported, associating it with the reported triggering code.
- Display each raw code, status and verified offline generic description when known. Preserve manufacturer-specific and unknown codes without guessing. Retain responder identity when available.
- Distinguish a valid empty response from unsupported service, NO DATA, timeout, malformed reply and disconnect. Keep successful results when a different service fails. Timestamp each scan, mark stale results, store locally and allow redacted export through the configured folder.
- Reuse the existing ELM transport. If recording owns the adapter, disable scanning and explain why. Never interrupt capture or issue a reset on an active link. No clearing codes, Mode 04 or ECU writes.
- Add fixture tests for ISO 9141-2 and CAN framing, padding, multiple codes and responders, empty and failed replies, partial success and recording lockout. Verify on the parked truck when available and record outstanding checks.

### Acceptance and delivery

Run core tests with all four private captures (15,617 groups), lint and assembleDebug. Report failures, skips and warnings. Verify APK contents and signing continuity. Test an in-place upgrade, ED alone, VP11 alone, then dual recording while parked, including app switching during startup and streaming, screen lock and adapter loss. Label unperformed checks pending. Keep source, APK, signing material and vehicle data private. Deliver the APK, source ZIP, checksums, changelog and test matrix privately. Update this sanitized checkpoint with actual results.

## Earlier Android planning

2026-12-28 — Private FrontierScope-Mobile-0.2.0-Handoff.zip prepared for Antigravity. This is a brief, not a new build. Start with the private 0.1.0 Android source or newer work. Prioritize live one-tap categorized markers, editable profiles, durable undo, before/after evidence, unexplained bit changes and guided parked discovery. Distinguish absent ED data from zero changes in ELM-only use. Handset screenshot shows Live and ELM initialization through TX 0100. Android ECU replies and paired streaming still need validation. Verified source archive checksum and replay fixture integrity across 15,617 grouped samples. Keep signing material separate and preserve the existing package and signer.

## Android 0.1.0 baseline

2026-12-28 — Antigravity reports FrontierScope Mobile 0.1.0 debug built on its local android-discovery branch, commit 6132a7b. Source and APK remain outside this repository. Private backup confirmed for the debug APK, Android source archive, checksums and separately stored signing materials. Drive metadata showed all five items unshared and SHA-256 values for the APK, source and keystore matched the build report. No independent rebuild or handset test yet. This checkpoint summarizes the supplied report independently of Antigravity's unpushed main patch. Fetch current main before reconciling that patch.

Reported features include offline replay, bit edges, marker edits, mapping persistence, dual CSV export, foreground acquisition, FTDI ED and VP11 classic Bluetooth readers. Reported verification includes 15 core tests and one private regression across four captures (15,617 samples), debug assembly and lint with 0 errors and 12 warnings. No physical Android verification yet. Next verify signed APK installation, offline import and export on the S25 Ultra, then parked single-adapter sessions followed by paired capture, screen-off continuity and disconnect recovery. Keep private artifacts out of Git.

## Original Android brief

2026-12-28 — Next priority is Android discovery and mapping on Galaxy S25 Ultra. Private FrontierScope-Antigravity-Android.zip contains root START_HERE.md, AGENTS.md, HANDOFF.md, ANDROID.md, a desktop 0.16 reference tree, four private CSV fixtures, expected.json and verify.py. Extract outside Git. The 170 desktop tests passed again on Linux. Fixture checks matched desktop restore across 15,617 grouped samples. First milestone is offline import, timeline, markers and compatible export, then dedicated FTDI ED over USB host plus VP11 classic Bluetooth, independent and concurrent. Preserve timestamped local autosaves and configurable Documents exports. No Android branch, implementation or APK created by this handoff. Keep personal captures and the private release out of the public repo.

## Desktop checkpoint

2026-12-28 — Defrost follow-up supports the candidate A/C request and relay command mapping. R13.4 led R1E.7 by 0.22–0.29 s on all three edges. Both cycled with idle speed. One complete command cycle is insufficient to diagnose short cycling or verify mechanical clutch operation. Preserve these as inferred signals.


2026-12-28 — Private FrontierScope-0.16.zip adds storage.py and Save settings in Recordings and Dual Discovery. Documents is the shared default. Timestamped autosave is enabled by default, with rolling 10-second dual CSV checkpoints and final report/log, dashboard session CSV on completion, active checks and discovery marks. Existing replay database stays in place. Dual Values shows ED P/N input. Linux offscreen unittest suite passed 170 tests. Saved and reloaded the third dual capture offline with identical rows. Field validation of this build and Windows testing pending. The capture had only three OBD channels and no fuel trims. R13.4 followed by R1E.7 is consistent with A/C request and relay activity, pending repetition. Next capture all supported channels for trims and check closed loop. Unified dashboard and Mini-VCI ISO 9141-2 support remain open.

## 0.15.1 field validation

2026-12-28 — Confirmed simultaneous 14-pin ED and Bluetooth VP11 Mode 01 recording on the truck. Offline CSV review using dual.restore and field_check.paired found 3,169 ED frames and 118 OBD samples. Median paired RPM difference zero, maximum absolute difference 37.5 rpm. Two reported stationary P to D cycles with brake applied match repeated R13 bit 2 (mask 0x04) transitions. Strong P/N candidate, not proof of individual gears, brake or TCC. Follow-up controlled P–R–N–D–N–P test with three brake presses in Park strongly supports R13 bit 2 as P/N on this truck. High in Park and Neutral, low in Reverse and Drive. A brief low pulse returning to Park is consistent with passing Reverse. No distinct brake or individual gear signal identified in this selection. Second dual capture reviewed offline with dual.restore and field_check.paired. Next label the bit as P/N input in the display, preserve raw transitions, and avoid inferring specific gear, brake or safety interlock status. Keep recordings private.

## 0.15.1 checkpoint

2026-12-28 — Private FrontierScope-0.15.1.zip filters legacy /dev/ttyS slots from Dual Discovery and Adapter check. Use FRONTIERSCOPE_ALL_PORTS=1 for legacy UARTs. Adapter check now directs Linux Mini-VCI users to Dual Discovery. 34 targeted Linux offscreen tests passed across test_mvci, test_adapters, test_dual_gui and test_field, including simulated 32-slot inventory with one M-VCI. User screenshots confirm Linux port filtering and a successful FrontierScope 0.15.1 Mini-VCI USB handshake followed by clean adapter close with ED and ELM off. The wired ELM showed repeated USB disconnects. On the truck, Mini-VCI ISO 14230 fast init produced no valid 0100 response. The Bluetooth Veepeak VP11 via Linux RFCOMM confirmed ISO 9141-2 (A3) on the truck. Mode 01 advertised 17 PIDs and all 11 polled by the snapshot returned values. Next verify native library support for ISO 9141-2 and five-baud init before attempting Mini-VCI reads. Use the VP11 for repeat captures. Add fuel system status (03) to distinguish closed loop before interpreting trims. Keep raw samples private.

## 0.15 checkpoint

2026-12-28 — Private FrontierScope-0.15.zip builds on 0.14. Start with START_HERE.md. Dual Discovery / VCI adds Check ELM protocol, Save ELM JSON, Review JSON and a text Report for supported Mode 01 samples or paired ED/OBD differences. See field_check.py and test_field.py. Linux QT_QPA_PLATFORM=offscreen python -m unittest -v passed 165 tests. A separate simulated GUI check saved and reopened a mock ELM snapshot and reviewed the demo. No physical or Windows validation for 0.15. Next check the ELM alone, parked with ignition on and engine off. Keep reports private. Protocol 3 or 4 requires slow init outside the current native mode. Protocol 5 warrants a separate Mini-VCI trial after USB verification. Vehicle access remains unconfirmed.

## 0.14 checkpoint

2026-12-28 — Private FrontierScope-0.14.zip builds on the private 0.13 package. See START_HERE.md. Linux Mini-VCI support uses the user's existing libMVCI.so via its J2534 API in a separate process. Run bash start-zorin.sh --usb or choose Dual Discovery / VCI → Test USB. Vehicle reads are opt-in ISO 14230 fast init and Mode 01 only, with optional ED pairing and existing CSV review. No slow init or ISO 9141-2. Files include mvci.py, test_mvci.py and dual_window.py. Hardware evidence is limited to two user-reported upstream USB-only mvci_test runs with successful adapter replies. The sample targets a specific controller and never demonstrated Nissan communication. No truck or actual 0.14 USB validation yet. Linux QT_QPA_PLATFORM=offscreen python -m unittest -v passed 155 tests. A simulated C library exercised the isolated worker including handshake, PID bitmap, RPM and shutdown. Next verify USB on Zorin then independently check actual OBD protocol with ELM before any paired capture.

## Prior release

2026-12-27 — Private FrontierScope-0.13.zip builds on frontier-0.12. Start with START_HERE.md in that ZIP. Includes the adapter checker, Windows launcher, ELM Mode 01 live polling, individual or paired ED/ELM logging, raw CSV review, automatic byte/bit comparisons and warm-cycle review. Dual Discovery → Offline example needs no hardware. Targets checks the 4S021 D0 layout, then 20 and 31 separately before streaming accepted candidates. No TCC address is confirmed. No physical or Windows validation. Linux QT_QPA_PLATFORM=offscreen python -m unittest -v passed 144 tests including two simulated serial endpoints, stop, export and reload. Next verify actual port assignments and standalone reads before testing concurrent sessions. J2534 remains driver-only. Keep recordings private.

The verified 0.12 source is on branch `frontier-0.12` with the project at repository root. Its 44 original files come from FrontierScope-0.12.zip (SHA-256 7f222cde8cf147f792ca325746460c0fab519563197e8248590556119e3b226b). Main still holds the older 0.4 application. Fetch remote refs before starting and preserve newer local changes. The private bundle adds a capture checker, raw captures, A/C comparison and inspection notes. Those are optional for offline development.

The private 0.15.1 milestone supersedes the earlier offline plan below. The public application baseline remains 0.12. Keep the native Python/PySide6 desktop app and existing FTDI path. Longer-term goals are factory diagnostic coverage for the 2000.0 US Frontier XE KA24DE / RL4R01A, a separate K-line backend, and evaluation of supported factory calibration options. No credible percentage of full factory coverage is available.

## Baseline verification and startup

Run from the actual 0.12 source directory. Use a clean virtual environment. Linux example:

~~~sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-docker.txt
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest -q
.venv/bin/python app.py
~~~

The last line requires a graphical desktop. Optional Docker workflow uses ./dev config, ./dev up, ./dev status, ./dev verify, ./dev gui. Read the matching release instructions before using USB. No web port is required. Do not confuse the older Docker setup task with the current development objective.

2026-12-24 verification on the 0.12 package: 121 tests passed offscreen in a clean virtual environment using the Docker requirements file. No Docker daemon, physical ECU, real desktop or USB connection tested in this run. Offline tests can exercise simulation and protocol handling only.

## Evidence ledger

- Historical hardware checks: FTDI 0403:6001 on Linux, ED handshake and ECU identification, 24 accepted out of 40 candidate reads. A past 1,442-sample stationary run and the bundled 900-sample replay are distinct. The replay has duplicate RPM/speed groups and zero road speed. It cannot prove lockup.
- ED handshake FF FF ED returns 12. EA silence in one capture does not prove a module is absent. The engine ECM is the relevant target for the factory TCC monitor. Never use the generic automatic-transmission profile's 0x11 label as an engine register definition.
- Identification uses D0 and F0. Keep the 32-byte payload separate from FF and the length byte. The final five ASCII characters identify the calibration suffix. The 23710 prefix is inferred. The D0 payload is static metadata, never the live bit state.
- Read survey: 5A, A5, register, echo or FE, stop 30 and drain through CF. Preserve existing Frontier timing, bounded reads and cancellation. Neither 0x20 nor 0x31 was part of the 40-register survey. The 24 replies do not establish the total number of signals. A valid echo does not prove the signal meaning.
- Six A/C off/on comparisons support 0x13 bit 4 and 0x1E bit 7 as candidates. They do not independently validate the entire ECU map. Do not assume an engine parking-brake or headlights channel from another module's UI.
- Factory manual EC-62 and EC-416: TCC SOL/V ON cancels lockup. OFF permits it. Warm reference is ON at idle and OFF at 2,000 rpm. ECM terminal 115 reference is about 1 V and 11–14 V respectively. The reported command alone cannot establish mechanical engagement. No verified TCC address yet.
- ECUTalk 1.5.0 static inspection suggests 0x20 mask 0x04 for the command and 0x31 mask 0x04 for a switch. With zero-based payload indexing and bit 0x10 clear in byte 0, the software checks bytes 12 and 9 respectively. The captured metadata predicts the first and does not flag the second. The 32-byte layout still needs confirmation. Other variants reuse these bits. DataScan I 1.63 lists 13/1E/1F/21 as selectable switch registers. Its fault descriptions and numeric constants do not corroborate a TCC address.
- EC-441 shows M24 CONSULT at ECM 75/76 and M32 generic scan tool K-line at ECM 69. These are ECM terminal numbers. No simultaneous session, VCI emulation or K-line programming was demonstrated.
- C9 double-read backup already exists. Real support, accessible range and completeness are unproven. It does not establish erase, recovery or programming capability. Active tests are offline simulation. Probe echoes do not demonstrate actuation. Preserve unknown 8C/8D status.

## Implementation map in 0.12

| Area | Files | Preserve |
|---|---|---|
| Serial and UI | consult.py, probe.py, app.py, visuals.py | ED timing, no false green state, worker cancellation |
| Vehicle evidence | truck_run.py, evidence.py, Frontier-4S021-Signal-Guide.html | original bytes and separation from live status |
| Discovery | discovery.py, lab.py, virtual_ecu.py | synthetic mode and physical-port guard |
| Transmission | drivetrain.py, review.py, stationary.py | raw vs estimated quantities, multiple matches in artificial demo |
| Recordings | history.py, tires.py, mode6.py | SQLite compatibility, display-only tire correction, offline Mode 6 |
| Simulator and backup | active.py, active_tab.py, rom_backup.py, backup_tab.py | no hardware activation, two-pass verification and partial-file handling |

## Original milestones and acceptance criteria

1. Add a pure offline D0 decoder and tests using truck_run.ID_FRAME. Preserve raw values. Test short, malformed, unknown and alternate variants. Present capability hints separately from observed replies, correlations and confirmed meanings. Preserve the original 40-probe fixture and make synthetic accepted/rejected results configurable.
2. Add an optional targeted read-only ED survey for 20 and 31 hex. No automatic hardware access on launch. Gate on identified idle engine connection. Distinguish rejection, no reply, malformed echo, cancellation and accepted. Recover or stop cleanly. Do not inject unverified bytes into existing streams. Add fake transport tests checking the exact outbound sequence and failure paths.
3. Allow recording of accepted candidates only with raw hex, bits, timestamps, RPM, speed and coolant. Test CSV/replay compatibility, responsive controls and correct status lights. Compare repeatable warm idle and 2,000 rpm windows against EC-416. Report ties and confounders. Leave labels experimental pending independent verification. No forced output or lockup. Arrange physical checks separately with the owner, stationary and secured in a ventilated location. Never assume a working parking brake.
4. Later consider optional read-only discovery in reviewed small groups. The 00–78 hex range comes from a different Maxima. Its 81 untested addresses in this survey are hypotheses. Avoid blind active-test sweeps. Do not import other vehicles' scales or sensor names as facts.
5. Explore a separate K-line transport behind an interface with capability reporting and simulator tests. Validate one path at a time. Keep programming and active commands out of the live reader. Check exact ECM, interface, factory support and available calibrations before any programming decision.

## Research references

- [Nissan factory manual, 2000.0 KA](https://www.nicoclub.com/service-manual?fsm_download=Frontier%2F2000.0+KA%2Fec.pdf) — EC-62, EC-86, EC-416, EC-441.
- [Factory ECM bulletin](https://www.nissan-techinfo.com/asistgc_1/USENG/diskdocs/1/P/H/1PH6.PDF) — model-year coverage and DLC-II procedure. Verify specific applicability via [Nissan TechInfo](https://www.nissan-techinfo.com/?tab=subscriptions).
- [CANsult](https://github.com/irudoy/cansult) — docs/1999_a32_maxima_obd2_registers.pdf and physical bridge. [OpenConsult](https://github.com/jonsim/openconsult) assumes 22-byte IDs in the reviewed parser.
- [TaskManager J2534](https://github.com/gorevyoneticisi/taskmanager-j2534) reports CONSULT-III Plus CAN reads only. [OpenPort J2534](https://github.com/bisak/openport-j2534) has experimental K-line support. Neither demonstrated this truck.
- [Nisprog author](https://qcte.ca/nissan/) — processor and K-line prerequisites. No processor match confirmed. [ECUTalk](https://www.ecutalk.com.au/ecutalk.aspx) and [DataScan](https://nisscan.com/product/nds-i-windows-pc/) are interoperability references.

## Maintenance

Each contributor should read the latest main HANDOFF.md at startup and update it at every meaningful milestone or session end. Re-read before writing, reconcile concurrent changes, and verify the saved revision. Include date, actual source branch or package, changes, commands and results, hardware evidence, remaining issues and next action. Keep a concise history below. Never publish personal paths, captures, vehicle-specific identity payloads, logs, ROMs, credentials or third-party installers. If offline, leave an explicit pending update in local notes. Do not claim a remote update without checking it.

## History

- 2026-12-29 — Verified Android 0.3.4 source baseline and documented experimental ED fault reading, combined scans and reliability acceptance. Handoff only.

- 2026-12-29 — Specified private GitHub Releases OTA and automated publishing. Handoff only. No code, release or hosting changes.

- 2026-12-29 — Recorded reported 0.3.2 offline build. Transfer, OTA delivery and field validation pending.

- 2026-12-29 — Corrected discovery handoff to 0.3.1 with OTA. Verified manifest against APK metadata. Documentation only.

- 2026-12-29 — Added Android all-supported recording requirements. Documentation only. No build or hardware tests run.

- 2026-12-24 — Established living handoff from the 0.12 private release and independent capture review. Baseline tests passed. First pending work is the offline D0 decoder and candidate comparison.
- 2026-12-24 — Published the 0.12 source and three onboarding documents on frontier-0.12, based on frontier-0.11.1. Use START_HERE.md there. No application changes or new hardware validation.

- 2026-12-27 — Private FrontierScope-Adapter-Check.zip, standalone companion based on 0.12. Source remains in the private ZIP. Copy adapters.py, adapter_window.py, test_adapters.py, ADAPTERS.md and Start Adapter Check.cmd into a 0.12 checkout for development. Run python adapters.py for passive USB, serial and Windows J2534 inventory, then select one trusted adapter. ELM Mode 01 support maps and ED one-sample RPM are opt-in ECU reads. J2534 04.04 checks versions and opens ISO9141/14230 channels only. 05.00 is inventory only. No J2534 ECU exchange. QT_QPA_PLATFORM=offscreen python -m unittest -v passed 131 tests including 10 adapter checks. Rechecked 10 after making simulator test optional for standalone ZIP. Linux offscreen inventory and JSON export verified. No physical or Windows results. Next check Windows inventory, then separately test ELM, FTDI, Mini-VCI and DiCE with key on and engine stopped. Keep local reports private. Original 0.13 milestones remain open.
- 2026-12-27 — Verified private 0.13 dual discovery build offline. See current checkpoint above.
- 2026-12-28 — Private 0.14 native Linux Mini-VCI preview, verified offline. See current checkpoint above.
- 2026-12-28 — Private 0.15 ELM survey and comparison reports verified offline. See current checkpoint above.
- 2026-12-28 — Private 0.15.1 Linux port filtering and Mini-VCI inventory guidance.
- 2026-12-28 — Private 0.16 shared save settings, timestamped autosaves and ED P/N indicator.
