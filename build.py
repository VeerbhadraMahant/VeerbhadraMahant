"""Draws every card in the README as an animated SVG. Standard library only.

    python build.py            all cards (live ones need GH_TOKEN)
    python build.py --static   only the cards that need no GitHub data

The design is the portfolio's screen-printed poster plates, laid out Bauhaus
style: flat colour fields, circles, squares and triangles, 6px ink frames,
flat offset shadows, paper grain.
"""
import base64
import json
import os
import random
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from xml.dom import minidom
from xml.sax.saxutils import escape

USER = 'VeerbhadraMahant'
DAYS = 75  # span of the commits-per-day graph
ROOT = Path(__file__).parent
OUT = ROOT / 'assets'

SAND, SAND2, INK, MUTED = '#EDDCB1', '#E3CC98', '#26211F', '#5A4A3E'
COBALT, SEA, TEAL, TERRA = '#1A577D', '#12485B', '#236D6B', '#A6481F'
ORANGE, OCHRE, BROWN, GRASS = '#CE7735', '#EFBE78', '#6F4432', '#75A55D'
NIGHT, CREAM = '#2B2421', '#F6EBD2'

FONT = json.loads((ROOT / 'tools' / 'glyphs.json').read_text(encoding='utf-8'))

CSS = """
.a{transform-box:fill-box;transform-origin:center}
.spin{animation:spin 14s linear infinite}
.turn{animation:turn 5s cubic-bezier(.23,1,.32,1) infinite}
.pop{animation:pop 2.6s ease-in-out infinite}
.quarter{animation:quarter 6s cubic-bezier(.23,1,.32,1) infinite}
.flip{animation:flip 4s cubic-bezier(.23,1,.32,1) infinite}
.float{animation:float 5s ease-in-out infinite}
.wig{animation:wig 3.2s ease-in-out infinite}
.blink{animation:blink 4.2s infinite}
.look{animation:look 7s ease-in-out infinite}
.drop{animation:drop .7s cubic-bezier(.23,1,.32,1) backwards}
.in{animation:in .7s cubic-bezier(.23,1,.32,1) backwards}
.grow{transform-box:fill-box;transform-origin:left center;animation:grow .9s cubic-bezier(.23,1,.32,1) backwards}
.cell{animation:cell .5s cubic-bezier(.34,1.56,.64,1) backwards}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes turn{0%,55%{transform:rotate(0)}80%,100%{transform:rotate(90deg)}}
@keyframes pop{0%,100%{transform:scale(1)}50%{transform:scale(1.14)}}
@keyframes quarter{0%,20%{transform:rotate(0)}30%,45%{transform:rotate(90deg)}55%,70%{transform:rotate(180deg)}80%,95%{transform:rotate(270deg)}100%{transform:rotate(360deg)}}
@keyframes flip{0%,60%{transform:scaleX(1)}80%,100%{transform:scaleX(-1)}}
@keyframes float{50%{transform:translateY(-10px)}}
@keyframes wig{0%,70%,100%{transform:rotate(0)}76%{transform:rotate(-8deg)}84%{transform:rotate(8deg)}92%{transform:rotate(-4deg)}}
@keyframes blink{0%,92%,100%{transform:scaleY(1)}95%{transform:scaleY(.08)}}
@keyframes look{0%,30%{transform:translateX(0)}40%,60%{transform:translateX(4px)}70%,90%{transform:translateX(-4px)}}
@keyframes drop{from{transform:translateY(-70px);opacity:0}}
@keyframes in{from{transform:translateY(16px);opacity:0}}
@keyframes grow{from{transform:scaleX(0)}}
@keyframes cell{from{transform:scale(0)}}
"""


# ---------------------------------------------------------------- primitives

def width(s, size, weight=400):
    f = FONT[str(weight)]
    track = -30 if weight == 800 else 0
    return sum(f['chars'].get(c, f['chars']['?'])[0] + track for c in s) * size / f['upm']


class Card:
    """One SVG file. Text is drawn as glyph outlines, so no font can go missing."""

    def __init__(self, w, h, title):
        self.w, self.h, self.title = w, h, title
        self.body, self.used, self.css = [], {}, ''

    def add(self, *parts):
        self.body.extend(parts)

    def _glyph(self, c, weight):
        f = FONT[str(weight)]['chars']
        c = c if c in f else '?'
        key = f'g{weight}-{ord(c)}'
        self.used[key] = f[c][1]
        return key, f[c][0]

    def text(self, s, x, y, size, fill, weight=400, anchor='start', maxw=None, drop=None):
        """Returns markup. `maxw` shrinks to fit; `drop` staggers letters in from above."""
        if maxw and width(s, size, weight) > maxw:
            size *= maxw / width(s, size, weight)
        x -= {'start': 0, 'middle': width(s, size, weight) / 2, 'end': width(s, size, weight)}[anchor]
        scale = size / FONT[str(weight)]['upm']
        track = -30 if weight == 800 else 0
        pen, out = 0, []
        for i, c in enumerate(s):
            key, adv = self._glyph(c, weight)
            if c != ' ':
                use = f'<use href="#{key}" x="{pen}"/>'
                if drop is not None:
                    use = f'<g class="drop" style="animation-delay:{drop + i * .045:.3f}s">{use}</g>'
                out.append(use)
            pen += adv + track
        return (f'<g fill="{fill}" transform="translate({x:.1f} {y:.1f}) scale({scale:.5f} -{scale:.5f})">'
                + ''.join(out) + '</g>')

    def wrap(self, s, x, y, size, fill, maxw, lh=1.35, weight=400):
        lines, line = [], ''
        for word in s.split():
            trial = f'{line} {word}'.strip()
            if line and width(trial, size, weight) > maxw:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
        return ''.join(self.text(t, x, y + i * size * lh, size, fill, weight) for i, t in enumerate(lines))

    def plate(self, fill, x=0, y=0, w=None, h=None, grain=True):
        """A framed field with its flat offset shadow."""
        w = (w or self.w) - 9
        h = (h or self.h) - 9
        out = (f'<rect x="{x + 9}" y="{y + 9}" width="{w}" height="{h}" rx="4" fill="{INK}"/>'
               f'<rect x="{x + 3}" y="{y + 3}" width="{w}" height="{h}" rx="4" fill="{fill}"/>')
        if grain:
            out += f'<rect x="{x + 3}" y="{y + 3}" width="{w}" height="{h}" fill="url(#grain)"/>'
        return out

    def frame(self, x=0, y=0, w=None, h=None):
        w = (w or self.w) - 9
        h = (h or self.h) - 9
        return f'<rect x="{x + 3}" y="{y + 3}" width="{w}" height="{h}" rx="4" fill="none" stroke="{INK}" stroke-width="6"/>'

    def save(self, name):
        rnd = random.Random(7)
        dots = ''.join(
            f'<circle cx="{rnd.uniform(0, 140):.1f}" cy="{rnd.uniform(0, 140):.1f}" r="{rnd.uniform(.4, 1.1):.1f}" '
            f'fill="{rnd.choice((INK, INK, CREAM))}" opacity="{rnd.uniform(.12, .3):.2f}"/>' for _ in range(260))
        glyphs = ''.join(f'<path id="{k}" d="{d}"/>' for k, d in sorted(self.used.items()))
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(self.title, {chr(34): "&quot;"})}">'
               f'<title>{escape(self.title)}</title><style>{CSS}{self.css}'
               '@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>'
               f'<defs><pattern id="grain" width="140" height="140" patternUnits="userSpaceOnUse">{dots}</pattern>'
               f'{glyphs}</defs>{"".join(self.body)}</svg>')
        minidom.parseString(svg)  # self-check: a broken card fails the run instead of shipping
        OUT.mkdir(exist_ok=True)
        (OUT / f'{name}.svg').write_text(svg, encoding='utf-8')


def shape(kind, cx, cy, r, fill, cls='', delay=0, extra=''):
    """circle, square, triangle, quarter or half, centred on (cx, cy)."""
    if kind == 'circle':
        el = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}"{extra}/>'
    elif kind == 'square':
        el = f'<rect x="{cx - r}" y="{cy - r}" width="{2 * r}" height="{2 * r}" fill="{fill}"{extra}/>'
    elif kind == 'triangle':
        el = f'<path d="M{cx} {cy - r}L{cx + r} {cy + r}H{cx - r}Z" fill="{fill}"{extra}/>'
    elif kind == 'quarter':
        el = f'<path d="M{cx - r} {cy + r}V{cy - r}A{2 * r} {2 * r} 0 0 1 {cx + r} {cy + r}Z" fill="{fill}"{extra}/>'
    else:  # half
        el = f'<path d="M{cx - r} {cy + r / 2}A{r} {r} 0 0 1 {cx + r} {cy + r / 2}Z" fill="{fill}"{extra}/>'
    if not cls:
        return el
    return f'<g class="a {cls}" style="animation-delay:{delay}s">{el}</g>'


def mascot(kind, cx, cy, r, fill, delay=0):
    """A shape with eyes. The whole cast of the page."""
    ey = cy + (r * .35 if kind == 'triangle' else -r * .1)
    ex, er = r * .3, r * .2
    eyes = ''.join(
        f'<circle cx="{cx + s * ex}" cy="{ey}" r="{er}" fill="{CREAM}" stroke="{INK}" stroke-width="2"/>'
        f'<g class="look"><circle cx="{cx + s * ex}" cy="{ey}" r="{er * .5}" fill="{INK}"/></g>' for s in (-1, 1))
    mouth = f'<path d="M{cx - r * .2} {ey + r * .32}q{r * .2} {r * .22} {r * .4} 0" fill="none" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>'
    outline = f' stroke="{INK}" stroke-width="4" stroke-linejoin="round"'
    return (f'<g class="a float" style="animation-delay:{delay}s">'
            f'{shape(kind, cx, cy, r, fill, extra=outline)}'
            f'<g class="a blink" style="animation-delay:{delay}s">{eyes}</g>{mouth}</g>')


def picture(name, x, y, w):
    """One of the portfolio illustrations in its ink frame (3:2)."""
    data = base64.b64encode((ROOT / 'art' / f'{name}-640.webp').read_bytes()).decode()
    h = w * 2 / 3
    return (f'<rect x="{x + 6}" y="{y + 6}" width="{w}" height="{h}" fill="{INK}"/>'
            f'<image href="data:image/webp;base64,{data}" x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{INK}" stroke-width="6"/>')


# ---------------------------------------------------------------- static cards

def hero():
    c = Card(880, 440, 'Veerbhadra Mahant. Software developer in Pune who builds AI and backend systems, then tries to break them.')
    c.add(c.plate(COBALT))
    # composition on the right
    c.add(shape('circle', 700, 165, 112, OCHRE, 'pop'),
          shape('square', 795, 300, 52, TERRA, 'turn'),
          shape('quarter', 590, 330, 40, TEAL, 'quarter'),
          shape('half', 640, 66, 46, CREAM, 'flip'),
          shape('circle', 822, 66, 20, ORANGE, 'float'))
    for i, r in enumerate((138, 160)):
        c.add(f'<g class="a spin" style="animation-duration:{24 + 12 * i}s"><circle cx="700" cy="165" r="{r}" fill="none" stroke="{CREAM}" stroke-width="2" stroke-dasharray="3 {13 + 6 * i}" opacity=".6"/></g>')
    c.add(mascot('circle', 700, 170, 58, TERRA),
          mascot('square', 612, 236, 34, GRASS, -1.4),
          mascot('triangle', 784, 210, 44, CREAM, -2.8))
    c.add(c.text('Hi, I am', 46, 72, 26, OCHRE, 600))
    c.add(c.text('Veerbhadra', 42, 160, 86, CREAM, 800, maxw=480, drop=.1))
    c.add(c.text('Mahant.', 42, 244, 86, CREAM, 800, drop=.55))
    c.add(c.text('I build AI and backend systems,', 46, 298, 24, CREAM, 600))
    c.add(c.text('then I try very hard to break them.', 46, 328, 24, CREAM, 600))
    # rotating status line
    lines = ['teaching an LLM to stop making up numbers',
             'load testing things that did not ask for it',
             'writing test number 491',
             'turning hackathons into sleep debt']
    n, each = len(lines), 3.5
    c.css = (f'.say{{opacity:0;animation:say {n * each}s infinite}}.say0{{opacity:1}}'
             f'@keyframes say{{0%{{opacity:0;transform:translateY(14px)}}3%,{100 / n - 3:.0f}%{{opacity:1;transform:translateY(0)}}'
             f'{100 / n:.0f}%,100%{{opacity:0;transform:translateY(-14px)}}}}')
    c.add(f'<rect x="42" y="352" width="496" height="44" rx="4" fill="{CREAM}" stroke="{INK}" stroke-width="4"/>')
    c.add(shape('square', 64, 374, 8, TERRA, 'spin'))
    for i, line in enumerate(lines):
        c.add(f'<g class="say say{i}" style="animation-delay:{i * each}s">{c.text("Currently: " + line, 82, 381, 18, INK, 600, maxw=444)}</g>')
    c.add(c.text('Pune, India  \u00b7  B.E. Information Technology, PCCOE, class of 2028', 46, 420, 15, CREAM, 400))
    c.add(c.frame())
    c.save('hero')


def ticker(merged):
    items = ['1st Runner-up, Health-a-thon 2026', '1st prize, Synapse 1.0', '1st prize, AiMSA x GfG Web Sprint',
             'Finalist, International Innovation Challenge 3.0', f'{merged} merged PRs in open source',
             'Technical Lead, MLSC PCCOE']
    c = Card(880, 56, 'Highlights: ' + '; '.join(items))
    marks = [('circle', OCHRE), ('square', ORANGE), ('triangle', TERRA), ('quarter', TEAL)]
    x, run = 0, []
    for i, item in enumerate(items):
        kind, fill = marks[i % 4]
        run.append(shape(kind, x + 10, 28, 8, fill))
        run.append(c.text(item, x + 30, 35, 20, CREAM, 600))
        x += width(item, 20, 600) + 62
    c.css = f'.mq{{animation:mq {x / 55:.0f}s linear infinite}}@keyframes mq{{to{{transform:translateX(-{x:.0f}px)}}}}'
    c.add(f'<rect width="880" height="56" rx="4" fill="{INK}"/>')
    second = ''.join(run)
    c.add(f'<g class="mq">{second}<g transform="translate({x:.0f} 0)">{second}</g></g>')
    c.save('ticker')


def numbers():
    tiles = [('33 ms', 'p95 with 1,000 simulated callers, 0 errors', COBALT, 'circle'),
             ('0.963', 'held-out macro F0.5, Amazon ML Challenge 2026', TEAL, 'square'),
             ('490+', 'pytest tests on one voice agent', TERRA, 'triangle'),
             ('2,000+', 'participants in hackathons I helped run', BROWN, 'quarter')]
    c = Card(880, 170, '. '.join(f'{v}: {t}' for v, t, *_ in tiles))
    for i, (value, label, fill, mark) in enumerate(tiles):
        x = i * 221
        c.add(f'<g class="in" style="animation-delay:{i * .15}s">', c.plate(fill, x, 0, 214, 170), c.frame(x, 0, 214, 170),
              shape(mark, x + 178, 34, 13, OCHRE, ('pop', 'turn', 'float', 'quarter')[i]),
              c.text(value, x + 20, 80, 46, CREAM, 800, maxw=170),
              c.wrap(label, x + 20, 110, 15, CREAM, 170), '</g>')
    c.save('numbers')


def heading(name, title, sub, fill, fg=CREAM):
    c = Card(880, 86, f'{title}. {sub}')
    c.add(c.plate(fill), c.text(title, 30, 56, 38, fg, 800))
    c.add(c.text(sub, 48 + width(title, 38, 800), 55, 17, fg, 400, maxw=640 - width(title, 38, 800)))
    for i, (kind, col, cls) in enumerate((('circle', OCHRE, 'pop'), ('square', TERRA, 'turn'),
                                          ('triangle', CREAM, 'wig'), ('quarter', ORANGE, 'quarter'))):
        col = INK if col == fill else col
        c.add(shape(kind, 708 + i * 42, 40, 15, col, cls, i * -.7))
    c.add(c.frame())
    c.save(f'head-{name}')


PROJECTS = [
    ('loanloop', 'Loanloop', 'Voice AI agent for loan servicing', '33 ms', 'p95 at 1,000 callers',
     'Borrowers speak 10 languages or Hinglish. The model calls 29 backend actions and never invents a figure.',
     'FastAPI \u00b7 PostgreSQL \u00b7 Redis \u00b7 Qwen3-8B \u00b7 Docker', COBALT),
    ('Discern', 'Discern', 'Video question-answering agent', '8 GB', 'laptop GPU is enough',
     'Code does the counting and timing. The agent checks the numbers in its own answer before showing it.',
     'PyTorch \u00b7 Transformers \u00b7 Qwen3-VL \u00b7 YOLO-World \u00b7 MLflow', TEAL),
    ('ecg-ppg-pipeline', 'ICU Alarm Check', 'True or false alarm, from ECG and PPG', '0.966', 'AUC on 4,542 alarms',
     'Caught my own selection bias, rebuilt the evaluation, and admitted the fancy model was no better.',
     'Python \u00b7 scikit-learn \u00b7 XGBoost \u00b7 PyTorch', TERRA),
    ('memory-manager-IIIT-hc', 'Negotiated Memory', 'Chat assistant with memory you approve', '135', 'tests, on real pgvector',
     'It asks before remembering anything sensitive, and shows which memories shaped each answer.',
     'FastAPI \u00b7 pgvector \u00b7 Next.js \u00b7 Docker \u00b7 GitHub Actions', BROWN),
    ('AmazonML2026', 'Entity Resolution', 'Amazon ML Challenge 2026', '0.963', 'macro F0.5, from 0.936',
     'Matches business records from three noisy sources with candidate generation and stacked rankers.',
     'Python \u00b7 Pandas \u00b7 LightGBM \u00b7 XGBoost', BROWN),
    ('GeoTrafficModel', 'Drone Traffic', 'FlytBase hackathon', '1.4M', 'detections from 4K video',
     'Joining broken tracks in metres, not pixels, took the main junction average from 4.2 s to 7.9 s.',
     'YOLOv11 \u00b7 DuckDB \u00b7 FastAPI', TERRA),
    ('Fresight', 'FreightSight', 'Freight rates and vessel tracking', '80%', 'range on weekly rates',
     'Forecasts by route and vessel type, and has to beat a random walk before I believe it.',
     'statsmodels \u00b7 FastAPI \u00b7 React \u00b7 Cloudflare Workers', TEAL),
    ('Matruseva', 'Matrusetu', 'Clinic software for OB-GYN practices', '170+', 'tests',
     'Reads lab reports, takes spoken vitals in Indian languages, flags missed follow-ups. Runner-up build.',
     'Next.js \u00b7 TypeScript \u00b7 Supabase \u00b7 Playwright', COBALT),
]


def projects():
    for i, (slug, name, sub, value, label, blurb, stack, fill) in enumerate(PROJECTS):
        c = Card(430, 300, f'{name}: {sub}. {value} {label}. {blurb} Built with {stack}.')
        mark, cls = (('square', 'turn'), ('circle', 'pop'), ('quarter', 'quarter'), ('half', 'flip'))[i % 4]
        c.add(c.plate(fill), shape(mark, 384, 44, 22, OCHRE, cls),
              c.text(name, 26, 52, 31, CREAM, 800, maxw=320),
              c.text(sub, 26, 78, 15, CREAM, 400, maxw=330),
              f'<g class="in" style="animation-delay:{.1 * (i % 2)}s">',
              c.text(value, 24, 144, 58, OCHRE, 800),
              c.text(label, 36 + width(value, 58, 800), 142, 16, CREAM, 600, maxw=360 - width(value, 58, 800)), '</g>',
              f'<rect class="grow" x="26" y="158" width="370" height="4" fill="{CREAM}"/>',
              c.wrap(blurb, 26, 190, 15.5, CREAM, 370),
              c.text(stack, 26, 270, 13, CREAM, 600, maxw=370),
              c.frame())
        c.save(f'project-{slug.lower()}')


def ragflow():
    """The big open source card: the merged RAGFlow fix, on its own."""
    c = Card(880, 230, 'RAGFlow: open-source RAG engine with 96.8k GitHub stars. Merged pull request 24386 stops reissued Airtable attachment links from reprocessing unchanged records. Merged pull request 24384 rejoins words hyphenated across consecutive PDF lines.')
    c.add(c.plate(COBALT), shape('circle', 812, 64, 34, OCHRE, 'pop'),
          c.text('RAGFlow', 36, 76, 58, CREAM, 800, maxw=440),
          c.text('Open-source RAG engine, 96.8k GitHub stars', 38, 106, 20, CREAM, 600, maxw=440),
          c.text('96.8k', 36, 190, 62, OCHRE, 800),
          c.text('stars on the project', 40 + width('96.8k', 62, 800), 190, 18, CREAM, 600),
          f'<rect x="478" y="36" width="370" height="152" rx="4" fill="{SAND2}" stroke="{INK}" stroke-width="4"/>',
          c.text('Merged: #24386, #24384', 500, 74, 22, INK, 800, maxw=330),
          c.wrap('Reissued Airtable links no longer reprocess unchanged records, and words hyphenated across PDF lines are rejoined.', 500, 106, 17, INK, 330),
          c.frame())
    c.save('ragflow')


def drawable(title):
    """Other people's titles can hold emoji, which the card font would draw as '?'."""
    return ' '.join(''.join(c for c in title if c in FONT['400']['chars']).split())


def opensource(nodes):
    """The newest merged pull requests in other people's repos, redrawn every hour."""
    rows = [(f'{n["repository"]["name"]} #{n["number"]}', drawable(n['title'])) for n in nodes]
    c = Card(880, 54 + max(len(rows), 1) * 56, 'Latest merged pull requests. ' + '. '.join(f'{r}: {t}' for r, t in rows))
    c.add(c.plate(SAND))
    for i, (repo, what) in enumerate(rows):
        y = 26 + i * 56
        kind, fill = (('circle', TERRA), ('square', COBALT), ('triangle', TEAL))[i % 3]
        if width(what, 16) > 540:  # cut long titles rather than shrink them
            while width(what + '...', 16) > 540:
                what = what[:-1]
            what = what.rstrip() + '...'
        c.add(f'<g class="in" style="animation-delay:{i * .12}s">',
              f'<rect x="26" y="{y}" width="822" height="44" rx="4" fill="{SAND2}" stroke="{INK}" stroke-width="3"/>',
              shape(kind, 50, y + 22, 9, fill, 'turn' if kind == 'square' else 'pop', i * -.4),
              c.text(repo, 74, y + 28, 17, INK, 800, maxw=200),
              c.text(what, 292, y + 28, 16, INK, 400), '</g>')
    c.add(c.frame())
    c.save('opensource')


def trophies():
    wins = [('1st', 'Synapse 1.0', 'Finance track, 30+ teams. Anonymous feedback app.', TERRA),
            ('1st', 'AiMSA x GfG Web Sprint', 'Only team with a live backend in 3 hours.', TERRA),
            ('2nd', 'Health-a-thon 2026', '1st Runner-up, Koita Foundation and IIT Bombay.', COBALT),
            ('Top 20', 'Innovation Challenge 3.0', 'Finalist, top 20 of 700 teams. Built Prana 3D.', TEAL)]
    c = Card(880, 340, 'Achievements. ' + ' '.join(f'{p} {t}: {d}' for p, t, d, _ in wins))
    c.add(c.plate(OCHRE), picture('crown', 26, 76, 270))
    for i, (place, title, detail, fill) in enumerate(wins):
        y = 22 + i * 76
        c.add(f'<g class="in" style="animation-delay:{i * .15}s">',
              f'<rect x="322" y="{y}" width="526" height="66" rx="4" fill="{SAND2}" stroke="{INK}" stroke-width="3"/>',
              shape('circle', 356, y + 33, 24, fill, 'pop' if place == '1st' else '', i * -.6),
              c.text(place, 356, y + 40, 19, CREAM, 800, 'middle', maxw=40),
              c.text(title, 394, y + 29, 19, INK, 800, maxw=440),
              c.text(detail, 394, y + 52, 14.5, MUTED, 400, maxw=440), '</g>')
    c.add(c.frame())
    c.save('trophies')


def experience():
    rows = [('Oct 2025 to Jun 2026, two terms', 'Software Developer Intern, BHSSYEN', 'AI pipeline: test results to finished reports in under 2 minutes.', TERRA),
            ('Jul 2026 to May 2027', 'Technical Lead, MLSC PCCOE', 'Lead a 50-member team. Workshops and hackathons.', COBALT),
            ('Jul 2025 to May 2026', 'AI and Data Science Executive, MLSC', 'AI/ML projects with students; judged two hackathons.', TEAL),
            ('Oct 2024 to Sep 2025', 'Technical Executive, IR Cell', 'Tech ops for Know Japan and Explore Germany 2025.', BROWN)]
    c = Card(880, 456, 'Looking for opportunities. Experience and leadership. ' + ' '.join(f'{r}, {w}. {d}' for w, r, d, _ in rows))
    c.add(c.plate(SAND), f'<rect x="42" y="46" width="4" height="362" fill="{INK}"/>',
          shape('triangle', 44, 46, 15, TERRA, 'float'),
          c.text('Looking for opportunities', 70, 56, 24, TERRA, 800))
    for i, (when, role, detail, fill) in enumerate(rows):
        y = 124 + i * 82
        c.add(f'<g class="in" style="animation-delay:{i * .15}s">',
              shape('square' if i == 0 else 'circle', 44, y - 6, 11, fill, 'turn' if i == 0 else 'pop', i * -.5),
              c.text(when, 70, y, 13.5, MUTED, 600), c.text(role, 70, y + 23, 19, INK, 800, maxw=470),
              c.text(detail, 70, y + 44, 14.5, INK, 400, maxw=470), '</g>')
    c.add(picture('campus', 566, 108, 276), shape('circle', 842, 94, 24, OCHRE, 'float'),
          c.text('Also: B.E. IT, PCCOE Pune, 2024 to 2028.', 566, 334, 14, INK, 600, maxw=280),
          c.text('Honors research: diffusion models for', 566, 358, 14, INK, 400, maxw=280),
          c.text('medical images, with a DDPM U-Net.', 566, 378, 14, INK, 400, maxw=280))
    c.add(c.frame())
    c.save('experience')


def tools():
    groups = [('AI agents', ['Tool calling', 'RAG + pgvector', 'Agent evals', 'Hugging Face', 'Gemini API', 'Ollama'], OCHRE),
              ('ML and data', ['PyTorch', 'scikit-learn', 'XGBoost', 'Pandas', 'NumPy', 'statsmodels', 'MLflow', 'DuckDB'], ORANGE),
              ('Languages', ['Python', 'SQL', 'TypeScript', 'JavaScript', 'C++', 'Java'], GRASS),
              ('Backend', ['FastAPI', 'Node.js', 'PostgreSQL', 'Redis', 'MongoDB', 'Supabase', 'REST'], SAND),
              ('Ship it', ['Docker', 'GitHub Actions', 'pytest', 'Playwright', 'Locust', 'Vercel', 'Cloudflare'], OCHRE),
              ('Front', ['React', 'Next.js', 'Tailwind CSS'], ORANGE)]
    c = Card(880, 0, 'Tools. ' + ' '.join(f'{g}: {", ".join(i)}.' for g, i, _ in groups))
    c.css = '.gl{animation:gl 3s steps(1) infinite}@keyframes gl{50%{opacity:.02}}'
    rnd = random.Random(3)
    for _ in range(150):
        c.add(f'<g class="gl" style="animation-delay:-{rnd.uniform(0, 3):.2f}s" opacity=".13">'
              + c.text(rnd.choice('<>/{}[]#$&*+=;01'), rnd.uniform(16, 850), rnd.uniform(26, 500), 16,
                       rnd.choice((OCHRE, TERRA, TEAL, CREAM)), 600) + '</g>')
    k, y = 0, 30
    for g, (name, items, fill) in enumerate(groups):
        c.add(shape(('circle', 'square', 'triangle', 'quarter')[g % 4], 40, y + 17, 10, fill, 'turn', g * -.8),
              c.text(name, 62, y + 24, 19, CREAM, 800))
        x = 210
        for item in items:
            w = width(item, 14.5, 600) + 24
            if x + w > 850:
                x, y = 210, y + 44
            c.add(f'<g class="a cell" style="animation-delay:{k * .04:.2f}s">'
                  f'<rect x="{x:.0f}" y="{y}" width="{w:.0f}" height="34" rx="4" fill="{NIGHT}" stroke="{fill}" stroke-width="2"/>'
                  + c.text(item, x + 12, y + 22, 14.5, CREAM, 600) + '</g>')
            x += w + 9
            k += 1
        y += 58
    c.h = y + 14  # height follows the chip rows, then the field goes behind them
    c.body.insert(0, c.plate(NIGHT, grain=False))
    c.add(c.frame())
    c.save('tools')


def contact():
    c = Card(880, 300, 'Get in touch: veerbhadramahant59@gmail.com.')
    c.add(c.plate(SEA), picture('glasses', 548, 58, 276))
    c.add(c.text('Say hello.', 44, 102, 62, CREAM, 800),
          c.text('Got a hard problem? I am listening.', 46, 146, 21, CREAM, 600),
          c.text('Bring a hard bug. I will bring the test suite.', 46, 176, 17, CREAM, 400),
          f'<rect x="44" y="208" width="440" height="48" rx="4" fill="{CREAM}" stroke="{INK}" stroke-width="4"/>',
          c.text('veerbhadramahant59@gmail.com', 264, 240, 21, INK, 800, 'middle', maxw=410))
    for i, (kind, col) in enumerate((('circle', OCHRE), ('square', ORANGE), ('triangle', CREAM), ('quarter', TERRA))):
        c.add(shape(kind, 556 + i * 84, 268, 12, col, 'float', i * -.8))
    c.add(c.frame())
    c.save('contact')


def buttons():
    for i, (slug, label, fill, fg, kind) in enumerate((
            ('portfolio', 'Portfolio', TERRA, CREAM, 'circle'), ('resume', 'Resume', INK, CREAM, 'square'),
            ('linkedin', 'LinkedIn', COBALT, CREAM, 'triangle'), ('leetcode', 'LeetCode', OCHRE, INK, 'quarter'),
            ('email', 'Email', TEAL, CREAM, 'half'))):
        c = Card(166, 60, label)
        c.add(c.plate(fill), shape(kind, 30, 27, 10, OCHRE if fg == CREAM else INK, 'wig', i * -.5),
              c.text(label, 54, 34, 20, fg, 800), c.frame())
        c.save(f'btn-{slug}')


def footer():
    c = Card(880, 150, 'You reached the bottom. That already counts as interest. Say hello.')
    c.add(c.plate(SAND), mascot('circle', 82, 74, 40, TERRA), mascot('square', 184, 76, 34, OCHRE, -1.2),
          mascot('triangle', 282, 72, 40, GRASS, -2.4),
          c.text('You scrolled all the way down.', 356, 66, 27, INK, 800, maxw=480),
          c.text('That already counts as interest. Say hello.', 356, 100, 18, INK, 400, maxw=480), c.frame())
    c.save('footer')


# ---------------------------------------------------------------- live cards

QUERY = """query($login:String!,$q:String!,$from:DateTime!){
 user(login:$login){
  month:contributionsCollection(from:$from){commitContributionsByRepository(maxRepositories:100){contributions(first:100){nodes{occurredAt commitCount}}}}
  followers{totalCount}
  all:repositories(ownerAffiliations:OWNER,privacy:PUBLIC){totalCount}
  repositories(ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,first:100,orderBy:{field:PUSHED_AT,direction:DESC}){
   nodes{languages(first:12,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}
  contributionsCollection{
   totalCommitContributions totalPullRequestContributions totalIssueContributions
   contributionCalendar{totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}}}
 merged:search(query:$q,type:ISSUE,first:100){issueCount nodes{... on PullRequest{title number url mergedAt repository{name}}}}}"""


def fetch():
    body = {'query': QUERY, 'variables': {
        'login': USER, 'from': f'{date.today() - timedelta(days=DAYS)}T00:00:00Z', 'q': f'author:{USER} is:pr is:merged is:public -user:{USER} sort:updated-desc'}}
    req = urllib.request.Request('https://api.github.com/graphql', json.dumps(body).encode(),
                                 {'Authorization': f'bearer {os.environ["GH_TOKEN"]}', 'User-Agent': 'profile-cards'})
    with urllib.request.urlopen(req, timeout=60) as res:
        out = json.load(res)
    if out.get('errors'):
        raise SystemExit(f'GitHub API: {out["errors"]}')
    return out['data']


def streaks(days):
    """(current, longest) over the calendar. An empty today does not break the current run yet."""
    longest = run = 0
    for d in days:
        run = run + 1 if d['contributionCount'] else 0
        longest = max(longest, run)
    current = 0
    tail = days if days[-1]['contributionCount'] else days[:-1]
    for d in reversed(tail):
        if not d['contributionCount']:
            break
        current += 1
    return current, longest


def stats(data):
    u = data['user']
    cc = u['contributionsCollection']
    total = cc['contributionCalendar']['totalContributions']
    rows = [('Commits', cc['totalCommitContributions'], OCHRE, 'circle'),
            ('Pull requests', cc['totalPullRequestContributions'], ORANGE, 'square'),
            ('Merged in others\u2019 repos', data['merged']['issueCount'], CREAM, 'triangle'),
            ('Public repositories', u['all']['totalCount'], OCHRE, 'quarter'),
            ('Followers', u['followers']['totalCount'], ORANGE, 'circle')]
    c = Card(430, 320, f'GitHub stats, last year: {total} contributions. ' + ', '.join(f'{k} {v}' for k, v, *_ in rows))
    c.add(c.plate(COBALT), c.text(f'{total:,}', 26, 84, 58, CREAM, 800),
          c.text('contributions in a year', 26, 110, 15, CREAM, 600), shape('circle', 368, 62, 32, OCHRE, 'pop'),
          mascot('circle', 368, 62, 22, TERRA))
    for i, (label, value, fill, kind) in enumerate(rows):
        y = 150 + i * 34
        c.add(f'<g class="in" style="animation-delay:{i * .12}s">', shape(kind, 36, y - 6, 7, fill, 'turn', i * -.6),
              c.text(label, 56, y, 17, CREAM), c.text(f'{value:,}', 396, y, 19, CREAM, 800, 'end'), '</g>')
    c.add(c.frame())
    c.save('stats')


def streak(days):
    current, longest = streaks(days)
    best = max(days, key=lambda d: d['contributionCount'])
    best_on = date.fromisoformat(best['date']).strftime('%d %b %Y')
    c = Card(430, 320, f'Current streak {current} days. Longest this year {longest} days. Best day {best["contributionCount"]} on {best_on}.')
    c.add(c.plate(TERRA),
          f'<g class="a spin"><circle cx="215" cy="112" r="82" fill="none" stroke="{OCHRE}" stroke-width="12" stroke-dasharray="40 11.5"/></g>',
          shape('circle', 215, 112, 66, CREAM, 'pop'),
          c.text(str(current), 215, 130, 58, INK, 800, 'middle'),
          c.text('day streak', 215, 224, 22, CREAM, 800, 'middle'))
    for x, value, label in ((112, str(longest), 'longest this year'), (318, str(best['contributionCount']), f'best day, {best_on}')):
        c.add(c.text(value, x, 270, 32, OCHRE, 800, 'middle'), c.text(label, x, 294, 13.5, CREAM, 600, 'middle'))
    c.add(shape('triangle', 52, 56, 18, OCHRE, 'wig'), shape('square', 378, 56, 16, OCHRE, 'turn'), c.frame())
    c.save('streak')


def contributions(weeks, total):
    c = Card(880, 250, f'Contribution map: {total} contributions in the last year.')
    c.add(c.plate(SAND))
    step, x0, y0, r = 15.4, 34, 92, 6.2
    looks = {'NONE': ('square', SAND2, 3), 'FIRST_QUARTILE': ('circle', ORANGE, r - 1),
             'SECOND_QUARTILE': ('square', TERRA, r - .8), 'THIRD_QUARTILE': ('triangle', TEAL, r),
             'FOURTH_QUARTILE': ('circle', COBALT, r + .8)}
    month, last_label = '', -9
    for w, week in enumerate(weeks[-53:]):
        x = x0 + w * step
        name = date.fromisoformat(week['contributionDays'][0]['date']).strftime('%b')
        if name != month:
            if w - last_label > 2:
                c.add(c.text(name, x - r, y0 - 14, 12, MUTED, 600))
                last_label = w
            month = name
        for d in week['contributionDays']:
            row = (date.fromisoformat(d['date']).weekday() + 1) % 7  # Sunday on top, like GitHub
            kind, fill, size = looks[d['contributionLevel']]
            cell = shape(kind, round(x, 1), round(y0 + row * step, 1), round(size, 1), fill)
            c.add(f'<g class="a cell" style="animation-delay:{w * .03 + row * .02:.2f}s">{cell}</g>')
    c.add(c.text(f'{total:,} contributions', 28, 46, 28, INK, 800), c.text('less', 662, 220, 12, MUTED, 600))
    for i, key in enumerate(looks):
        kind, fill, size = looks[key]
        c.add(shape(kind, 702 + i * 20, 216, size, fill))
    c.add(c.text('more', 832, 220, 12, MUTED, 600, 'end'))
    c.add(c.text('Every shape is a day. The blue circles are the days I forgot to sleep.', 28, 220, 14, INK, 400, maxw=640))
    # a ball with eyes that patrols the top of the map
    c.css = ('.roll{animation:roll 11s ease-in-out infinite alternate}@keyframes roll{to{transform:translateX(468px)}}'
             '.hop{animation:hop .55s cubic-bezier(.3,0,.5,1) infinite alternate}@keyframes hop{to{transform:translateY(-12px)}}')
    c.add('<g class="roll"><g class="hop">', mascot('circle', 340, 46, 17, TERRA), '</g></g>', c.frame())
    c.save('contributions')


def per_day(repos, days):
    """Commits on each of `days`, summed over every repository."""
    counts = {d['date']: 0 for d in days}
    for repo in repos:
        for node in repo['contributions']['nodes']:
            day = node['occurredAt'][:10]
            if day in counts:
                counts[day] += node['commitCount']
    return counts


def commits(counts):
    total, top = sum(counts.values()), max(counts.values()) or 1
    c = Card(880, 320, f'Commits per day, last {len(counts)} days: {total} in total. '
             + ', '.join(f'{d}: {n}' for d, n in counts.items() if n))
    c.css = ('.line{stroke-dasharray:1;animation:line 1.6s cubic-bezier(.23,1,.32,1) backwards}'
             '@keyframes line{from{stroke-dashoffset:1}}')
    c.add(c.plate(SAND), c.text('Commits, day by day', 28, 46, 28, INK, 800),
          c.text(f'{total:,} in the last {len(counts)} days', 846, 44, 16, MUTED, 600, 'end'))
    base, tall, step, values = 266, 170, 824 / len(counts), list(counts.values())
    points = [(28 + (i + .5) * step, base - tall * n / top) for i, n in enumerate(values)]
    path = 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in points)
    c.add(f'<path d="{path}L{points[-1][0]:.1f} {base}L{points[0][0]:.1f} {base}Z" fill="{COBALT}" opacity=".16"/>',
          f'<path class="line" pathLength="1" d="{path}" fill="none" stroke="{COBALT}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
    for i, ((day, n), (x, y)) in enumerate(zip(counts.items(), points)):
        when = date.fromisoformat(day)
        if (len(values) - 1 - i) % 5 == 0:  # every fifth day, counting back from today
            c.add(c.text(str(when.day), x, base + 18, 11, INK, 600, 'middle'))
        if n:
            c.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{TERRA if n == top else COBALT}" stroke="{SAND}" stroke-width="2"/>')
            # label only peaks, so numbers never sit on each other or the line
            if n > max(values[max(i - 3, 0):i], default=0) and n >= max(values[i + 1:i + 4], default=0):
                c.add(c.text(str(n), x, y - 10, 12, INK, 800, 'middle'))
        # the first month is skipped when the next one starts right beside it
        if when.day == 1 or i == 0 and (when + timedelta(days=2)).month == when.month:
            c.add(c.text(when.strftime('%b'), x - step / 2 + 3, base + 36, 12, MUTED, 600))
    c.add(f'<rect x="28" y="{base}" width="824" height="3" fill="{INK}"/>', c.frame())
    c.save('commits-line')


def language_sizes(repos):
    sizes = {}
    for repo in repos:
        for edge in repo['languages']['edges']:
            name = edge['node']['name']
            if name != 'Jupyter Notebook':  # notebook outputs are bytes, not code
                sizes[name] = sizes.get(name, 0) + edge['size']
    return sizes


def site_data(data, days, counts):
    """The same public numbers as the cards, for the website to read. No timestamp, so an unchanged hour commits nothing."""
    u = data['user']
    cc = u['contributionsCollection']
    levels = ('NONE', 'FIRST_QUARTILE', 'SECOND_QUARTILE', 'THIRD_QUARTILE', 'FOURTH_QUARTILE')
    current, longest = streaks(days)
    sizes = language_sizes(u['repositories']['nodes'])
    merged = sorted(data['merged']['nodes'], key=lambda n: n['mergedAt'], reverse=True)[:6]
    out = {
        'total': cc['contributionCalendar']['totalContributions'],
        'commits': cc['totalCommitContributions'],
        'pullRequests': cc['totalPullRequestContributions'],
        'mergedElsewhere': data['merged']['issueCount'],
        'repos': u['all']['totalCount'],
        'streak': {'current': current, 'longest': longest},
        'calendar': [[d['date'], d['contributionCount'], levels.index(d['contributionLevel'])] for d in days],
        'perDay': [[day, n] for day, n in counts.items()],
        'languages': [[name, round(100 * size / sum(sizes.values()), 1)]
                      for name, size in sorted(sizes.items(), key=lambda kv: -kv[1])[:6]],
        'merged': [{'repo': n['repository']['name'], 'number': n['number'], 'title': n['title'],
                    'url': n['url'], 'mergedAt': n['mergedAt']} for n in merged],
    }
    with open(os.path.join(OUT, 'github.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, separators=(',', ':'))


def languages(repos):
    sizes = language_sizes(repos)
    total = sum(sizes.values())
    top = sorted(sizes.items(), key=lambda kv: -kv[1])[:6]
    colours = (OCHRE, ORANGE, GRASS, TERRA, CREAM, COBALT)
    c = Card(430, 320, 'Top languages in my public repositories: ' + ', '.join(f'{n} {100 * s / total:.0f}%' for n, s in top))
    c.add(c.plate(NIGHT), c.text('What I write', 26, 52, 27, CREAM, 800),
          c.text('public repos, forks and notebooks left out', 26, 76, 13, CREAM))
    x = 26.0
    for i, (_, size) in enumerate(top):
        w = 372 * size / sum(s for _, s in top)
        c.add(f'<rect class="grow" style="animation-delay:{i * .15}s" x="{x:.1f}" y="94" width="{w:.1f}" height="26" fill="{colours[i]}"/>')
        x += w
    for i, (name, size) in enumerate(top):
        y = 156 + i * 28
        c.add(f'<g class="in" style="animation-delay:{i * .1}s">',
              shape(('circle', 'square', 'triangle')[i % 3], 36, y - 6, 8, colours[i], 'pop', i * -.4),
              c.text(name, 56, y, 17, CREAM, 600), c.text(f'{100 * size / total:.1f}%', 396, y, 17, CREAM, 800, 'end'), '</g>')
    c.add(c.frame())
    c.save('languages')


def recent(nodes):
    c = Card(430, 320, 'Latest merged pull requests: ' + '; '.join(f'{n["repository"]["name"]} {n["title"]}' for n in nodes))
    c.add(c.plate(TEAL), c.text('Fresh merges', 26, 52, 27, CREAM, 800), mascot('square', 374, 44, 22, OCHRE))
    for i, n in enumerate(nodes):
        y = 96 + i * 44
        title = drawable(n['title'])
        if width(title, 13.5) > 340:
            while width(title + '...', 13.5) > 340:
                title = title[:-1]
            title = title.rstrip() + '...'
        c.add(f'<g class="in" style="animation-delay:{i * .15}s">', shape('circle', 34, y - 5, 6, OCHRE, 'pop', i * -.5),
              c.text(f'{n["repository"]["name"]} #{n["number"]}', 52, y, 15, CREAM, 800, maxw=340),
              c.text(title, 52, y + 19, 13.5, CREAM), '</g>')
    c.add(c.frame())
    c.save('recent')


# ----------------------------------------------------------------

def main():
    # self-check for the only real logic here
    demo = [{'contributionCount': n} for n in (1, 1, 1, 0, 2, 2, 0)]
    assert streaks(demo) == (2, 3) and streaks(demo[:-1]) == (2, 3) and streaks(demo[:4]) == (3, 3)
    repo = {'contributions': {'nodes': [{'occurredAt': '2026-01-01T08:00:00Z', 'commitCount': 2},
                                        {'occurredAt': '2025-01-01T08:00:00Z', 'commitCount': 9}]}}
    assert per_day([repo, repo], [{'date': '2026-01-01'}, {'date': '2026-01-02'}]) == {'2026-01-01': 4, '2026-01-02': 0}

    for draw in (hero, numbers, projects, ragflow, trophies, experience, tools, contact, buttons, footer):
        draw()
    heading('work', 'Work', 'Eight builds, each with a number.', TERRA)
    heading('oss', 'Open source', 'Fixes that other people agreed to keep.', TEAL)
    heading('github', 'GitHub', '', COBALT)
    heading('trophies', 'Trophies', 'Proof that sleep is optional.', ORANGE, INK)
    heading('experience', 'Experience', 'Where I have been useful.', BROWN)
    heading('tools', 'Tools', 'Things I reach for.', INK)

    if '--static' in sys.argv:
        return
    data = fetch()
    calendar = data['user']['contributionsCollection']['contributionCalendar']
    days = [d for week in calendar['weeks'] for d in week['contributionDays']]
    stats(data)
    streak(days)
    contributions(calendar['weeks'], calendar['totalContributions'])
    counts = per_day(data['user']['month']['commitContributionsByRepository'], days[-DAYS:])
    commits(counts)
    site_data(data, days, counts)
    ticker(data['merged']['issueCount'])
    languages(data['user']['repositories']['nodes'])
    # search cannot sort by merge date, so sort here
    latest = sorted(data['merged']['nodes'], key=lambda n: n['mergedAt'], reverse=True)
    # the two RAGFlow fixes are already on the big card above
    opensource([n for n in latest if not (n['repository']['name'] == 'ragflow' and n['number'] in (24384, 24386))][:6])
    recent(latest[:5])


if __name__ == '__main__':
    main()
