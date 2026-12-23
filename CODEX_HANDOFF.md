# FrontierScope 0.11.1 desktop Docker handoff

## Task for desktop Codex

Set up this project locally on John's Zorin desktop, leave the dedicated development container running after verification and report what passed. This package contains the full project. Do not modify other Compose projects or the existing native application.

1. Use the existing ~/Projects/frontierscope checkout if it points to Medfordj88/frontierscope. Check git status and preserve local work. With a clean checkout run the following. If already on the branch, check for a fast-forward update. For a fresh clone use `git clone --branch frontier-0.11.1 https://github.com/Medfordj88/frontierscope.git ~/Projects/frontierscope`. For a source ZIP use its extracted directory directly and skip Git commands.

```bash
cd ~/Projects/frontierscope
git fetch origin
git switch frontier-0.11.1
git merge --ff-only origin/frontier-0.11.1
```

2. Check the local Docker context, client and server, Compose v2 and any existing project named frontierscope-dev. Confirm there is no unrelated project using that name. Run as the desktop account. Do not change daemon permissions, publish ports or connect the adapter to complete this setup.
3. Run the following commands from the project directory, stopping on a failure. If extraction lost execute permissions, run chmod +x dev.

```bash
docker context show
docker version
docker compose version
docker compose ls -a
./dev config
./dev up
./dev status
docker compose -p frontierscope-dev -f compose.yaml exec -T dev python -c 'import sys, PySide6, serial; print(sys.version, PySide6.__version__, serial.VERSION)'
```

4. Verify that the service named dev stays running, its source mount at /workspace points to this project and is read-only, and no host port or serial device is mapped. The baseline suite has 111 tests. If one fails, run ./dev verify for a verbose log, diagnose the first failure, fix project-local problems and rerun ./dev up. Never report a successful build from a configuration check alone.
5. If a local Wayland desktop session is available, smoke-test ./dev gui without USB. Confirm the window opens, demo works and no simulated ECU connection turns the indicator green. Choose Recordings → Load truck run twice. Check that a single capture session shows 900 samples, two revs and 0 mph. Open Registers and check the 24 accepted probes in the capture column. Check the offline OBD-II example in README.md. In Discovery run the indoor test. Check that 13.5 ranks first and the vehicle light stays below green. Inspect the virtual ECU request log. Close the GUI after checking. If this is an SSH session without a display, report that the GUI check is pending.
6. Return the project path, service status, test count, GUI result and any issue left. When a step requires John to run a command, give a paste-ready block and explicitly ask him to send the output. Keep the summary short.

## Scope and architecture

- Docker uses a Python 3.12 image, PySide6 Essentials 6.12.1 and pyserial 3.5. Compose runs the workspace with networking disabled. The desktop source is edited on the host. Changes appear in the container on the next Python invocation. Rerun ./dev up after dependency or Dockerfile edits.
- ./dev up runs the tests in a persistent, otherwise idle service. ./dev verify, ./dev shell, ./dev gui, ./dev live and ./dev probe start separate temporary containers. ./dev down removes the development service. This is a Qt desktop application. No web server, reverse proxy or tunnel is required.
- app.py implements Qt views, worker threads and status lights. consult.py contains DDL1 framing, register conversion and simulation. probe.py checks the engine handshake, ID, register support or a fixed sample count. truck_run.py holds de-identified ECU data. mode6.py interprets pasted non-CAN results without serial access. history.py manages SQLite recordings. test_scope.py uses virtual serial ports and offscreen Qt. See tools/INSPECTION.md for the Windows software analysis. The optional downloader is unrelated to setup.
- Preparation checks cover native Linux installation, virtual serial ports and offscreen Qt. Verify the Docker build and real Wayland display locally. No truck or USB device is needed for desktop setup.

## Later hardware verification

The Zorin laptop saw FTDI 0403:6001 on /dev/ttyUSB0. Windows tests with the same adapter showed ED → 12 with and without leading zeros. The DataScan capture returned a 32-byte ID ending 4S021 and the RPM + speed stream. EA was silent. Keep the 14-pin reader read-only and separate from OBD-II. Preserve raw bytes where bit assignments are uncertain. Keep packet captures and vehicle identifiers out of Git.

Version 0.5 connected on Zorin, returned 24 accepted register probes and captured 1,442 stationary samples across 10 live channels. No switch bytes were recorded in that session. Use the new Transmission tab for the ED stream described in README.md. drivetrain.py estimates a forward ratio and compares raw bit states across RPM bands. Keep TCC explicitly unmapped until verified independently. Check new stream sizes on real hardware later. Live ELM327 support is pending.


## Discovery verification

The virtual engine in virtual_ecu.py uses Linux pseudo-terminals or a Windows com0com pair. lab.py keeps simulation controls and actual hardware capture separate. discovery.py compares OFF and ON samples from one session. The standard indoor test never opens a physical port. The Windows device guard has mocked tests only. Verify Windows operation separately with a virtual pair if available. Do not pass a physical adapter to the helper. The PTY path is visible inside the same container only, so use native Linux for a second app on the host. The new code has no flashing, fault clearing or live active-test functionality.

## Offline drive review

review.py imports one engine session at a time, analyzes all samples and builds the synthetic drive. app.py runs that work in a thread with its own SQLite connection and displays DriveReview. test_review.py covers CSV rollback, simulation labels, sensor gaps, RPM changes, polarity and false positives. Use Recordings → Demo drive, then Replay event. Check the dashed marker and the simulated byte 21 bit 2. No production byte assignment is implied. Test actual sessions with Review or Import CSV. Keep recordings outside Git.


## Active tests

The 0.9 tab runs a private in-memory model. active.py holds seven generic encoders and six UI-only previews. active_tab.py isolates simulation and exports from session history. evidence.py inspects narrowly formatted, local USBPcap recordings. The virtual ED responder in virtual_ecu.py can echo probes and log single-client requests on a verified virtual endpoint. No activation call belongs to consult.Interface. Keep reset, output overrides and unknown IDs away from the real serial path. Preserve 8C and 8D as unknown. No physical activation, cancellation or fail-safe was demonstrated by the existing 14 probes. See README for the supporting references and offline test steps.

## Tire correction

tires.py provides tire geometry, the editable dialog and a display.ini preference. The engine Monitor can add tire_mph alongside mph. Keep PROFILES and captured samples unchanged. Never apply the display ratio again to the raw speed in drivetrain.py or review.py. test_tires.py checks geometry, input and persistence. test_scope.py exercises a restart, recording, paused replay and transmission separation.

## Read-only C9 acquisition

Use ECU Backup → Test offline with the default 64 KiB selection. Expect a SIMULATION folder, a matching fixture and no green hardware light. The worker in backup_tab.py isolates the test on a private PTY. rom_backup.py requires Engine ED and a 32-byte D0 response ending in 4S021 before C9 reads. Keep the negative acknowledgment and echo checks, two passes, partial files and no-write boundary. No production capture demonstrates C9 support yet. A matching C9 window cannot establish physical firmware coverage. Keep captures, manifests and identity data outside Git.
