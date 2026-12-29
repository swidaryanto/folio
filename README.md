# Folio

Folio is a keyboard-driven macOS file browser. Browse a detailed list or compact columns, filter by name, and press Space to preview a file with Quick Look.

## Run in a terminal

Use Python 3.10 or later. Folio uses the standard library.

```sh
python3 folio.py ~/Documents
python3 folio.py -g ~/Downloads
```

To install the shortcut, double-click **Install Folio.command** on macOS. The installer copies the script to `~/.local/bin/f` and opens Documents. It leaves an existing, different command untouched. If that directory is on your PATH, run `f` from Zsh or Fish. Otherwise use `~/.local/bin/f`.

| Key | Action |
| --- | --- |
| ↑ ↓ | Move the selection |
| Enter | Enter a folder or open a file in its default app |
| Space | Quick Look |
| Backspace | Remove a filter character or go to the parent folder |
| ← → | Navigate folders in list view or columns in grid view |
| Ctrl G | Switch between the list and grid |
| Tab | Cycle through Lilac, Coast and Ink |
| Ctrl H | Toggle hidden files |
| Ctrl R | Refresh |
| Esc | Clear the filter or exit |

Choose a starting theme with `FOLIO_THEME=ink f`. The other values are `coast` and `lilac`. Exiting returns you to the shell in the original working directory.

## Try it in a browser

Download [Folio.html](Folio.html) and open it locally. The demo starts with sample files. Choose **Open folder** to browse files you select on your device. The page makes no network requests. The browser picker omits empty directories and filesystem permissions. Browser previews support images, text, audio and video.

## Development

Run `python3 -m unittest -v` on macOS. Tests cover navigation, filtering, both layouts and terminal cleanup. Open and Quick Look calls are mocked. Run `python3 preview.py` to generate a static preview of the terminal themes using sample data.
