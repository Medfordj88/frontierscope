# FrontierScope 0.4 desktop Docker handoff

## Task for desktop Codex

Set up this project locally on John's Zorin desktop, leave the dedicated development container running after verification and report what passed. This package contains the full project. Do not modify other Compose projects or the existing native application.

1. Use ~/Projects/frontierscope as the working copy. If extracting ~/Downloads/FrontierScope.zip, its top-level directory is frontierscope. Inspect the target first. If it already exists, compare files and preserve edits. Keep the ZIP as a backup.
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

4. Verify that the service named dev stays running, its source mount at /workspace points to this project and is read-only, and no host port or serial device is mapped. The baseline suite has 33 tests. If one fails, run ./dev verify for a verbose log, diagnose the first failure, fix project-local problems and rerun ./dev up. Never report a successful build from a configuration check alone.
5. If a local Wayland desktop session is available, smoke-test ./dev gui without USB. Confirm the window opens, demo works and no simulated ECU connection turns the indicator green. Close the GUI after checking. If this is an SSH session without a display, report that the GUI check is pending.
6. Return the project path, service status, test count, GUI result and any issue left. When a step requires John to run a command, give a paste-ready block and explicitly ask him to send the output. Keep the summary short.

## Scope and architecture

- Docker uses a Python 3.12 image, PySide6 Essentials 6.12.1 and pyserial 3.5. Compose runs the workspace with networking disabled. The desktop source is edited on the host. Changes appear in the container on the next Python invocation. Rerun ./dev up after dependency or Dockerfile edits.
- ./dev up runs the tests in a persistent, otherwise idle service. ./dev verify, ./dev shell, ./dev gui, ./dev live and ./dev probe start separate temporary containers. ./dev down removes the development service. This is a Qt desktop application. No web server, reverse proxy or tunnel is required.
- app.py implements Qt views, worker threads and status lights. consult.py contains DDL1 framing, register conversion and simulation. probe.py checks the engine handshake. history.py manages SQLite recordings. test_scope.py uses virtual serial ports and offscreen Qt. See tools/INSPECTION.md for the Windows software analysis. The optional downloader is unrelated to setup.
- Source preparation checks covered the native Linux test suite, Dockerfile parsing and Compose rendering. Desktop image build, container execution, Wayland and physical adapter results need independent verification. Do not claim truck communication based on the tests.

## Truck work is separate

The laptop previously detected an FT232R on /dev/ttyUSB0 with dialout access. The older burst handshake got no ECU response. The new paced timing waits 280 ms and 70 ms between the three bytes. Its effect on this truck is unverified. Preserve engine EF → 10 and ED → 12 handling, separate transmission EA handling, demo isolation and the read-only protocol.

Do not run live vehicle commands as part of the desktop setup. For later hardware work, use the local Linux Docker Engine on whichever machine physically has the cable. A laptop USB device is unavailable to the desktop through an ordinary SSH tunnel. With the correct adapter confirmed, parked, ignition on and engine off, close other diagnostic tools first. The next requested diagnostic would be ./dev probe /dev/ttyUSB0 --timing paced. Ask John for its entire timestamped output. No programming, tire calibration, active tests or fault clearing are part of this task.
