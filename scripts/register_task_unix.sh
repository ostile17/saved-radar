#!/usr/bin/env bash
# Pianifica il run settimanale (lunedì alle 09:30) su macOS (launchd) o Linux (cron).
#   Registrare: bash scripts/register_task_unix.sh
#   Rimuovere:  bash scripts/register_task_unix.sh --remove
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
LOG="$ROOT/data/logs/scheduler.log"
LABEL="com.saved-radar"
PLIST="$HOME/Library/LaunchAgents/${LABEL}.plist"
MARKER="# Saved-Radar"
OS="$(uname -s)"
ACTION="${1:-}"

if [ "$ACTION" != "--remove" ] && [ ! -x "$PY" ]; then
    echo "Ambiente Python mancante: $PY. Segui prima l'installazione nel README." >&2
    exit 1
fi
mkdir -p "$ROOT/data/logs"

xml_escape() { printf '%s' "$1" | sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g' -e 's/>/\&gt;/g'; }
# In crontab il carattere % va protetto, altrimenti diventa un a capo.
cron_quote() { printf '%q' "$1" | sed -e 's/%/\\%/g'; }

write_plist() {
    mkdir -p "$(dirname "$PLIST")"
    # Il PATH di adesso: launchd ne usa uno ridotto, in cui ffmpeg e claude non si trovano.
    cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key><string>${LABEL}</string>
    <key>ProgramArguments</key>
    <array>
        <string>$(xml_escape "$PY")</string>
        <string>$(xml_escape "$ROOT/run.py")</string>
    </array>
    <key>WorkingDirectory</key><string>$(xml_escape "$ROOT")</string>
    <key>EnvironmentVariables</key>
    <dict><key>PATH</key><string>$(xml_escape "$PATH")</string></dict>
    <key>StandardOutPath</key><string>$(xml_escape "$LOG")</string>
    <key>StandardErrorPath</key><string>$(xml_escape "$LOG")</string>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Weekday</key><integer>1</integer>
        <key>Hour</key><integer>9</integer>
        <key>Minute</key><integer>30</integer>
    </dict>
</dict>
</plist>
EOF
}

crontab_without_job() { crontab -l 2>/dev/null | grep -v -F "$MARKER" || true; }

case "$OS" in
Darwin)
    launchctl unload "$PLIST" 2>/dev/null || true
    if [ "$ACTION" = "--remove" ]; then
        rm -f "$PLIST"
        echo "Pianificazione rimossa."
        exit 0
    fi
    write_plist
    launchctl load -w "$PLIST"
    echo "Pianificato: ogni lunedì alle 09:30. Per eseguirlo subito: launchctl start ${LABEL}"
    ;;
Linux)
    if [ "$ACTION" = "--remove" ]; then
        crontab_without_job | crontab -
        echo "Pianificazione rimossa."
        exit 0
    fi
    JOB="30 9 * * 1 cd $(cron_quote "$ROOT") && PATH=$(cron_quote "$PATH") $(cron_quote "$PY") run.py > $(cron_quote "$LOG") 2>&1 $MARKER"
    { crontab_without_job; echo "$JOB"; } | crontab -
    echo "Pianificato: ogni lunedì alle 09:30. Verifica con: crontab -l"
    ;;
*)
    echo "Sistema non supportato: $OS. Su Windows usa scripts\\register_task.ps1" >&2
    exit 1
    ;;
esac
echo "Il computer deve essere acceso all'orario del run."
