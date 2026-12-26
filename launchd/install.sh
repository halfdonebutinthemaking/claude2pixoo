#!/bin/sh
# Install (or reinstall) a LaunchAgent that pushes Claude token usage to the
# Pixoo every N minutes.
#   ./launchd/install.sh [IP] [MINUTES] [METRIC]
#   ./launchd/install.sh uninstall
set -eu

LABEL=claude2pixoo.usage
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG="$HOME/Library/Logs/pixoo64-usage.log"
PROJECT="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$PROJECT/.venv/bin/pixoo64"
DOMAIN="gui/$(id -u)"

launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true

if [ "${1:-}" = "uninstall" ]; then
    rm -f "$PLIST"
    echo "Removed $LABEL"
    exit 0
fi

IP="${1:-${PIXOO_IP:-192.168.2.158}}"
MINUTES="${2:-10}"
METRIC="${3:-total}"

[ -x "$BIN" ] || (cd "$PROJECT" && uv sync)

cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key><string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>$BIN</string>
        <string>--ip</string><string>$IP</string>
        <string>usage</string>
        <string>--metric</string><string>$METRIC</string>
    </array>
    <key>WorkingDirectory</key><string>$PROJECT</string>
    <key>StartInterval</key><integer>$((MINUTES * 60))</integer>
    <key>RunAtLoad</key><true/>
    <key>ProcessType</key><string>Background</string>
    <key>LowPriorityIO</key><true/>
    <key>StandardOutPath</key><string>$LOG</string>
    <key>StandardErrorPath</key><string>$LOG</string>
</dict>
</plist>
EOF

launchctl bootstrap "$DOMAIN" "$PLIST"
echo "Installed $LABEL: every $MINUTES min -> $IP ($METRIC). Log: $LOG"
