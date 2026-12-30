import os, re, tempfile, unittest, subprocess, pty, select, time, termios
from pathlib import Path
from unittest.mock import patch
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
