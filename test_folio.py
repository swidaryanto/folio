import os, re, tempfile, unittest, subprocess, pty, select, time, termios
from pathlib import Path
from unittest.mock import Mock, patch
import folio


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        (self.root/'demo').mkdir()
        for name in ['.hidden','a.txt','b.txt','weird\033[31m','星星.md']:
            (self.root/name).touch()
        self.b = folio.Browser(self.root)
        self.b.render(80,24)

    def test_navigation(self):
        b = self.b
        b.handle('right')
        self.assertEqual(b.folder,self.root/'demo')
        self.assertIn('Empty folder',b.render(80,24))
        b.handle('left')
        self.assertEqual(len(b.rows),5)
        b.handle('\x08')
        self.assertEqual(len(b.rows),6)
        for k in 'TXT':
            b.handle(k)
        self.assertEqual(len(b.rows),2)
        b.handle('down')
        with patch('folio.launch') as launch:
            b.handle(' ')
            launch.assert_called_with(self.root/'b.txt',True,b)
            b.handle('\r')
            launch.assert_called_with(self.root/'b.txt',False,b)
        b.handle('esc')
        self.assertEqual(b.query,'')
        self.assertFalse(b.handle('esc'))

    def test_launch_and_reap(self):
        path = self.root/'a.txt'
        child = Mock()
        with patch('folio.subprocess.Popen', return_value=child) as popen:
            folio.launch(path, False, self.b)
            popen.assert_called_once_with(
                ['/usr/bin/open', str(path)], stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True)
            folio.launch(path, True, self.b)
            popen.assert_called_with(
                ['/usr/bin/qlmanage', '-p', str(path)], stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=True)
        self.assertEqual(self.b.children, [(child, False), (child, True)])

        child.poll.return_value = None
        self.assertFalse(folio.reap(self.b))
        self.assertEqual(len(self.b.children), 2)

        child.poll.return_value = 0
        self.assertFalse(folio.reap(self.b))
        self.assertEqual(self.b.children, [])
        self.assertEqual(self.b.notice, '')

        failed_open = Mock()
        failed_open.poll.return_value = 1
        failed_preview = Mock()
        failed_preview.poll.return_value = 1
        self.b.children = [(failed_open, False)]
        self.assertTrue(folio.reap(self.b))
        self.assertEqual(self.b.notice, 'Could not open file')
        self.b.children = [(failed_preview, True)]
        self.assertTrue(folio.reap(self.b))
        self.assertEqual(self.b.notice, 'Quick Look unavailable')

        with patch('folio.subprocess.Popen', side_effect=OSError(2, 'No such file or directory')):
            folio.launch(path, True, self.b)
        self.assertEqual(self.b.notice, 'No such file or directory')
        self.assertEqual(self.b.children, [])

    def test_text_helpers(self):
        self.assertEqual(folio.safe('a\033b\nc'), 'a?b?c')
        self.assertEqual(folio.safe('星星.md'), '星星.md')
        self.assertEqual([folio.width(c) for c in 'a星\u0301'], [1, 2, 0])

        self.assertEqual(folio.fit('hello', 10), 'hello     ')
        self.assertEqual(folio.fit('hello', 5), 'hello')
        self.assertEqual(folio.fit('hello', 4), 'hel…')
        self.assertEqual(folio.fit('hello', 4, True), '…llo')
        self.assertEqual(folio.fit('hello', 1), '…')
        self.assertEqual(folio.fit('hello', 0), '')
        self.assertEqual(folio.fit('星星.md', 5), '星星…')
        self.assertEqual(folio.fit('weird\033[31m', 10), 'weird?[31m')
        for text, n, tail in [('hello', 4, False), ('hello', 4, True),
                              ('星星.md', 4, False), ('星星.md', 3, True)]:
            fitted = folio.fit(text, n, tail)
            self.assertEqual(sum(map(folio.width, fitted)), n, (text, n, tail, fitted))

        self.assertEqual(folio.size(0), '0B')
        self.assertEqual(folio.size(1023), '1023B')
        self.assertEqual(folio.size(1024), '1.0K')
        self.assertEqual(folio.size(1536), '1.5K')
        self.assertEqual(folio.size(1024 ** 2), '1.0M')
        self.assertEqual(folio.size(1024 ** 3), '1.0G')

    def test_refresh_filter_and_load_errors(self):
        b = self.b
        for key in 'TXT':
            b.handle(key)
        self.assertEqual([name for _, name in b.rows], ['a.txt', 'b.txt'])
        b.handle('\x7f')
        self.assertEqual(b.query, 'TX')
        self.assertEqual([name for _, name in b.rows], ['a.txt', 'b.txt'])
        b.handle('down')
        selected = b.rows[b.index][1]
        (self.root/'c.txt').touch()
        b.handle('\x12')
        self.assertEqual(b.query, 'TX')
        self.assertEqual(b.rows[b.index][1], selected)
        self.assertIn('c.txt', [name for _, name in b.entries])

        b.handle('esc')
        (self.root/'demo'/'keep.txt').touch()
        b.handle('home')
        b.handle('right')
        self.assertEqual(b.folder, self.root/'demo')
        self.assertEqual([name for _, name in b.rows], ['keep.txt'])
        os.chmod(self.root/'demo', 0)
        self.addCleanup(os.chmod, self.root/'demo', 0o755)
        b.handle('\x12')
        self.assertEqual(b.folder, self.root/'demo')
        self.assertEqual(b.notice, 'Permission denied')
        self.assertEqual([name for _, name in b.rows], ['keep.txt'])

        with self.assertRaises(OSError):
            folio.Browser(self.root/'missing')

        with patch.dict(os.environ, {'FOLIO_THEME': 'Midnight'}):
            self.assertEqual(folio.THEMES[folio.Browser(self.root).style][0], 'Midnight')
        with patch.dict(os.environ, {'FOLIO_THEME': 'nope'}):
            self.assertEqual(folio.Browser(self.root).style, 0)
        self.assertTrue(folio.Browser(self.root, True).grid)

        with patch('folio.os.get_terminal_size', side_effect=[OSError(), OSError()]):
            self.assertEqual(folio.pane_size((12, 8)), (12, 8))
        with patch('folio.os.get_terminal_size', side_effect=[OSError(), os.terminal_size((90, 30))]):
            self.assertEqual(folio.pane_size(), (90, 30))
        with patch('folio.os.get_terminal_size', return_value=os.terminal_size((0, 24))):
            self.assertEqual(folio.pane_size((70, 20)), (70, 20))

    def test_keys(self):
        chunks = [b'\x1b[A', b'\x1b[', b'B', b'\x1b[1;2B', b'\x1b[Z', b'\x1bOA',
                  b'\x1b[200~pasted\x1b[201~x', '星'.encode(), b'\x7f', b'\x03']

        def read(_fd, _n):
            return chunks.pop(0) if chunks else b''

        with patch('folio.select.select', return_value=([0], [], [])), \
             patch('folio.os.read', side_effect=read):
            self.assertEqual(list(folio.keys()),
                             ['up', 'down', 'down', 'backtab', 'up', 'x', '星', '\x7f', '\x03'])

        idle = iter([([], [], []), ([0], [], [])])
        chunks[:] = [b'q']
        with patch('folio.select.select', side_effect=lambda *a, **k: next(idle)), \
             patch('folio.os.read', side_effect=read):
            gen = folio.keys()
            self.assertIsNone(next(gen))
            self.assertEqual(next(gen), 'q')

    def test_themes(self):
        html = Path(__file__).with_name('Folio.html').read_text()
        self.assertEqual(len({t[0] for t in folio.THEMES}),23)
        self.b.style = 0
        for i, (name, *palette) in enumerate(folio.THEMES):
            self.assertEqual(i,self.b.style)
            self.assertIn(f'<option>{name}</option>',html)
            css = html.split('body.'+name.lower()+'{',1)[1].split('}',1)[0]
            for key, value in zip('paper ink muted accent highlight selected line'.split(),palette):
                self.assertIn(f'--{key}:#{value};',css)
            self.b.handle('\t')
        self.assertEqual(self.b.style,0)
        self.b.handle('backtab')
        self.assertEqual(self.b.style,22)

    def test_layout(self):
        for _ in folio.THEMES:
            for w in range(27,115):
                output = self.b.render(w,16)
                self.assertNotIn('weird\033',output)
                clean = re.sub(r'\033\[[0-9;]*[mK]','',output)
                rows = re.split(r'\033\[\d+;1H',clean)[1:]
                self.assertEqual(len(rows),16)
                for row in rows:
                    self.assertLess(sum(map(folio.width,row)),w,(w,row))
            self.b.handle('\t')

    def test_grid(self):
        b = self.b
        b.handle('\x07')
        b.render(47,12)
        self.assertTrue(b.grid)
        self.assertEqual(b.rows[b.index][1],'demo')
        b.handle('home')
        b.handle('right')
        self.assertEqual(b.index,2)
        b.handle('down')
        b.handle('right')
        self.assertEqual(b.index,4)
        b.handle('left')
        b.handle('\r')
        self.assertEqual(b.folder,self.root/'demo')
        b.handle('\x7f')
        self.assertEqual(b.folder,self.root)
        b.handle('a')
        self.assertEqual(len(b.rows),1)
        b.handle('esc')
        b.handle('end')
        for w in range(27,130):
            output=b.render(w,8)
            clean=re.sub(r'\033\[[0-9;]*[mK]','',output)
            for row in re.split(r'\033\[\d+;1H',clean):
                self.assertLess(sum(map(folio.width,row)),w)
            self.assertIn('星星.md',clean)
        b.handle('\x07')
        self.assertEqual(b.rows[b.index][1],'星星.md')

    def test_split_panes(self):
        for i in range(48):
            (self.root / f'{i:02d}-long-資料-name-with-many-characters.txt').touch()
        sizes = [(80,24),(124,60),(40,12),(26,7),(16,4),(24,60),
                 (120,4),(27,8),(52,11),(60,9),(64,16),(180,48)]
        for grid in [False,True]:
            b = folio.Browser(self.root, grid)
            b.handle('end')
            selected = b.rows[b.index]
            for b.style in range(len(folio.THEMES)):
                for cols,lines in sizes:
                    with self.subTest(theme=b.style,grid=grid,cols=cols,lines=lines):
                        frame = b.render(cols,lines)
                        clean = re.sub(r'\033\[[0-9;]*[mK]','',frame)
                        rows = re.split(r'\033\[\d+;1H',clean)[1:]
                        self.assertEqual(len(rows),lines)
                        self.assertLess(max(sum(map(folio.width,r)) for r in rows),cols)
                        self.assertIn(folio.color(folio.THEMES[b.style][5],True),frame)
                        self.assertEqual(selected,b.rows[b.index])
            self.assertIn('Enlarge',b.render(12,3))
            self.assertEqual(selected,b.rows[b.index])
            b.handle('!')
            self.assertIn('No matches',b.render(16,4))

    def test_resize_during_preview(self):
        import fcntl, struct, sys
        master,slave = pty.openpty()
        self.addCleanup(os.close,master)
        self.addCleanup(os.close,slave)

        def resize(cols,lines):
            fcntl.ioctl(slave,termios.TIOCSWINSZ,struct.pack('HHHH',lines,cols,0,0))

        # Keep the Quick Look substitute open through the first resize.
        resize(80,24)
        code = """
import subprocess,runpy,sys,time
from pathlib import Path
real = subprocess.Popen
def preview(cmd, **kw):
    assert cmd[:2]==['/usr/bin/qlmanage','-p']
    assert kw['stdin']==subprocess.DEVNULL
    Path(sys.argv[-1],'.launched').touch()
    return real(['/bin/sleep','1'],**kw)
subprocess.Popen=preview
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')
"""
        proc = subprocess.Popen([sys.executable,'-B','-c',code,str(Path(folio.__file__)),
                                 '--theme','coast',str(self.root)],env=dict(os.environ,COLUMNS='40',LINES='9'),
                                stdin=slave,stdout=slave,stderr=slave)
        def expect(word,timeout=3):
            buf = b''
            end = time.monotonic()+timeout
            while time.monotonic()<end and select.select([master],[],[],max(0,end-time.monotonic()))[0]:
                buf += os.read(master,65536)
                if word in buf:
                    self.assertNotIn(b'^[[',buf)
                    return buf
            self.fail((word,buf[-250:]))
        try:
            expect(b'\033[24;1H')
            os.write(master,b' ')
            expect(b'\033[24;1H',0.7)
            self.assertTrue((self.root/'.launched').exists())
            self.assertFalse(termios.tcgetattr(slave)[3] & termios.ECHO)
            resize(124,60)
            expect(b'\033[60;1H',0.7)
            os.write(master,b'\033[')
            time.sleep(0.02)
            os.write(master,b'B')
            expect(b'2/5')
            os.write(master,b'\033[1;2B')
            expect(b'3/5')
            resize(23,5)
            expect(b'Coast 3/5')
            for cols,lines in [(27,9),(180,45),(16,4),(60,12)]:
                resize(cols,lines)
            expect(b'\033[12;1H')
            os.write(master,b'\x03')
            expect(b'\033[?1049l')
            self.assertEqual(proc.wait(timeout=3),0)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()

    def test_terminal(self):
        master,slave = pty.openpty()
        import fcntl, struct
        fcntl.ioctl(slave,termios.TIOCSWINSZ,struct.pack("HHHH",24,80,0,0))
        self.addCleanup(os.close,master)
        self.addCleanup(os.close,slave)
        orig = termios.tcgetattr(slave)
        p = subprocess.Popen([str(Path(__file__).with_name('folio.py').resolve()),str(self.root)],
                             stdin=slave,stdout=slave,stderr=slave)
        try:
            def expect(word):
                buf = b''
                end = time.monotonic()+3
                while time.monotonic()<end and select.select([master],[],[],max(0,end-time.monotonic()))[0]:
                    buf += os.read(master,65536)
                    if word in buf:
                        return
                self.fail(buf[-300:])
            expect(b'Lilac')
            for key,word in [(b'\t',b'Coast'),(b'\t',b'Ink'),(b'\033[C',b'Empty folder'),(b'\033[D',b'a.txt'),(b'xyz',b'No matches')]:
                os.write(master,key)
                expect(word)
            os.write(master,b'\x03')
            expect(b'\033[?1049l')
            self.assertEqual(p.wait(timeout=3),0)
            restored = termios.tcgetattr(slave)
            # macOS sets PENDIN when returning to canonical input.
            for attrs in (restored, orig):
                attrs[3] &= ~termios.PENDIN
            self.assertEqual(restored,orig)
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()


if __name__=='__main__':
    unittest.main()
