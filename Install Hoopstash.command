#!/bin/sh
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then python3 app/install.py; else echo "Hoopstash needs Python 3. In Terminal run:  xcode-select --install   then open this again."; fi
echo
printf "Press Return to close. "; read -r _
