#!/usr/bin/env bash
# Locate the kaggle CLI and credentials in WSL (names only, no values).
echo "user: $(whoami) home: $HOME"
echo "--- interactive-shell lookup"; bash -ic 'command -v kaggle; type kaggle' 2>/dev/null | tail -3
echo "--- filesystem search"; find "$HOME" /usr/local /opt -maxdepth 6 -name kaggle -type f 2>/dev/null | head
echo "--- python modules"; for p in python3 "$HOME"/*/bin/python "$HOME"/.*/bin/python; do [ -x "$p" ] && "$p" -c "import kaggle,sys;print(sys.executable, kaggle.__file__)" 2>/dev/null; done
echo "--- credential locations (exist?)"
for f in ~/.kaggle/kaggle.json ~/.kaggle/access_token ~/.config/kaggle/kaggle.json; do [ -e "$f" ] && echo "present: $f (perm $(stat -c %a "$f"))"; done
grep -l "KAGGLE_" ~/.bashrc ~/.profile ~/.bash_profile 2>/dev/null | sed 's/^/KAGGLE_ referenced in: /'
