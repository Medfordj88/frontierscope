# FrontierScope 0.12 • Zorin Linux preview

Read-only diagnostics for a 2000 Nissan Frontier XE KA24DE. The 0.5 app connected on Linux and read 10 live engine channels. The additional raw register combinations and Discovery workflow have been tested with a virtual ECU. Truck validation is pending.

## What's new in 0.12

1. Open Recordings → TCC demo. The app stores a simulated 21-second example once, then opens the review. It uses no USB port. Expect three complete cycles and two synthetic matches. Select a row and use Replay bit to inspect its first match. Byte 21 bit 5 is an invented example.
2. For saved data select an engine session in Recordings → Review → TCC patterns. Import CSV also opens Review. Use a full Transmission ED recording with speed, coolant, RPM and switch bytes. Mark buttons and Discovery CSV summaries aren't needed. Export review includes the result. Existing recordings and tire preferences stay in the usual location.
3. Discovery → Exit demo returns to the live controls. Only simulated marks can be replaced by starting an ED capture. Real marks still require a manual reset. A single Linux ttyUSB adapter described as FT232 is preselected. Check the selected device before connecting. Multiple ports require a choice on first detection.
4. Registers → Signal guide opens the included offline HTML in your browser. If Docker has no browser, open the HTML from the extracted folder on the host.

The full review compares stable idle → high → idle holds in both polarities. Each hold needs at least one second in the RPM ranges below. Gaps over 250 ms, movement, missing RPM, speed or coolant, coolant at or below 158 °F, or RPM outside 600–2,400 break a sequence. Each transition can take up to five seconds. Other counts include unchanged, unstable and one-way changes. Missing counts indicate a switch byte missing from a hold. Only bits that reverse at least once are listed. The live graph still displays a shorter two-band comparison.

Generic switch hints flag possible alternative explanations including throttle and EGR. [Nissan EC-412](https://www.nicoclub.com/service-manual?fsm_download=Frontier%2F2000.0+KA%2Fec.pdf#page=412) describes the command logic. The app cannot establish the TCC register, solenoid condition or actual clutch engagement. Use the offline demo if the truck cannot be secured. No changes were made to the vehicle protocol.

## ECU Backup • experimental read only

The full option requests all 65,536 addresses in the 16-bit CONSULT C9 window on Engine ED. The captured D0 identity ends in 4S021. C9 support and the physical chip layout on this truck still need confirmation. No write, erase, restore, unlock or flash command is included.

1. For a dry run, choose ECU Backup → Test offline. This creates its own virtual serial port, reads a generated image twice and compares the saved bytes with the original. The folder and binary names start with SIMULATION. The physical adapter is never opened during the test.
2. For the truck, park, set the parking brake and connect the 14-pin adapter with the key off. Use stable power for the truck and laptop. Keep the laptop awake. Turn the ignition on with the engine off. Stop monitoring, recording and playback. Close other serial clients and choose Engine, ID ED and the adapter port. The default Serial log timing is Frontier (310 ms).
3. Choose ECU Backup → Check read. This checks the ID and repeats two eight-byte samples at 8000 and FFF8. It saves no backup. If the 8-byte mode times out, stop and review the message. Try the 1-byte option for a slower check. If the ECU rejects C9 or identification fails, save the message for diagnosis. No alternate command is sent.
4. If the two samples match, select Full C9 range or Upper range and click Download. The app repeats the compatibility check and reads each range twice, starting at 8000–FFFF. The time estimate adapts to actual throughput. This can take a long time on a USB serial adapter. Cancel if power is uncertain. Wait for the port to close before disconnecting.
5. Use Open result to reach the new folder under `~/.local/share/frontierscope/backups/` by default. The destination follows XDG_DATA_HOME or Choose folder. Keep each private folder together. A retry starts in a new folder.

### What the files mean

- `manifest.json` lists the raw ID, inferred part number, range status, timestamps, byte counts and SHA-256 hashes. Pass comparisons check repeatability. A hash lets you check a local file later.
- `C9-8000-FFFF.bin` covers the upper 32 KiB. The lower range can contain changing RAM. A stable lower capture gets `C9-0000-7FFF.bin`. Individual binaries require matching, nonconstant passes without identical halves. The upper capture must also agree with both samples.
- `C9-0000-FFFF.bin` combines two accepted, distinct ranges in ascending address order. Even a perfect match cannot establish that all firmware banks, EEPROM or other physical memory were exposed. Do not treat these files as recovery images.
- Interrupted or inconsistent reads stay as `.part` files. The app never fills gaps. A previously completed upper file remains available if the lower read fails.

The [CONSULT protocol notes, section 3.6](https://clara.nz/docs/cars/Nissan/Consult%20%28Diagnostics%20Interface%29/Consult-Protocol-specification-issue-7.pdf#page=4) describe the generic ROM range and RAM access. The [Nissan DataScan manual, page 16](https://www.nisscan.com/NDSI/download/Nissan_Datascan_User_Manual_1.0.pdf#page=16) describes data table downloads in 8-byte and 1-byte modes. Neither reference establishes complete flash coverage on the 4S021.

## Editable tire sizes

In Monitor, choose Tire size next to the graph window selector. Both fields are editable. The original is the tire size used for speed calibration. The current entry is the fitted tire size. The initial preview uses the Frontier door label (215/65R15) and 205/70R15. Correction starts off.

1. Enter the full sidewall sizes. The editor accepts 205/70R15, 2057015 and flotation sizes such as 31x10.50R15. Compare diameters and the estimated speeds in the preview.
2. Choose Save & apply to use the estimate in Monitor. Choose Save sizes only to keep the sizes without enabling correction. When active, Save & turn off restores the original reading. Cancel discards unsaved edits. Preferences stay in display.ini on this computer.
3. Road speed is the unscaled ECU reading. Tire estimate multiplies that reading by the ratio of current to original nominal diameter. Use the channel list to plot either or both. The button shows the percentage while active. Older recordings use the current setting during playback, so check the fitted size for the date of the recording.

The estimate assumes the original speed calibration is still in use. Tire load and wear can affect the rolling distance. The dashboard, odometer, ECU, saved CSV samples, gear estimates and transmission analysis stay unchanged. See the [DataScan manual, page 6](https://www.nisscan.com/NDSI/download/Nissan_Datascan_User_Manual_1.0.pdf#page=6) and [Nissan EC-303](https://www.nicoclub.com/service-manual?fsm_download=Frontier%2F2000.0+KA%2Fec.pdf#page=303).

## Active Tests • offline only

Install from the extracted folder with `bash install.sh` after closing the older build. No adapter is needed. The serial reader remains read-only. There is no live activation switch or generic transmit box.

1. Choose Active Tests → Test simulator → Power balance → All four cylinders → Run simulation. The 12-second example cuts each virtual cylinder separately, releases it, and compares median RPM before, during and after each step. A smaller drop on cylinder 3 is intentional. This is a training example and says nothing about your truck.
2. Select another example or one cylinder. Each individual cycle takes three seconds. Cancel, leave the tab, change the simulated state or stop the app to end a run. The model aborts on a timing gap over roughly one second. These are local checks. They do not read the gear selector, engine temperature or speed of a vehicle.
3. Export simulation writes a labeled CSV containing the example measurements and modeled exchange. It stays separate from vehicle recordings. The virtual mixture reset changes only disposable model state. An actual reset would erase learned values.
4. Open Capture evidence to review the 14 probes from the 4S021 session. Open PCAPNG inspects a local capture without replaying it. The parser expects the ED handshake, little-endian USBPcap enhanced packets, FT232R bulk endpoints 02 and 81, and single-byte interleaved exchanges. It recognizes a start immediately after a value echo and a separate stop acknowledgment. Bundled commands, grouped USB writes, dropped packets, multi-command sequences or missing handshakes may hide events. Use a relevant interval up to 32 MiB. Imported observations never enable hardware commands or change the bundled evidence.
5. To observe a compatible client's requests without the truck, disconnect the physical cable. Choose Discovery → Virtual ECU → Start virtual port on Linux. Use only the displayed virtual endpoint in the other client. The Windows helper below has an optional `--capture-tests` flag for a verified com0com pair. Look for “Client test request” in the simulator log. A staged probe can be canceled before activation. The emulator models a single request at a time. It may reject client actions beyond the presets.

### Sources and limits

The [2000.0 KA factory manual](https://www.nicoclub.com/service-manual?fsm_download=Frontier%2F2000.0+KA%2Fec.pdf#page=64) lists CONSULT functions on EC-58 and EC-64 and describes power balance on EC-66. The [community protocol reference, Issue 7, section 4](https://clara.nz/docs/cars/Nissan/Consult%20%28Diagnostics%20Interface%29/Consult-Protocol-specification-issue-7.pdf#page=5) describes generic activation encodings. Its examples are not vehicle-specific validation.

The recorded engine replied to 9 of 14 test identifiers. In this exchange, the first 30 after an echoed ID was itself echoed as data. A second 30 received CF. None of those probes sent F0 to start the test. The capture confirms the staged exchange only. The physical effects, activation response and recovery from an interrupted active test remain unverified.

| Generic ID | Modeled function |
| --- | --- |
| 80 | Substitute coolant input |
| 81 | Adjust injection duration |
| 82 | Retard timing |
| 84 | Adjust idle valve duty |
| 88 | Cut a single cylinder, including one at a time in the automated sequence |
| 89 | Request a fuel pump relay state |
| 8B | Clear simulated mixture learning |
| 8C, 8D | Echoed but unmapped, no activation modeled |
| 85, 8F, 8E, 90, 95 | FE response, no activation modeled |

EGR, EVAP purge and vent, vacuum bypass, MAP/BARO and tank fuel temperature have UI previews only. No bytes are assigned to them. Converter lockup remains a monitoring project. A command request, an ECU reply and physical operation are separate observations.

## Review recordings offline

Run `bash install.sh` from the extracted folder with FrontierScope closed. Existing recordings stay in place. The following features work without a cable.

1. Open Recordings → Demo drive. The simulated 30-second run has four RPM changes. Open Bit matches to see the injected switch at 21.2. This number has no known significance on your truck.
2. Select an RPM event and click Replay event. The Transmission graph pauses two seconds after the step or at the end of the recording. The purple dashed line marks the approximate crossing. The graph automatically shows the highest-ranked bit that changed at this event, if one is available. The selector lets you switch back to throttle or any other recorded bit.
3. Select a saved engine session and click Review. For an older FrontierScope engine export, use Import CSV. The importer creates a local recording using import time and preserves the elapsed time and source label. Blank cells stay missing. Reimporting the identical file opens its previous import. This check does not compare the file with sessions originally recorded in the app.
4. Channels shows populated signals, ranges, sample means and missing counts. A parked session can still be reviewed here. Export review saves the summary, event list, bit counts and channel statistics. Export CSV on the Recordings page saves the original samples.
5. To collect future data, use Transmission → Start ED stream and record an engine session. Confirm the channel set while parked. Keep the laptop secured and review after parking. No scan, button press or marking is required while driving.

### What the review can tell you

These are experimental filters. Each roughly three-second window requires engine speed at least 600 rpm, road speed at least 35 mph, coolant above 158 °F, throttle between 0.55 and 2.50 V and no sample gap over 250 ms. Speed and throttle spreads are limited to 2 mph and 0.10 V. The first and last plateaus must each span at least 0.75 seconds with at least four readings and an RPM spread of at most 85. Their median RPMs must differ by at least 120. One must be within 4% of the calculated third or overdrive reference, the other 6–22% above the same reference, separated by at least 5.5 percentage points. The scanner checks at roughly 0.2-second intervals and suppresses duplicates for two seconds.

Toward means RPM moved closer to the reference. Away means RPM moved further above it. The bit table counts stable opposite states across the two plateaus. High toward and Low toward count the state on the closer side, regardless of time order. Ranking uses the absolute difference in those counts. Missing bytes never cast a vote. The same signal may change for other reasons. Gear, actual converter slip and lockup remain unverified. A missed event or empty table cannot diagnose the transmission.

## Discovery in three minutes

Close the old app and run `bash install.sh` from the extracted folder. Your local sessions are retained. The optional Windows simulator does not use this installer.

1. With no cable connected, open **Discovery → Run indoor test**. FrontierScope creates a private virtual serial pair, initializes ED, reads the 32-byte fixture and requests two different streams. It toggles a synthetic switch twice and separately changes an unrelated bit.
2. In Signal finder, look for **13.5**. This means hexadecimal byte 13, bit 5, with bit 0 the least significant. This example was deliberately injected. It does not identify anything on the truck.
3. Change Rank bits to Compare bytes to see the change from 0 to 32. Export CSV saves both rankings and the individual sample windows. The file labels the simulation. Exit demo clears the simulated marks. Start ED capture can also replace this example once a port is selected.
4. Use the selector beside Discovery to open **Virtual ECU**. Look for Stream, Added and Removed in the log. These are the addresses that the reader requested. USB detection and the green connection lamp are independent of this simulator.

### Bring your own client on Linux

Choose **Virtual ECU → Start virtual port**. The path is a temporary Linux pseudo-terminal, for example `/dev/pts/8`. Only the path displayed in the panel is correct for this session. Use native Zorin if the client is outside Docker. Keep physical diagnostic interfaces unplugged for this exercise.

For a quick check, use the following command with the actual virtual path from the panel. Replace the path before running it.

    cd ~/.local/opt/frontierscope
    venv/bin/python probe.py /dev/pts/8 --samples 100

For mapping with a compatible client, start a display with one gauge. Stop the stream, change one gauge and restart it. Compare ordered lists and added or removed addresses. Change the selected byte with the slider or flip a bit in the simulator. Does the named gauge respond? Reverse the change to check. Several indicators may share an address. A software label is evidence of the client's interpretation. Validate it separately on the truck. **Stop virtual port** closes this temporary endpoint.

### Optional Windows DataScan experiment

The standalone helper uses Python 3 and pyserial. It requires an existing local [com0com](https://com0com.sourceforge.net/) virtual pair. The helper checks the Windows device name before opening it and rejects ordinary FTDI ports. Never select the physical truck port. No driver is installed by FrontierScope.

For an example pair COM8 ↔ COM9, open PowerShell inside the extracted folder and run the following, substituting your virtual endpoint.

    py -3 -m pip install pyserial==3.5
    py -3 virtual_ecu.py --pair COM8

In your existing diagnostic client, manually choose the other virtual port (COM9 in this example), 9600 baud, engine ED and the late 32-byte ID setting if available. Disable automatic port selection. Keep the USB adapter unplugged. Select a supported read-only display or logging function. Watch the console while changing one display parameter at a time. Enter `13 20` to set bit 5 of register 13 with all its other bits zero. Enter `13 00` to clear it, `reset` to restore synthetic values or `quit` to exit.

Windows and third-party app compatibility remain untested. The helper accepts only local com0com device names it can verify. It implements a subset of the observed ED protocol. Some programs require additional startup commands. A connection failure here says nothing about the real ECU. No ECU commands are forwarded to a vehicle. The simulator supports handshake, D0 identity, 5A selection, F0 streaming and 30 stop. Unknown commands and fault scans are excluded. The standalone helper defaults to read simulation. Add `--capture-tests` to observe staged tests on the verified virtual pair. The fixture supplies 24 accepted register heads and three associated low bytes. All sensor readings are synthetic.

### Identify switches with a recording or the truck

- For saved data, choose Recordings → Replay on an engine session recorded with RL4R01A, Switch bytes or Extra bytes. Go to Discovery, pause and scrub with the timeline. Old 0.5 recordings and the bundled RPM replay lack switch bytes.
- For a live session, park securely. Stop any previous session, reset old marks, select the 14-pin USB port and open Discovery → Signal finder. Choose Switch bytes or Extra bytes, then Start ED capture. To keep the full session, also use Record and Save session. Never interact with the laptop while driving.
- Pick one event, such as an A/C switch change. Hold it OFF for at least a second and choose Mark OFF. Hold it ON and choose Mark ON. Repeat both states. Undo removes the newest mark. Use the same event throughout. An event name labels your observation and makes no claim that the ECU exposes it.
- Each accepted click updates Last mark and the OFF / ON counters. A blank table with both counts above zero can mean all observed values matched. Mark buttons require raw register data. If an ordinary monitor stream is running, save any recording, stop it and start a new capture from Discovery.
- Rank bits compares how often each individual bit is set in OFF and ON windows. Compare bytes uses raw counts instead. Separation is the absolute difference between the two group means. A large value can be caused by correlated loads or other switches. It is not a probability or a confirmed mapping. No candidate is promoted automatically.
- Each mark uses the preceding half-second of data. It needs at least five readings spanning 240 ms without gaps over 150 ms. Marks must be at least half a second apart and from the same session. The comparison gives each window equal weight, omits missing channels and excludes zero differences. Export CSV before resetting marks or closing the app. Marks themselves are temporary.
- For torque converter research, review the Transmission tab below. Neither the virtual switch nor an RPM correlation identifies the TCC command or actual lockup.


## RL4R01A transmission

Use the **Transmission tab**, keeping the module dropdown on Engine. The Legacy EA dropdown entry is for other vehicles with a separate transmission controller.

1. Choose the 14-pin cable port. Stop any current session. Click Transmission → Start ED stream. This selects Engine, Frontier timing and ED automatically. The app requests RPM, road speed, throttle voltage, coolant and four switch bytes (13, 1E, 1F, 21). It sends no actuator commands.
2. Click Record, then Save session when finished. Recordings → Export CSV includes the raw bytes as decimal integers. A blank cell indicates missing data. Replay a recording, open Transmission and select a bit or estimated gear to graph it with RPM and speed. Click a bit in the table to graph it. Both Monitor and Transmission share the time window and replay controls. The original bundled recording contains only RPM and speed.
3. Each amber bit changed in the visible time window. Hover for transition counts. The panel compares warm, stationary samples in the idle and 2,000 rpm bands. It reports byte.bit and the observed transition, including inverted polarity. A match could be another output such as the closed throttle switch. It cannot confirm TCC identity or engagement.
4. The comparison requires speed zero, coolant above 158 °F, at least one continuous second each at 600–1,050 and 1,900–2,100 rpm, with gaps of at most 250 ms. These are software filters. Only stable bits with opposite values across the two bands are listed. Nissan's [EC-86 data monitor table](https://www.nicoclub.com/service-manual?fsm_download=Frontier%2F2000.0+KA%2Fec.pdf#page=86) gives reference states for TCC cancellation. The byte location is unknown.
5. Estimated gear is the nearest forward ratio within 8% at 15 mph or more and at least 600 rpm. The calculation assumes original P215/65R15 speed calibration, a 35/9 axle and [RL4R01A ratios from AT-122](https://www.nicoclub.com/service-manual?fsm_download=Frontier%2F2000.0+KA%2Fat.pdf#page=122). See [PD-71](https://www.nicoclub.com/service-manual?fsm_download=Frontier%2F2000.0+KA%2Fpd.pdf#page=71) for the regular cab automatic axle. A ratio match can be misleading under acceleration, converter slip, shifting, coasting or reverse. The app cannot measure gear, clutch slip, lockup or ATF temperature. Review recordings when parked.

### Other accepted bytes

Engine → Extra bytes → Connect reads 11, 1A, 1C, 35, 33, 38, 10, 29, 2A and 3A (hex) with RPM and throttle. These are stored unscaled. The Registers labels are hypotheses based on the generic tables and other Nissan controllers. If an ECU rejects the selection, stop and save the serial log. Older engine conversions, particularly ignition timing, still require independent checks.


## Try it indoors

From the extracted directory, run `bash install.sh` for the native app. For the Docker development setup, use `./dev up` and then `./dev gui` on Wayland. Both paths run the offline tests. Close any older copy before upgrading.

1. Choose Recordings → Load truck run. The app imports the recording once and plays it on the monitor. Click Pause or drag the time slider to inspect the two RPM peaks. RPM spans 825–3,175. Road speed stays at zero.
2. Select Registers to see the 40 individual support checks. The capture column is fixed. The latest check column stays empty until you run a live check. The ECU accepted 24 probes. Some values use multiple registers.
3. Demo generates synthetic signals. Replay uses stored data. Neither opens the serial port. The top lamps always refer to the physical connection.

The 900 complete RPM and speed frames in truck_run.py reproduce all 7,200 stream bytes. Times are evenly spaced across the observed 9.216 seconds because USB bundles partial frames. The data does not establish a moving speed calibration. The original USB packet captures are excluded.

## Docker development on Zorin

Use a local Linux Docker Engine with Compose v2. See [the desktop Codex handoff](CODEX_HANDOFF.md) for setup and acceptance checks. This development setup runs separately from the optional native install below.

From the extracted frontierscope directory run the following.

    ./dev up
    ./dev status

The first build downloads the base image and dependencies. The frontierscope-dev project keeps one idle dev container running after the tests. No web port is published. Edit files in the host directory. The source is mounted read-only and each new Python process sees saved edits. No cable or display is required for the tests.

| Command | Effect |
| --- | --- |
| ./dev verify | Build and run the complete suite in a temporary container |
| ./dev test | Run all tests, or pass a unittest name to select a test |
| ./dev shell | Start a temporary shell with Python and Qt installed |
| ./dev gui | Open the graphical application on local Wayland with no adapter passed through |
| ./dev live /dev/ttyUSB0 | Open the application with one serial device available. No automatic handshake |
| ./dev probe /dev/ttyUSB0 | Send the Frontier ED handshake only, then exit |
| ./dev down | Remove the persistent development container and keep the files |

GUI and USB commands use separate containers. Run them on the computer that has the display or USB device. Use a normal local Wayland terminal with the standard Linux Docker Engine. Remote daemons, Docker Desktop VMs and rootless UID remapping may require a different setup. The base service gets neither a display socket nor the adapter. The GUI shares one Wayland socket. The two hardware commands add the selected character device and its numeric group. A /dev/serial/by-id link is accepted. Relaunch after unplugging or changing the adapter.

The development app stores its recordings and settings in ~/.local/share/frontierscope-dev/frontierscope by default. Save CSV and log exports under /data in the GUI to keep them under ~/.local/share/frontierscope-dev on the host. A custom XDG_DATA_HOME moves that parent directory. The offline container lacks a desktop file manager and browser. Open exported files and online manual links on the host. The native installation keeps its own data.

Read the first connection instructions before using hardware. Close other serial applications before a probe. Running ./dev probe sends a diagnostic request immediately. Its default is ED. Other options are shown in ./dev help. The GUI and probe can run without the persistent service.

## Native installation on Zorin OS

Extract the ZIP, open a terminal inside the folder containing install.sh and run

    bash install.sh

This installs a private Python environment under ~/.local/opt/frontierscope, runs the offline tests and adds a FrontierScope application menu entry. Keep the terminal open on first launch. Setup downloads PySide6 Essentials and pyserial. Normal use is local and offline except for the optional Online manual link. Use a regular user account. If venv or Qt libraries are missing on Zorin 18, install the prerequisites and retry.

    sudo apt update
    sudo apt install python3-venv libxcb-cursor0 libxkbcommon-x11-0 libegl1 libgl1
    bash install.sh

To run from source with no menu entry, create a Python 3.12 virtual environment, install requirements.txt in it and run python app.py. The test suite uses Linux pseudo-terminals. Run it with QT_QPA_PLATFORM=offscreen python -m unittest -v. Tested with Python 3.12, PySide6 Essentials 6.12.1 and pyserial 3.5. Offscreen Qt may print harmless propagateSizeHints messages.

## Connection lights

The three lamps in the top bar follow the serial connection independently of demo and replay. When idle, the app checks for port changes every 750 milliseconds. It never sends requests just because a cable appears.

- Red means no USB serial device is visible or the port failed to open. Hover over the lights for details.
- Yellow means a candidate USB serial device is visible or a serial port is selected or open. Choose the correct port and click Check USB. “USB port OK” means the port opened and closed at 9600 baud without sending a vehicle request. This checks host access only. Other USB serial devices can also show up.
- Green means the selected control module returned the expected DDL1 handshake. It lasts during the active session and clears on stop, timeout, error or completion of a one-shot scan. Demo and replay cannot light green.

To update from an earlier version, close the older app and run the installer from the newly extracted folder. It reuses the existing data directory.

## First connection with the truck

1. Park, apply the parking brake, turn the ignition off and plug in the matching 14-pin DDL1 interface. Select the port that appears with the cable. Close other serial applications. Turn the key on with the engine off. Never operate the laptop while driving.
2. Select Engine → ID ED → Find ECU. The serial log should show an ED acknowledgement of 12. The D0 read should return 32 payload bytes with suffix 4S021 for the captured ECU. The displayed 23710 prefix is inferred. The app closes the port after identification.
3. Choose RPM + speed → Connect. Both readings should be zero with a stationary truck and engine off. Stop and save the serial log. If identification failed after a successful handshake, RPM only skips identification. Use the Registers tab separately to compare support.
4. All channels keeps the original ten generic engine conversions. Switch bytes shows four raw registers along with RPM. Label and scaling checks are still needed, especially for any switch or solenoid meaning. Dashes mean no value. The optional Transmission profile is for other Nissan setups with a separate EA controller. EA did not respond here. No gear, converter slip or ATF temperature is inferred for this RL4R01A.
5. Fault codes reads one legacy D1 set. A failed request says nothing about the presence of faults. No live active tests, fault clearing, airbag requests, ECU programming or vehicle tire calibration writes are implemented.

### Terminal checks

From the native installation directory, run only the check you need. Substitute the actual port. The first checks only the handshake. The second reads identification and 100 stream frames. The third checks individual registers.

    cd ~/.local/opt/frontierscope
    venv/bin/python probe.py /dev/ttyUSB0 --handshake-only
    venv/bin/python probe.py /dev/ttyUSB0 --samples 100
    venv/bin/python probe.py /dev/ttyUSB0 --survey

No option beyond the port gives a handshake and ID. Exit status 0 means the selected check finished, 1 indicates a transport failure and 2 indicates identification failed after the handshake or a CLI usage error.

### How the Frontier profile works

- The GUI and probe default to ED at 9600 8N1. The app requests DTR and RTS low before opening the port. It sends FF, FF, ED with two 310 ms host gaps. It tolerates up to two zero bytes during initialization, then expects 12 within a 4.35 s window. Both padded and bare replies were observed. USB timing may vary.
- The automatic D0 reader accepts 22- or 32-byte identification payloads. Late / Z32 requires 32. For each register the reader waits for A5 after 5A, then sends the register and checks the echo or FE rejection. The captured RPM + speed request selects 00 01 0B twice. Both copies must agree. Stop drains remaining frames before accepting CF.
- Serial log → Engine timing retains Paced (280 and 70 ms), Sync + paced (initial stop) and Burst for other hardware. These legacy engine profiles allow EF or ED. For Python use `Interface(port, ENGINE, frontier=True)` for the new behavior. Existing scripts without the flag keep legacy defaults.

## OBD-II offline decoder

Paste headerless non-CAN Mode 06 responses into the OBD-II tab, one per line. A synthetic example is `46 01 01 00 10 00 20`. The displayed catalyst value is 16 against a maximum of 32. Comparisons use raw unsigned counts with the TID and full CID matched against the 2000 KA table. Unknown IDs, support bitmaps and malformed lines receive no diagnosis. This cannot determine readiness or overall vehicle health. There is no live ELM327 connection in this version. The top-bar serial controls are for DDL1 only.

## Troubleshooting

No port? Compare the output before and after plugging in USB.

    lsusb
    ls -l /dev/serial/by-id/ /dev/ttyUSB* /dev/ttyACM*
    id -nG

The app lists ttyUSB, ttyACM and rfcomm devices. If access is denied and the device group is dialout, add your user to that group only if appropriate, then log out and back in. This grants access to other dialout devices as well.

    sudo usermod -aG dialout "$USER"

No handshake? Save the Serial log with the module, cable model and ignition state. No reply can mean an incompatible protocol, an adapter lacking a clock, a wrong port, or a module without DDL1. Unexpected echoes or lengths stop the reader. Do not keep retrying incompatible interfaces. Stop before unplugging. The diagnostic log retains the latest 5,000 lines in memory until saved or closed.

## Sessions and reference checks

Record starts with the displayed sample. Save session commits it locally. Demo and DDL1 are labeled separately. Recordings lets you add notes, export a CSV with units, compare two sessions from the same module, or replay and scrub a drive. The comparison uses all samples equally, including stops. The plot only shows the most recent window. Pausing a replay holds the displayed sample.

Reference compares one live or replayed DDL1 engine sample to selected values from the 2000 KA24DE manual, EC 85–86. Verify the manual edition and operating conditions first. The app requires reported zero road speed and, for warm checks, coolant above 158 °F. Screening windows of 450–1,100 rpm for idle and ±100 rpm at the other test speeds are software filters, not Nissan tolerances. Approximate values get no pass/fail label. Timing and sensor conversions depend on the controller. A highlighted value calls for verification.

Data stays under ~/.local/share/frontierscope or the equivalent XDG data directory. Close the app before copying that folder for backup. To uninstall, remove ~/.local/opt/frontierscope and ~/.local/share/applications/frontierscope.desktop. Your recordings remain.

## Technical references

The read-only transport uses 9600 8N1 and checks initialization, command echoes and payload lengths. The transmission profile assumes an inverted EA acknowledgement and the same 5A query framing as engine monitoring. This is an unverified compatibility assumption. No vehicle write routines are included.

- [CONSULT protocol, issue 7](https://clara.nz/docs/cars/Nissan/Consult%20%28Diagnostics%20Interface%29/Consult-Protocol-specification-issue-7.pdf)
- [Generic ECU and A/T register tables, version 2](https://www.plmsdevelopments.com/images_ms/Generic_Nissan_ECU_Sensor_or_Data_register_table_Ver_2.pdf)
- [Frontier 2000 KA engine controls, EC 85–86](https://www.nicoclub.com/service-manual?fsm_download=Frontier%2F2000.0+KA%2Fec.pdf#page=85)
- [Frontier Mode 06 TID/CID table, EC 45](https://www.nicoclub.com/service-manual?fsm_download=Frontier%2F2000.0+KA%2Fec.pdf#page=45)
- [SAE J1979, section 5.6, legacy Mode 06 responses](https://www.pgmfi.org/files/sae_obdii_j1979_200204.pdf)
- [Optional Windows software inspection notes](tools/INSPECTION.md)
- [ECUTalk change 115, ED fallback](https://ecutalk.com.au/versionhistory.aspx)
- [1999 Maxima DDL1 register notes, ED and extended ID](https://pccar.ru/attachment.php?attachmentid=19893&d=1294851871)
- [Nissan DataScan I settings, pages 4–5](https://nisscan.com/NDSI/download/Nissan_Datascan_User_Manual_1.0.pdf#page=5)
