#!/bin/zsh -f
set -eu
cd "${0:A:h}"
dest="$HOME/.local/bin/f"
mkdir -p "$HOME/.local/bin"
python3 -B folio.py --help >/dev/null
if [[ -e "$dest" || -L "$dest" ]]; then
  if [[ -L "$dest" ]] || ! cmp -s folio.py "$dest"; then
    echo "Kept existing $dest. Run $PWD/folio.py directly."
    exit 1
  fi
else
  cp -n folio.py "$dest"
  chmod +x "$dest"
fi
echo 'Folio is ready. Run f -g for columns or f for a list in Rex or press Esc to close this preview.'
exec "$dest" -g "$HOME/Documents"
