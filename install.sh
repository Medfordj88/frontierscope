#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
target="$HOME/.local/opt/frontierscope"
apps="$HOME/.local/share/applications"
mkdir -p "$target" "$apps"
if ! python3 -m venv "$target/venv"; then
    echo 'On Zorin, install python3-venv with sudo apt install python3-venv and run this command again.' >&2
    exit 1
fi
"$target/venv/bin/python" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt
if [[ "$PWD" != "$target" ]]; then
    cp Frontier-4S021-Signal-Guide.html stationary.py app.py backup_tab.py rom_backup.py test_backup.py tires.py test_tires.py active.py active_tab.py evidence.py test_active.py review.py test_review.py lab.py discovery.py virtual_ecu.py drivetrain.py mode6.py truck_run.py probe.py consult.py history.py references.py visuals.py test_scope.py test_discovery.py arrow.svg mark.svg requirements.txt README.md CODEX_HANDOFF.md "$target/"
    mkdir -p "$target/tools"
    cp tools/INSPECTION.md tools/inventory.csv tools/get_tools.py "$target/tools/"
fi
cd "$target"
echo 'Running offline tests. This can take a minute…'
QT_QPA_PLATFORM=offscreen "$target/venv/bin/python" -m unittest -q 2>&1 | sed -u '/^This plugin does not support propagateSizeHints()$/d'
cat > "$apps/frontierscope.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=FrontierScope
Comment=Read-only DDL1 monitor and drive recordings
Exec="$target/venv/bin/python" "$target/app.py"
Icon=$target/mark.svg
Terminal=false
Categories=Utility;
EOF
echo 'Installed. Launch FrontierScope from the applications menu.'
if [[ "${1:-}" != --no-launch ]]; then
    exec "$target/venv/bin/python" "$target/app.py"
fi
