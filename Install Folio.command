#!/bin/zsh -f
set -eu
cd "${0:A:h}"
dest="$HOME/.local/bin/f"
mkdir -p "$HOME/.local/bin"
python3 -B folio.py --help >/dev/null
if [[ -f "$dest" && ! -L "$dest" && $(shasum -a 256 "$dest" | cut -d ' ' -f 1) == (71b57684b9dc0d7ab5d2faf9efd3e9132ec518bc3ab1e509fe617dcfafd83726|ed2cb7adbd1747674a6b025938331563fd98c0066f6529e3b1a0e71771860822) ]]; then
  backup=$(mktemp "$dest.before-resize.XXXXXXXX")
  cp -p "$dest" "$backup"
  install -m 755 folio.py "$dest"
  echo "Updated Folio. Previous version saved to $backup"
elif [[ -e "$dest" || -L "$dest" ]]; then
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
