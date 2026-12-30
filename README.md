# Folio

Folio is a keyboard-driven macOS file browser. Browse a detailed list or compact columns, filter by name, and press Space to preview a file with Quick Look.

![Folio opens a photography folder, switches from list to grid, changes themes and filters for Coast.jpg](docs/folio.gif)

[Try Folio in your browser](https://lab.widaryanto.com/folio/) · [Explore all 23 themes](#themes)

## Run in a terminal

Use Python 3.10 or later. Folio uses the standard library.

```sh
python3 folio.py ~/Documents
python3 folio.py -g ~/Downloads
```

To install the shortcut, double-click **Install Folio.command** on macOS. The installer copies the script to `~/.local/bin/f` and opens Documents. It backs up and replaces the original and 23-theme Folio releases and leaves unrelated commands untouched. If that directory is on your PATH, run `f` from Zsh or Fish. Otherwise use `~/.local/bin/f`.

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

## Themes

Use `f --theme midnight` to start with a specific palette or set `FOLIO_THEME=midnight` in your shell. The web demo offers the same 23 themes in the theme menu.

| Light | Dark |
| --- | --- |
| Lilac | Ink |
| Coast | Lagoon |
| Cobalt | Midnight |
| Petal | Ember |
| Citrus | Moss |
| Fern | Mulberry |
| Clay | Amber |
| Graphite | Glacier |
| Orchid | Carbon |

The five [premium designs](https://www.figma.com/design/M8HRJQkRoMlpa41nMv2OAA/Folio-Terminal-Theme?node-id=10-2) are included. They change the list layout as well as the colors.

| Launch | List style |
| --- | --- |
| `f --theme atelier` | Numbered rows, dates first, warm paper and cobalt |
| `f --theme signal` | Permissions first, lime selection on charcoal |
| `f --theme nocturne` | File types and sizes, champagne on plum |
| `f --theme blueprint` | Three-digit index, cyan on drafting blue |
| `f --theme sakura` | Compact size column, cherry blossoms on blush |

[View the editable theme collection in Figma](https://www.figma.com/design/M8HRJQkRoMlpa41nMv2OAA/Folio-Terminal-Theme?node-id=5-2)

Exiting returns you to the shell in the original working directory.

## Try it in a browser

Download [Folio.html](Folio.html) and open it locally. The demo starts with sample files. Choose **Open folder** to browse files you select on your device. The page makes no network requests. The browser picker omits empty directories and filesystem permissions. Browser previews support images, text, audio and video.

## Resizing in Rex

Folio reads the current terminal size when you split, zoom or resize a pane. It drops metadata columns as space runs out. At 16–26 columns or 4–7 rows, it keeps the path or filter, selected item and status visible. Below 16 columns or 4 rows, enlarge the pane to continue browsing.

Quick Look runs separately so Folio can repaint while a preview is open. [Read the resize audit](RESPONSIVENESS.md) for the test cases and remaining manual checks.

## Development

Run `python3 -m unittest -v` on macOS. Tests cover navigation, filtering, both layouts and terminal cleanup. Open and Quick Look calls are mocked. Run `python3 preview.py` to generate a static preview of the terminal themes using sample data.
