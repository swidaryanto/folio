# Folio terminal resize audit

Tested on macOS with Python pseudo-terminals. The screenshot showed a partially painted pane and visible arrow escape sequences. The screenshot alone does not identify the exact trigger.

| Check | Finding and change |
| --- | --- |
| Stale shell dimensions | With COLUMNS=80 and LINES=24, resizing from 80×24 to 124×60 without input redrew zero rows in the installed three-theme build and all 60 rows in the fix within a 500 ms observation window. Folio reads the live PTY and checks every 50 ms while idle. |
| Partial keyboard input | The input decoder now waits for a split escape sequence and accepts modified arrow keys. The tests send ESC plus an opening bracket, wait 20 ms, then send B. |
| Preview blocking and echo | The old launcher restored cooked mode and waited for Quick Look. Folio now keeps raw input and starts the helper separately with no terminal input. A delayed helper test verifies echo stays off and resizing and navigation work while it runs. |
| Small splits | Short or narrow panes hide metadata and the expanded footer. Below 16×4 the app shows a size hint and retains selection. |
| Grid performance | Grid labels and their measured maximum width are computed when the file list changes. Resizing and navigation reuse the measurements. |
| Upgrade | Tested the installer in temporary home directories with copies of both prior releases. Each backup matched the old file, the new preview opened in Sakura, and a different executable named f was left alone. |

## Coverage

Run `python3 -B -m unittest -v`. The split-pane test checks 23 themes × 2 layouts × 12 sizes, including long filenames and wide characters. It verifies row count, line width, selection visibility and preservation. Separate tests exercise rapid changes, empty filters, grid and list navigation, and restoring terminal settings after exit.

Sizes in columns × rows, in test order

```
80×24  124×60  40×12  26×7  16×4  24×60
120×4  27×8    52×11  60×9  64×16 180×48
```

## Remaining visual check

The live Rex window and native Quick Look UI were unavailable in the test environment. In Rex, run `f --theme coast ~/Documents`, filter the list, then split, resize and zoom the pane. Confirm the selected file stays visible, the footer follows the bottom edge and the background fills the new width. Press Space and repeat with Quick Look open. Return focus to Rex and check that arrow keys move selection without printing escape sequences. Repeat in the grid with Ctrl G.
