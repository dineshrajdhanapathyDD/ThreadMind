#!/usr/bin/env bash
# Wider read-only search for a kaggle install and credential files in WSL (names only).
echo "users with homes:"; ls -1 /home
echo "--- kaggle executables anywhere (excluding /mnt, /proc)"
find / -xdev \( -path /proc -o -path /mnt -o -path /sys \) -prune -o -name kaggle -type f -print 2>/dev/null | head
echo "--- kaggle credential files anywhere"
find / -xdev \( -path /proc -o -path /mnt -o -path /sys \) -prune -o \( -name kaggle.json -o -name access_token \) -print 2>/dev/null | head
echo "--- pipx"; command -v pipx && pipx list 2>/dev/null | head
echo "--- bash history mentions (count only)"; for h in /home/*/.bash_history /root/.bash_history; do [ -r "$h" ] && echo "$h: $(grep -c kaggle "$h")"; done 2>/dev/null
