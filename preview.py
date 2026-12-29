import folio, tempfile, html, re
from pathlib import Path

out = ['''<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Folio • Views</title>
<style>body{background:#f1eff5;color:#332c41;font:16px system-ui;margin:4% auto;padding:0 4%;max-width:870px}h1{letter-spacing:-1px}h2{font-size:17px;margin-top:32px}pre{font:clamp(11px,1.2vw,16px)/1.65 Menlo,monospace;overflow:auto;padding:20px 10px;border-radius:14px;box-shadow:0 6px 24px #35244b10}i{font-style:normal;display:block;width:max-content;min-width:100%}</style><h1>Folio</h1><p>Press Tab in Folio to cycle through these three views. Sample folder shown.</p>''']
with tempfile.TemporaryDirectory() as d:
    root=Path(d).resolve()
    for name in ['1-text','2-data','3-pictures','4-archives','5-edge-cases']:
        (root/name).mkdir()
    (root/'README.md').write_text('Folio demo\n'*300)
    (root/'.hidden').touch()
    b=folio.Browser(root)
    for i,t in enumerate(folio.THEMES):
        b.style=i
        raw=b.render(84,12)
        out.append('<h2>'+t[0]+'</h2><pre style="background:#'+t[1]+'">')
        for idx,row in enumerate(re.split(r'\033\[\d+;1H',raw)[1:]):
            bg=t[5] if idx==3 else t[1]
            out.append('<i style="background:#'+bg+'">')
            fg=t[2]
            bold=False
            for part in re.split(r'(\033\[[0-9;]*[Km])',row):
                if part.startswith('\033'):
                    if part.startswith('\033[38;2;'):
                        fg=''.join('%02x'%int(v) for v in part[7:-1].split(';'))
                    elif part=='\033[1m': bold=True
                    elif part=='\033[22m': bold=False
                elif part:
                    if idx==0 and 'hidden' not in part: part='  ~ › demo › files'.ljust(len(part))
                    out.append('<span style="color:#%s;font-weight:%s">%s</span>'%(fg,700 if bold else 400,html.escape(part)))
            out.append('</i>')
        out.append('</pre>')
Path(__file__).with_name('Preview.html').write_text(''.join(out))
