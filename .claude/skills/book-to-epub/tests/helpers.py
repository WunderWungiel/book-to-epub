import sys, zipfile, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

def tmp():
    return Path(tempfile.mkdtemp(prefix='bte-'))

def epub(files, spine):
    """files: {name: body html}; spine: names in reading order."""
    p = tmp() / 'x.epub'
    with zipfile.ZipFile(p, 'w') as z:
        z.writestr('mimetype', 'application/epub+zip')
        z.writestr('META-INF/container.xml', '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="O/c.opf"/></rootfiles></container>')
        items = ''.join(f'<item id="i{n}" href="{f.replace(" ", "%20")}" media-type="application/xhtml+xml"/>' for n, f in enumerate(files))
        ids = {f: f'i{n}' for n, f in enumerate(files)}
        refs = ''.join(f'<itemref idref="{ids[f]}"/>' for f in spine)
        z.writestr('O/c.opf', f'<package xmlns="http://www.idpf.org/2007/opf"><manifest>{items}</manifest><spine>{refs}</spine></package>')
        for f, b in files.items():
            z.writestr('O/' + f, f'<html xmlns="http://www.w3.org/1999/xhtml"><head><title>t</title></head><body>{b}</body></html>')
    return p
