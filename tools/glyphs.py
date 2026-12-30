"""Turn Bricolage Grotesque into SVG paths once, so the cards need no web font.

Usage: python tools/glyphs.py <dir with @fontsource/bricolage-grotesque files>
Needs fontTools. Only rerun when a card needs a new character or weight.
"""
import json
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

CHARS = ''.join(map(chr, range(32, 127))) + '\u00b7\u2019\u201c\u201d\u2013'
out = {}
for weight in (400, 600, 800):
    font = TTFont(Path(sys.argv[1]) / f'bricolage-grotesque-latin-{weight}-normal.woff')
    cmap, glyphs = font.getBestCmap(), font.getGlyphSet()
    table = {}
    for char in CHARS:
        name = cmap.get(ord(char))
        if name is None:
            continue
        pen = SVGPathPen(glyphs, ntos=lambda n: str(round(n)))
        glyphs[name].draw(pen)
        table[char] = [glyphs[name].width, pen.getCommands()]
    out[weight] = {'upm': font['head'].unitsPerEm, 'chars': table}
Path(__file__).with_name('glyphs.json').write_text(json.dumps(out, separators=(',', ':')), encoding='utf-8')
print('ok', {w: len(t['chars']) for w, t in out.items()})
