#!/usr/bin/env python3
"""Folio — a read-only terminal browser for macOS."""
import codecs
import os
from pathlib import Path
import re
import select
import shutil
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
]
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
        self.grid = grid
        self.stride = 1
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
        elif key == '\t':
            self.style = (self.style + 1) % len(THEMES)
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
        self.page = max(1, lines-6)
        if not self.grid:
            self.top = max(self.index-self.page+1, min(self.index,self.top))
        if w < 26 or lines < 8:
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
        if w >= 60 and not self.hidden:
            hidden = sum(name.startswith('.') for _,name in self.entries)
            if hidden:
                count += '  ·  %d hidden' % hidden
        crumb = path.replace('/', ' › ') if path.startswith('~') else path
        line(label('  '+fit(crumb, w-len(count)-5, True), accent, True) + label('  '+count, muted))
        line(label('  '+fit('⌕  '+self.query if self.query else 'Type to filter', w-4, True),
                   ink if self.query else muted))
        if self.grid:
            self.page += 1
            names = [safe(name) + ('' if file else '/') for file,name in self.rows]
            longest = max((sum(map(width,name)) for name in names), default=0)
            available = w-2
            columns = max(1, available // min(34, max(14, longest+3)))
            self.stride = max(1, (len(names)+columns-1)//columns)
            cell = available//columns
            pos = self.index % self.stride
            self.top = max(0, pos-self.page+1, min(self.top,pos,self.stride-self.page))
            blue = '91B5FF' if self.style == 2 else '336ADA'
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
            fields = [(8, 'Size'), (15, 'Modified'), (11, 'Mode')]
            if self.style == 1:
                fields = [(12,'Kind'), (8,'Size')]
            elif self.style == 2:
                fields = [(15,'Modified'), (8,'Size')]
            while fields and w-sum(n+2 for n,_ in fields)<28:
                fields.pop()
            names = w-6-sum(n+2 for n,_ in fields)
            line(label('     '+fit('Name', names)+''.join('  '+title.rjust(n) for n,title in fields), muted))
            for i in range(self.top, self.top+self.page):
                if i >= len(self.rows):
                    line(label('     '+('No matches' if self.query else 'Empty folder') if i==0 else '', muted))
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
                if self.style==1:
                    icon = '◇' if file else '◆'
                row = label((' › ' if active else '   ')+icon+' ', selected if active else accent)
                row += label(fit(name+('' if file else '/'), names), selected if active else ink if file else accent, active or not file)
                for n,title in fields:
                    value = safe(data.get(title,'–'))
                    row += label('  '+fit(value.rjust(n),n), selected if active else muted)
                line(row,highlight if active else paper)
        line(label('─'*w, rule))
        tips = '↑↓ Move   ← Parent   Enter Open   Space Look   Esc '+('Clear' if self.query else 'Exit')
        if self.grid:
            tips = 'Arrows Move   ⌫ Parent   Enter Open   Space Look   Esc '+('Clear' if self.query else 'Exit')
        if w < 64:
            tips = ('⌫' if self.grid else '←')+' Up  ↵ Open  Space Look  Esc'
        if self.grid and self.rows and not self.notice:
            current = self.rows[self.index][1]
            if sum(map(width,safe(current))) > cell-3:
                tips = current
        line(label('  '+fit(self.notice or tips,w-3), accent if self.notice else ink))
        line(label('  Folio  ',accent,True)+label(fit(('^G List' if self.grid else '^G Grid')+'   Tab '+theme+'   ^H Hidden   ^R Refresh',w-10),muted))
        return ''.join(output)+RESET


def launch(path, preview, browser):
    args = ['/usr/bin/qlmanage','-p'] if preview else ['/usr/bin/open']
    termios.tcsetattr(0,termios.TCSADRAIN,original)
    try:
        status = subprocess.run(args+[str(path)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if status.returncode:
            browser.notice = 'Quick Look unavailable' if preview else 'Could not open file'
    except OSError as err:
        browser.notice = err.strerror
    except KeyboardInterrupt:
        pass
    finally:
        tty.setraw(0)


KEYS = {'A':'up','B':'down','C':'right','D':'left','H':'home','F':'end','5~':'pgup','6~':'pgdn'}
def keys():
    decoder = codecs.getincrementaldecoder('utf-8')('replace')
    buf = ''
    paste = False
    while True:
        if not buf or re.fullmatch(r'\x1b(?:(?:\[|O)[0-9;]*)?',buf):
            if select.select([0],[],[],0.05 if buf else 0.3)[0]:
                chunk = os.read(0,4096)
                if not chunk:
                    return
                buf += decoder.decode(chunk)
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
                elif not paste and seq in KEYS:
                    yield KEYS[seq]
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
    args = parser.parse_args()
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
        dims = shutil.get_terminal_size()
        print(browser.render(*dims),end='',flush=True)
        for key in keys():
            if key is not None and not browser.handle(key):
                break
            current = shutil.get_terminal_size()
            if key is not None or current != dims:
                print(browser.render(*current),end='',flush=True)
                dims = current
    finally:
        termios.tcsetattr(0,termios.TCSADRAIN,original)
        print(RESET+'\033[?2004l\033[?25h\033[?1049l',end='',flush=True)
