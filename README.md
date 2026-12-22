# FrontierScope 0.6 • Zorin Linux preview

Read-only diagnostics for the 2000 Nissan Frontier XE KA24DE. The 0.5 app connected on Linux and read 10 live engine channels. The new 0.6 stream combinations have been tested on simulated serial ports. They still need verification on the truck.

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
5. Fault codes reads one legacy D1 set. A failed request says nothing about the presence of faults. No active tests, fault clearing, airbag requests, ECU programming or tire-size changes are implemented.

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
