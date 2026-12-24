#!/bin/sh
# Installs the Python packages and copies the skill to the Claude Code skill folder. Run: sh install.sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
py=$(command -v python3 || command -v python) || { echo "Python 3.10 or newer is missing."; exit 1; }
"$py" -c 'import sys; sys.exit(sys.version_info < (3, 10))' || { echo "Python 3.10 or newer is needed."; exit 1; }
"$py" -m pip install --disable-pip-version-check -r "$here/requirements.txt"
dst="$HOME/.claude/skills/easyeda-pcb"
if [ -e "$dst" ]; then
    old="$HOME/.claude/skills-backup/easyeda-pcb-$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$(dirname "$old")" && mv "$dst" "$old" && echo "The earlier version was kept in $old"
fi
mkdir -p "$(dirname "$dst")" && cp -r "$here/skills/easyeda-pcb" "$dst"
echo "Skill installed in $dst"
"$py" -X utf8 "$dst/scripts/doctor.py"
