#!/usr/bin/env python3
"""Folio — a read-only terminal browser for macOS."""
import codecs
import os
from pathlib import Path
import re
import select
import stat
import subprocess
import sys
import termios
import time
import tty
import unicodedata as ud

# name, paper, ink, muted, accent, selection, selected ink, rule
THEMES = [
    ("Lilac", "FDFBFF", "302B39", "70677B", "72509B", "EBE1FA", "422662", "E6DFED"),
    ("Coast", "F8FCFB", "203636", "536F70", "066E69", "D4F1EA", "064C49", "D7E8E6"),
    ("Ink", "181923", "E3E5F4", "A3A7C1", "C1B4FF", "393653", "F4F1FF", "34364A"),
    ("Cobalt", "F6F9FF", "192F50", "536681", "2458B0", "DAE8FF", "143578", "D3DFF1"),
    ("Petal", "FFF8FA", "402531", "815668", "A13262", "FADCE8", "6E153E", "EFD9E2"),
    ("Citrus", "FFFBEF", "3A321C", "746138", "905000", "FFE2A2", "553100", "EEE1BB"),
    ("Fern", "F6FAF2", "253525", "556A50", "366727", "DDEEC9", "254616", "DCE6D1"),
    ("Clay", "FFF7F2", "412C25", "805D4E", "A33F20", "FFDBCB", "742407", "EEDCD3"),
    ("Graphite", "FAFAFA", "242527", "65666B", "36404B", "E0E3E7", "181D24", "DFE1E3"),
    ("Orchid", "FCF6FF", "36213F", "735881", "8330AA", "EFD6FF", "51196B", "EBDCF3"),
    ("Lagoon", "092629", "D3F4F2", "8ABBB6", "4CE5CF", "104C4B", "B7FFF6", "24474A"),
    ("Midnight", "101A32", "DEEBFF", "98ADD2", "77B7FF", "203E72", "DDEFFF", "2A3855"),
    ("Ember", "251917", "FFE8DA", "C7A697", "FF915C", "5A2C22", "FFD4B9", "49332C"),
    ("Moss", "16221A", "E2F2DE", "9DB49B", "A7DE7D", "304C2B", "E0FFC6", "334637"),
    ("Mulberry", "271527", "FAE2F1", "C9A2C1", "FF91D0", "602650", "FFDFF2", "482C46"),
    ("Amber", "201C13", "FCF0CF", "BDB095", "FFCC5F", "554019", "FFE8A3", "433B27"),
    ("Glacier", "10242F", "E1F5FF", "96B7C6", "72DBFD", "194759", "C2F5FF", "294652"),
    ("Carbon", "101112", "EDEEF1", "A4A6AC", "F5F6F7", "373A42", "FFFFFF", "313238"),
    ("Atelier", "FAF6EB", "29271F", "71644E", "203FA6", "213FA0", "FFFDF5", "CFC4A9"),
    ("Signal", "101410", "E0EADD", "99AD96", "CBFF36", "C6F937", "101608", "43533A"),
    ("Nocturne", "21131F", "F9EBDB", "CAACBE", "F4CF85", "65304D", "FFE4AE", "88566B"),
    ("Blueprint", "092C61", "ECF7FF", "A5C8ED", "7AF4FA", "B4EAFF", "082A51", "4879AB"),
    ("Sakura", "FFF4F1", "462636", "825165", "A32354", "FFD1DB", "721638", "EAB2BB"),
]

# Path prefix, separator, divider, and ordered metadata columns.
EDITIONS = {
    'Atelier': ('I.  ', ' / ', '─', [(15,'Modified'), (8,'Size')]),
    'Signal': ('[ DIR ]  ', '/', '━', [(11,'Mode'), (8,'Size')]),
    'Nocturne': ('◇  ', ' · ', '═', [(12,'Kind'), (8,'Size')]),
    'Blueprint': ('[ 03 ]  ', ' / ', '┄', [(8,'Size'), (15,'Modified')]),
    'Sakura': ('✿  ', ' › ', '·', [(8,'Size')]),
}
RESET = '\033[0m'


def color(hexcode, bg=False):
    return '\033[%d;2;%d;%d;%dm' % (48 if bg else 38, *bytes.fromhex(hexcode))


def safe(s):
    return ''.join('?' if ud.category(c).startswith('C') else c for c in str(s))


def width(c):
    return 0 if ud.combining(c) else 2 if ud.east_asian_width(c) in 'WF' else 1


def fit(s, n, tail=False):
    s = safe(s)
    if n <= 0:
        return ''
    if sum(map(width, s)) <= n:
        return s.ljust(len(s) + n - sum(map(width, s)))
    result = ''
    for c in (reversed(s) if tail else s):
        if width(c) >= n:
            break
        result += c
        n -= width(c)
    return ('…' + result[::-1] if tail else result + '…') + ' ' * (n - 1)


def size(value):
    for unit in ['B', 'K', 'M', 'G', 'T', 'P']:
        if value < 1024 or unit == 'P':
            return ('%d' % value if unit == 'B' else '%.1f' % value) + unit
        value /= 1024


class Browser:
    def __init__(self, folder, grid=False):
        self.children = []
        self.grid = grid
        self.page = self.stride = 1
        self.style = next((i for i,t in enumerate(THEMES) if t[0].lower() == os.getenv('FOLIO_THEME','').lower()), 0)
        self.hidden = False
        self.notice = ''
        self.entries = []
        self.load(folder)

    def load(self, folder, focus=None):
        try:
            with os.scandir(folder) as it:
                entries = []
                for e in it:
                    try:
                        directory = e.is_dir()
                    except OSError:
                        directory = False
                    entries.append((not directory, e.name))
        except OSError as err:
            if not hasattr(self, 'folder'):
                raise
            self.notice = err.strerror
            return
        self.folder = folder
        self.entries = sorted(entries, key=lambda e:(e[0], e[1].casefold()))
        self.query = ''
        self.filter(focus)

    def filter(self, focus=None):
        self.rows = [e for e in self.entries if (self.hidden or not e[1].startswith('.'))
                     and self.query.casefold() in e[1].casefold()]
        if self.grid:
            self.rows.sort(key=lambda e:e[1].casefold())
            # A resize should only lay out visible cells, even in large folders.
            self.grid_names = [safe(name) + ('' if file else '/') for file, name in self.rows]
            self.longest = max((sum(map(width, name)) for name in self.grid_names), default=0)
        self.index = next((i for i,e in enumerate(self.rows) if e[1] == focus), 0)
        self.top = 0

    def handle(self, key):
        self.notice = ''
        name = self.rows[self.index][1] if self.rows else None
        if key in ('\x03','\x04') or (key == 'esc' and not self.query):
            return False
        if key == 'esc':
            self.query = ''
            self.filter(name)
        elif key == '\x07':
            self.grid = not self.grid
            self.filter(name)
        elif key in ('\t','backtab'):
            self.style = (self.style + (1 if key == '\t' else -1)) % len(THEMES)
        elif key == '\x08':
            self.hidden = not self.hidden
            self.filter(name)
        elif key == '\x12':
            query = self.query
            self.load(self.folder)
            self.query = query
            self.filter(name)
        elif self.grid and key in ('left','right'):
            target = self.index + (self.stride if key == 'right' else -self.stride)
            if 0 <= target < len(self.rows):
                self.index = target
            elif key == 'right' and (self.index//self.stride+1)*self.stride < len(self.rows):
                self.index = len(self.rows)-1
        elif key == 'left' or (key == '\x7f' and not self.query):
            self.load(self.folder.parent, self.folder.name)
        elif key in ('up','down','pgup','pgdn','home','end'):
            step = {'up':-1,'down':1,'pgup':-self.page,'pgdn':self.page,
                    'home':-len(self.rows),'end':len(self.rows)}[key]
            self.index = max(0, min(len(self.rows)-1, self.index+step))
        elif key in ('right','\r','\n',' '):
            if name:
                path = self.folder / name
                if key != ' ' and path.is_dir():
                    self.load(path)
                elif key != 'right':
                    launch(path, key == ' ', self)
        elif key == '\x7f':
            self.query = self.query[:-1]
            self.filter()
        elif len(key) == 1 and key.isprintable():
            self.query += key
            self.filter()
        return True

    def render(self, cols, lines):
        theme, paper, ink, muted, accent, highlight, selected, rule = THEMES[self.style]
        w = max(1, cols-1)
        compact = lines < 8 or w < 26
        self.page = max(1, lines - (2 if compact else 6))
        if not self.grid:
            self.top = max(self.index-self.page+1, min(self.index,self.top))
        if w < 15 or lines < 4:
            return '\033[H\033[2J' + fit('Enlarge window', w)
        output = []
        def line(content, bg=paper):
            output.append('\033[%d;1H' % (len(output)+1) + RESET + color(bg,True) + '\033[2K' + content)
        def label(text, fg=ink, bold=False):
            return color(fg) + ('\033[1m' if bold else '\033[22m') + text
        home = Path.home()
        path = str(self.folder)
        if self.folder == home or home in self.folder.parents:
            path = '~' + path[len(str(home)):]
        count = '%d/%d' % (self.index+1 if self.rows else 0, len(self.rows))
        if w >= 60 and not self.hidden and not compact:
            hidden = sum(name.startswith('.') for _,name in self.entries)
            if hidden:
                count += '  ·  %d hidden' % hidden
        prefix, separator, divider, fields = EDITIONS.get(theme, (
            '', ' › ', '─', [(8, 'Size'), (15, 'Modified'), (11, 'Mode')]))
        crumb = prefix + (path.replace('/', separator) if path.startswith('~') else path)
        if compact:
            title = '/ '+self.query if self.query else path
            line(label(fit(title,w,True),accent,True))
        else:
            line(label('  '+fit(crumb, w-len(count)-5, True), accent, True) + label('  '+count, muted))
            line(label('  '+fit('⌕  '+self.query if self.query else 'Type to filter', w-4, True),
                       ink if self.query else muted))
        if self.grid:
            if not compact:
                self.page += 1
            names = self.grid_names
            longest = self.longest
            available = w-2
            columns = max(1, available // min(34, max(14, longest+3)))
            self.stride = max(1, (len(names)+columns-1)//columns)
            cell = available//columns
            pos = self.index % self.stride
            self.top = max(0, pos-self.page+1, min(self.top,pos,self.stride-self.page))
            blue = accent if self.style >= 3 else ('91B5FF' if theme == 'Ink' else '336ADA')
            for row in range(self.top,self.top+self.page):
                content = '  '
                if not names and row == 0:
                    content += label('No matches' if self.query else 'Empty folder',muted)
                if row < self.stride:
                    for i in range(row,len(names),self.stride):
                        active = i == self.index
                        fg = selected if active else ink if self.rows[i][0] else blue
                        content += color(highlight if active else paper,True)
                        content += label(' '+fit(names[i],cell-3)+' ',fg,active)
                        content += color(paper,True)+' '
                line(content)
        else:
            fields = [] if compact else fields.copy()
            while fields and w-sum(n+2 for n,_ in fields)<28:
                fields.pop()
            names = w-6-sum(n+2 for n,_ in fields)
            if not compact:
                line(label('     '+fit('Name', names)+''.join('  '+title.rjust(n) for n,title in fields), muted))
            for i in range(self.top, self.top+self.page):
                if i >= len(self.rows):
                    line(label(fit('  '+('No matches' if self.query else 'Empty folder'), w) if i==0 else '', muted))
                    continue
                file, name = self.rows[i]
                active = i==self.index
                path = self.folder / name
                data = {}
                try:
                    info = path.lstat()
                    data = {'Mode':stat.filemode(info.st_mode)[1:], 'Size':size(info.st_size) if file else '–',
                            'Modified':time.strftime('%b %d  %H:%M',time.localtime(info.st_mtime)),
                            'Kind':'Link' if path.is_symlink() else 'Folder' if not file else path.suffix[1:].upper() or 'File'}
                except (OSError,OverflowError,ValueError):
                    pass
                icon = '↗' if data.get('Kind')=='Link' else ('▫' if file else '▰')
                marker = {
                    'Atelier': f'{i+1:02d}   ',
                    'Signal': '[·]  ' if file else '[+]  ',
                    'Nocturne': '·    ' if file else '◇    ',
                    'Blueprint': f'{i+1:03d}  ',
                    'Sakura': '·    ' if file else '✿    ',
                }.get(theme, (' › ' if active else '   ')+icon+' ')
                row = label(fit(marker,5), selected if active else accent)
                row += label(fit(name+('' if file else '/'), names), selected if active else ink if file else accent, active or not file)
                for n,title in fields:
                    value = safe(data.get(title,'–'))
                    row += label('  '+fit(value.rjust(n),n), selected if active else muted)
                line(row,highlight if active else paper)
        if compact:
            line(label(fit(self.notice or theme+' '+count,w),muted))
            return ''.join(output)+RESET
        line(label(divider*w, rule))
        tips = '↑↓ Move   ← Parent   Enter Open   Space Look   Esc '+('Clear' if self.query else 'Exit')
        if self.grid:
            tips = 'Arrows Move   ⌫ Parent   Enter Open   Space Look   Esc '+('Clear' if self.query else 'Exit')
        if w < 36:
            tips = '↵ Open  Esc '+('Clear' if self.query else 'Exit')
        elif w < 64:
            tips = ('⌫' if self.grid else '←')+' Up  ↵ Open  Space Look  Esc'
        if self.grid and self.rows and not self.notice:
            current = self.rows[self.index][1]
            if sum(map(width,safe(current))) > cell-3:
                tips = current
        line(label('  '+fit(self.notice or tips,w-3), accent if self.notice else ink))
        if w < 52:
            line(label(fit('  Tab '+theme+('  ^G List' if self.grid else '  ^G Grid'),w),accent,True))
        else:
            line(label('  Folio  ',accent,True)+label(fit(('^G List' if self.grid else '^G Grid')+'   Tab '+theme+'   ^H Hidden   ^R Refresh',w-10),muted))
        return ''.join(output)+RESET


def launch(path, preview, browser):
    args = ['/usr/bin/qlmanage','-p'] if preview else ['/usr/bin/open']
    # Keep the PTY in raw mode and responsive while macOS owns the preview.
    try:
        child = subprocess.Popen(args + [str(path)], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
        browser.children.append((child, preview))
    except OSError as err:
        browser.notice = err.strerror


def reap(browser):
    changed = False
    for child, preview in browser.children[:]:
        code = child.poll()
        if code is not None:
            browser.children.remove((child, preview))
            if code:
                browser.notice = 'Quick Look unavailable' if preview else 'Could not open file'
                changed = True
    return changed


def pane_size(previous=(80, 24)):
    # Shell variables COLUMNS and LINES may still describe the pre-split pane.
    for fd in (1, 0):
        try:
            cols, lines = os.get_terminal_size(fd)
        except OSError:
            continue
        if cols and lines:
            return cols, lines
    return previous


def run(browser):
    dims = pane_size()
    print(browser.render(*dims), end='', flush=True)
    for key in keys():
        current = pane_size(dims)
        resized = current != dims
        if resized and key is not None:
            # Resolve grid stride and page size before applying a pending arrow.
            browser.render(*current)
        if key is not None and not browser.handle(key):
            break
        if reap(browser) or key is not None or resized:
            clear = '\033[H\033[2J' if resized else ''
            print(clear + browser.render(*current), end='', flush=True)
            dims = current


KEYS = {'Z':'backtab','A':'up','B':'down','C':'right','D':'left','H':'home','F':'end','5~':'pgup','6~':'pgdn'}
def keys():
    decoder = codecs.getincrementaldecoder('utf-8')('replace')
    buf = ''
    paste = False
    while True:
        if not buf or re.fullmatch(r'\x1b(?:(?:\[|O)[0-9;]*)?',buf):
            if select.select([0],[],[],0.12 if buf else 0.05)[0]:
                chunk = os.read(0,4096)
                if not chunk:
                    return
                buf += decoder.decode(chunk)
                continue
            elif not buf:
                yield None
                continue
        if not buf:
            continue
        if buf.startswith('\033'):
            m = re.match(r'\x1b(?:\[|O)([0-9;]*[~A-Za-z])',buf)
            if m:
                seq = m[1]
                buf = buf[m.end():]
                if seq in ('200~','201~'):
                    paste = seq=='200~'
                elif not paste:
                    # CSI cursor sequences may include modifier parameters.
                    code = seq[-1] if seq[-1] in 'ABCDHF' else seq
                    if code in KEYS:
                        yield KEYS[code]
                continue
            if buf.startswith(('\033[','\033O')):
                # Skip terminal reports, not a standalone Escape key.
                unknown = re.match(r'\x1b(?:\[|O)[0-?]*[ -/]*[@-~]',buf)
                buf = buf[unknown.end():] if unknown else ''
                continue
            buf = buf[1:]
            if not paste:
                yield 'esc'
        else:
            ch,buf = buf[0],buf[1:]
            if not paste:
                yield ch


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', nargs='?', default='.')
    parser.add_argument('-g','--grid',action='store_true',help='Start in compact columns (Ctrl-G to toggle)')
    parser.add_argument('--theme', type=str.lower, choices=[t[0].lower() for t in THEMES],
                        help='Start with a specific theme')
    args = parser.parse_args()
    if args.theme:
        os.environ['FOLIO_THEME'] = args.theme
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        parser.error('Run Folio in an interactive terminal.')
    try:
        browser = Browser(Path(args.folder).expanduser().resolve(), args.grid)
    except OSError as err:
        parser.error(str(err))
    original = termios.tcgetattr(0)
    try:
        tty.setraw(0)
        print('\033[?1049h\033[?25l\033[?2004h',end='')
        run(browser)
    finally:
        termios.tcsetattr(0,termios.TCSADRAIN,original)
        print(RESET+'\033[?2004l\033[?25h\033[?1049l',end='',flush=True)
