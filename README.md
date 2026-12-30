<h1 align="center">Folio</h1>

<p align="center">A keyboard-driven file browser for the macOS terminal.</p>

<p align="center">
  <a href="https://lab.widaryanto.com/folio/"><img src="docs/folio.gif" width="55%" alt="Folio opens a photography folder, switches to a grid, changes themes and filters for Coast.jpg"></a>
</p>

<p align="center">
  <a href="https://lab.widaryanto.com/folio/"><strong>Try the live demo</strong></a>
  · <a href="#themes">Browse 23 themes</a>
  · <a href="#run-in-a-terminal">Install Folio</a>
  · <a href="#keyboard-shortcuts">Shortcuts</a>
</p>

## Themes

![Three Folio windows cycle through the light, dark, and premium themes](docs/themes.svg)

Press **Tab** to cycle through themes or **Shift + Tab** to go back.

| Light | Dark | Premium layouts |
| --- | --- | --- |
| Lilac | Ink | Atelier · Numbered index |
| Coast | Lagoon | Signal · Permissions first |
| Cobalt | Midnight | Nocturne · File type and size |
| Petal | Ember | Blueprint · Three-digit index |
| Citrus | Moss | Sakura · Compact size column |
| Fern | Mulberry |  |
| Clay | Amber |  |
| Graphite | Glacier |  |
| Orchid | Carbon |  |

All 23 themes are included. Launch one by name with the `f` shortcut.

```sh
f --theme midnight
f --theme atelier ~/Documents
```

Set `FOLIO_THEME=midnight` in your shell to make Midnight your default.

## Run in a terminal

Use Python 3.10 or later. Folio uses the standard library.

```sh
python3 folio.py ~/Documents
python3 folio.py -g ~/Downloads
```

To install the shortcut, double-click **Install Folio.command** on macOS. The installer copies the script to `~/.local/bin/f` and opens Documents. It backs up and replaces the original and 23-theme Folio releases and leaves unrelated commands untouched. If that directory is on your PATH, run `f` from Zsh or Fish. Otherwise use `~/.local/bin/f`.

Exiting returns you to the original working directory.

## Keyboard shortcuts

| Key | Action |
| --- | --- |
| ↑ ↓ | Move the selection |
| Enter | Enter a folder or open a file in its default app |
| Space | Quick Look |
| Backspace | Remove a filter character or go to the parent folder |
| ← → | Navigate folders in list view or columns in grid view |
| Ctrl G | Switch between the list and grid |
| Tab | Next theme. Shift + Tab goes back |
| Ctrl H | Toggle hidden files |
| Ctrl R | Refresh |
| Esc | Clear the filter or exit |

## Try it in a browser

Download [Folio.html](Folio.html) and open it locally. The demo starts with sample files. Choose **Open folder** to browse files you select on your device. The page makes no network requests. The browser picker omits empty directories and filesystem permissions. Browser previews support images, text, audio and video.

## Resizing in Rex

Folio reads the current terminal size when you split, zoom or resize a pane. It drops metadata columns as space runs out. At 16–26 columns or 4–7 rows, it keeps the path or filter, selected item and status visible. Below 16 columns or 4 rows, enlarge the pane to continue browsing.

Quick Look runs separately so Folio can repaint while a preview is open. [Read the resize audit](RESPONSIVENESS.md) for the test cases and remaining manual checks.

## Development

Run `python3 -m unittest -v` on macOS. Tests cover navigation, filtering, both layouts and terminal cleanup. Open and Quick Look calls are mocked. Run `python3 preview.py` to generate a static preview of the terminal themes using sample data.
