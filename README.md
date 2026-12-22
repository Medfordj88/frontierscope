# FrontierScope 0.4 • Linux technical preview

An independent desktop reader for a possible Nissan DDL1 setup on a 2000 Frontier XE KA24DE. The application and serial emulator have been tested together. No physical cable, truck or Nissan control unit has been tested. Engine and automatic transmission are separate experimental profiles. A connector shape, year or successful handshake alone cannot confirm the protocol or channel mapping.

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
| ./dev probe /dev/ttyUSB0 | Send the paced, handshake-only engine check, then exit |
| ./dev down | Remove the persistent development container and keep the files |

GUI and USB commands use separate containers. Run them on the computer that has the display or USB device. Use a normal local Wayland terminal with the standard Linux Docker Engine. Remote daemons, Docker Desktop VMs and rootless UID remapping may require a different setup. The base service gets neither a display socket nor the adapter. The GUI shares one Wayland socket. The two hardware commands add the selected character device and its numeric group. A /dev/serial/by-id link is accepted. Relaunch after unplugging or changing the adapter.

The development app stores its recordings and settings in ~/.local/share/frontierscope-dev/frontierscope by default. Save CSV and log exports under /data in the GUI to keep them under ~/.local/share/frontierscope-dev on the host. A custom XDG_DATA_HOME moves that parent directory. The offline container lacks a desktop file manager and browser. Open exported files and online manual links on the host. The native installation keeps its own data.

Read the first connection instructions before using hardware. Close other serial applications before a probe. Running ./dev probe sends a diagnostic request immediately. It accepts --address ED or EF and --timing paced, burst or sync. The GUI and probe can run without the persistent service.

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

To update from 0.1, 0.2 or 0.3, close the older app and run the installer from the newly extracted folder. It reuses the existing data directory.

## Engine timing in 0.4

The GUI and probe now default to Paced. Open Serial log → Engine timing to change this before a connection. The low-level Interface.initialize API retains burst as its default for older scripts. Pass timing="paced" there to use the new behavior.

- Paced sends FF, waits 280 ms, sends FF, waits 70 ms, then sends the address. It gives each address one 1.30 second reply window.
- Sync + paced first sends the DDL1 stop-stream request 30 and accepts CF or one second of silence. It waits 100 ms after CF. Use this only with a confirmed DDL1 interface and no active diagnostic sessions or active tests. A stop can interrupt another session.
- Burst (0.3) sends all three bytes together and tries each address up to twice with a 0.55 second window per attempt. Transmission keeps this mode.

These are host timings. USB buffering may change the actual spacing. Comparing modes also changes the reply window and retry count. Success alone cannot prove which change helped.

The extracted release includes [inspection findings and optional Windows package retrieval](tools/INSPECTION.md). The helper is separate from app installation. FrontierScope does not need any of the Windows programs.

## Finding the engine controller

With the correct cable selected, Engine → Auto ID → Find ECU checks the two documented engine candidates. It tries FF FF EF (expects 10), then FF FF ED (expects 12) only on silence. A valid reply ends discovery immediately. Wrong bytes, including echoes, stop the check and appear in Serial log. This is a limited search. It does not sweep unrelated modules. ED is documented on another US Nissan and remains unverified on your Frontier. Select ID EF or ID ED to isolate either address. The Transmission profile only tries EA and skips the engine part-number query.

After an engine handshake, Find ECU attempts a read-only D0 identification request. Serial log → Part number format defaults to Auto and accepts both standard 22-byte and late 32-byte responses. The Late / Z32 setting requires 32 bytes. This implements the reported longer response format, with no claim of full Nissan DataScan equivalence. A readable final five-character suffix is shown with the conventional engine prefix. Verify against the actual label. The log keeps the raw bytes.

Find ECU is a one-shot check. Yellow after it closes the serial port is expected. Read the result above the trace and use Copy log to share it. Connect and Read stored codes use the same address selection independently, without requesting a part number. Even if D0 fails, try RPM only if the initial handshake succeeded.

### Terminal alternative after installation

Close the app and any other serial tools before running the following with your actual port and ignition on, engine off.

    cd ~/.local/opt/frontierscope
    venv/bin/python probe.py /dev/ttyUSB0 --timing paced --handshake-only

Omit --handshake-only to also request the part number. Timing options are paced, sync and burst.

For a single address and no part-number query, add `--address ED --handshake-only`. The terminal check returns 0 for success, 1 for a connection or transport error and 2 for a successful handshake followed by an unsupported or malformed identification response.

## First connection

1. Open the app with no cable to explore Demo. Switch the module, change a gauge with its dropdown, and click channel rows to remove or add up to three traces. Each line scales independently. The bars are display ranges, not limits. Use the cursor to read numeric values.
2. Confirm the vehicle's diagnostic socket and your adapter model. Use only a matching Nissan DDL1 serial interface with clock and electrical conversion. A bare USB serial adapter, generic ELM327 or J2534 dongle is not supported. Do not force connectors or improvise wiring. The 2000.5 manual describes CONSULT-II and GST connections. Check your production version before assuming a 14-pin lead fits.
3. Park securely, set the parking brake and connect with ignition off. Turn ignition on with engine off. Close any other application using the cable. Click Refresh and select the port that appeared with the adapter. The app does not send anything on launch or Refresh.
4. Select Engine, Auto ID, Find ECU. If a handshake succeeds, choose RPM only and Connect. Look for LIVE and 0 rpm with the engine off. A dash means no data. Stop and save the Serial log. Repeat with All channels if the first check succeeds. Compare plausible readings with independent instruments before relying on the profile. If using a running engine, work outdoors away from enclosed spaces. Never operate the laptop while driving.
5. Stop before switching modules. Try Transmission separately if equipped. RPM only for this module refers to the engine speed reported by the TCM. The raw TCC solenoid command cannot tell you actual clutch slip or prove engagement. ATF sensor volts are not a temperature. Gear is a generic register conversion. This version does not measure turbine speed.
6. Fault codes reads one D1 response from the selected module. It preserves the bytes, with tentative legacy pair formatting for the engine. It cannot retrieve all OBD-II P-codes, clear codes, perform active tests, program modules or run CONSULT-II/III Plus. Do not interpret a failed read as a clean scan.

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

Reference compares one live or replayed DDL1 engine sample to selected values from the 2000.5 KA24DE manual, EC 116–117. Verify the manual edition and operating conditions first. The app requires reported zero road speed and, for warm checks, coolant above 158 °F. Screening windows of 450–1,100 rpm for idle and ±100 rpm at the other test speeds are software filters, not Nissan tolerances. Approximate values get no pass/fail label. Timing and sensor conversions depend on the controller. A highlighted value calls for verification.

Data stays under ~/.local/share/frontierscope or the equivalent XDG data directory. Close the app before copying that folder for backup. To uninstall, remove ~/.local/opt/frontierscope and ~/.local/share/applications/frontierscope.desktop. Your recordings remain.

## Technical references

The read-only transport uses 9600 8N1 and checks initialization, command echoes and payload lengths. The transmission profile assumes an inverted EA acknowledgement and the same 5A query framing as engine monitoring. This is an unverified compatibility assumption. No vehicle write routines are included.

- [CONSULT protocol, issue 7](https://clara.nz/docs/cars/Nissan/Consult%20%28Diagnostics%20Interface%29/Consult-Protocol-specification-issue-7.pdf)
- [Generic ECU and A/T register tables, version 2](https://www.plmsdevelopments.com/images_ms/Generic_Nissan_ECU_Sensor_or_Data_register_table_Ver_2.pdf)
- [Frontier 2000.5 engine controls](https://www.nicoclub.com/service-manual?fsm_download=Frontier%2F2000.5%2Fec.pdf#page=116)
- [Frontier 2000.5 general information](https://www.nicoclub.com/service-manual?fsm_download=Frontier%2F2000.5%2Fgi.pdf#page=39)

- [ECUTalk change 115, ED fallback](https://ecutalk.com.au/versionhistory.aspx)
- [1999 Maxima DDL1 register notes, ED and extended ID](https://pccar.ru/attachment.php?attachmentid=19893&d=1294851871)
- [Nissan DataScan I settings, pages 4–5](https://nisscan.com/NDSI/download/Nissan_Datascan_User_Manual_1.0.pdf#page=5)
