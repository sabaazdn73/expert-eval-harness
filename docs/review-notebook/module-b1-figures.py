"""Bridge Module B1 figures.

Two kinds of figure:
  - crops of the KW51 blueprints and of a BIRM photograph, as published (no redrawing);
  - figures drawn from computed numbers (module-b1-calc.py), to scale with the real dimensions.

Run: python3 module-b1-figures.py KW51_DIR BIRM_PDF
  KW51_DIR holds fe_model/blueprints/*.pdf and monitoring/trackedmodes/trackedmodes.mat
  (Zenodo records 17366772 and 3745914, CC BY-NC-SA 4.0); BIRM_PDF is FHWA-NHI-23-024 (2022).
Needs pdftoppm and pdfimages (poppler), Pillow, NumPy and SciPy.
"""
import glob
import io
import math
import os
import subprocess
import sys
import contextlib
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'figures')
sys.argv_saved = list(sys.argv)
KW = sys.argv[1]
BIRM = sys.argv[2]
sys.argv = [sys.argv[0]]
with contextlib.redirect_stdout(io.StringIO()):
    import importlib.util
    spec = importlib.util.spec_from_file_location('b1', os.path.join(HERE, 'module-b1-calc.py'))
    C = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(C)
BP = os.path.join(KW, 'fe_model', 'blueprints')


def bp(label):
    return glob.glob(os.path.join(BP, f'(KW51 - {label})*.pdf'))[0]


def crop(pdf, dpi, box, out, width, colours=None):
    """box in points (x0, y0, x1, y1) on the page as displayed; save a PNG at the given width."""
    x0, y0, x1, y1 = box
    s = dpi / 72.0
    tmp = os.path.join('/tmp', 'b1crop')
    subprocess.run(['pdftoppm', '-r', str(dpi), '-x', str(int(x0 * s)), '-y', str(int(y0 * s)),
                    '-W', str(int((x1 - x0) * s)), '-H', str(int((y1 - y0) * s)), '-png', '-singlefile',
                    pdf, tmp], check=True, stderr=subprocess.DEVNULL)
    im = Image.open(tmp + '.png').convert('RGB')
    h = int(im.height * width / im.width)
    im = im.resize((width, h), Image.LANCZOS)
    if colours:
        im = im.quantize(colours, dither=Image.NONE)
    else:
        im = im.convert('L')
    im.save(os.path.join(OUT, out), optimize=True)
    print(out, im.size, os.path.getsize(os.path.join(OUT, out)) // 1024, 'kB')


# ---------------------------------------------------------------- crops of the blueprints
PT = 72 / 25                                   # points per pixel of the 25 dpi previews
crop(bp('01A'), 150, (37 * PT, 330 * PT, 752 * PT, 563 * PT), 'fig-b1-01-kw51-elevation.png', 1600)
crop(bp('06'), 150, (40 * PT, 60 * PT, 790 * PT, 560 * PT), 'fig-b1-03-deck-section.png', 1600)
crop(bp('01A'), 200, (1040 * PT, 20 * PT, 1222 * PT, 252 * PT), 'fig-b1-06-materials.png', 1100)
crop(bp('13'), 150, (20 * PT, 290 * PT, 1230 * PT, 573 * PT), 'fig-b1-07-bearings.png', 1800)
crop(bp('05A'), 150, (30 * PT, 80 * PT, 385 * PT, 515 * PT), 'fig-b1-06b-node5.png', 1100)
# retrofit drawing (rotated page): the bridge view and the steel table, as displayed
retro = glob.glob(os.path.join(BP, 'ST_229*.pdf'))[0]
crop(retro, 150, (12350 * 72 / 150, 60 * 72 / 150, 14750 * 72 / 150, 1660 * 72 / 150),
     'fig-b1-08-retrofit.png', 1600, colours=256)

# ---------------------------------------------------------------- BIRM Figure 10.1.63 (FHWA)
subprocess.run(['pdfimages', '-f', '788', '-l', '788', '-j', BIRM, '/tmp/birm788'], check=True)
im = Image.open('/tmp/birm788-000.jpg')
im.save(os.path.join(OUT, 'fig-b1-02-tied-arch-birm.jpg'), quality=85, optimize=True)
print('fig-b1-02-tied-arch-birm.jpg', im.size)

# ---------------------------------------------------------------- SVG helpers (house style)
STYLE = ('<style>text{font-family:"DejaVu Sans",Arial,sans-serif}'
         '.t{font-size:14px;fill:#2C2C2A}.ts{font-size:12px;fill:#5F5E5A}.th{font-size:14px;font-weight:600;fill:#2C2C2A}'
         '.tt{font-size:15px;font-weight:600;fill:#2C2C2A}'
         '.halo{paint-order:stroke;stroke:#FFFFFF;stroke-width:4px;stroke-linejoin:round}</style>')


def svg(name, w, h, title, desc, body):
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
         f'{STYLE}<title>{title}</title><desc>{desc}</desc>'
         f'<rect x="0" y="0" width="{w}" height="{h}" fill="#FFFFFF"/>' + ''.join(body) + '</svg>')
    open(os.path.join(OUT, name), 'w').write(s)
    print(name, len(s) // 1024, 'kB')


def text(x, y, s, cls='t', anchor='start', halo=False):
    h = ' halo' if halo else ''
    return f'<text class="{cls}{h}" x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}">{s}</text>'


def line(x1, y1, x2, y2, col='#2C2C2A', w=1.5, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="{w}"{d}/>'


def arrow(x1, y1, x2, y2, col='#993C1D', w=2.2):
    a = math.atan2(y2 - y1, x2 - x1)
    hx = [x2 - 11 * math.cos(a - 0.4), x2 - 11 * math.cos(a + 0.4)]
    hy = [y2 - 11 * math.sin(a - 0.4), y2 - 11 * math.sin(a + 0.4)]
    return (line(x1, y1, x2, y2, col, w) +
            f'<polygon points="{x2:.1f},{y2:.1f} {hx[0]:.1f},{hy[0]:.1f} {hx[1]:.1f},{hy[1]:.1f}" fill="{col}"/>')


R = C.R
fmt = lambda v: f'{v:,.0f}'

# ---------------------------------------------------------------- fig 4: structure depth, to scale
W, H = 760, 340
sc = 26.0                                       # px per m (both directions)
x0, yr = 60, 110                                # left edge, top of deck plate
body = [text(20, 28, 'Depth of structure below the deck: KW51 and a deck girder of the same span', 'tt')]
d_av = R['1.3 structure depth below deck plate m']
d_ov = R['1.3 overall depth 0.040L m']
d_ib = R['1.3 I-beam portion 0.033L m']
cols = [('KW51 (blueprint KW51-06)', d_av, '#0F6E56', 'deck plate (0.000) to flange (-1.202)'),
        ('Deck girder, overall 0.040L', d_ov, '#993C1D', 'AASHTO Table 2.5.2.6.3-1, L = 114.198 m'),
        ('Deck girder, I-beam 0.033L', d_ib, '#854F0B', 'same table, steel portion only')]
body.append(line(x0 - 20, yr, W - 30, yr, '#5F5E5A', 1, '6 4'))
body.append(text(W - 30, yr - 8, 'top of deck plate; the track sits above this line', 'ts', 'end'))
for i, (lab, d, col, src) in enumerate(cols):
    cx = x0 + 40 + i * 230
    body.append(f'<rect x="{cx:.1f}" y="{yr:.1f}" width="120" height="{d * sc:.1f}" fill="{col}" fill-opacity="0.18" stroke="{col}"/>')
    body.append(text(cx + 60, yr + d * sc / 2 + 5, f'{d:.2f} m', 'th', 'middle', True))
    body.append(text(cx + 60, yr + d * sc + 22, lab, 'ts', 'middle'))
    body.append(text(cx + 60, yr + d * sc + 38, src, 'ts', 'middle'))
body.append(text(20, H - 30, f'Drawn to scale ({sc:.0f} px per m). With the same track on top, a deck girder of this depth', 'ts'))
body.append(text(20, H - 12, f'would put the rail about {R["1.3 rail rise for a deck girder, same track m"]:.2f} m higher, or take that much out of the clearance over the canal.', 'ts'))
svg('fig-b1-04-construction-depth.svg', W, H, 'Structure depth against a deck girder',
    f'Below the top of its deck plate KW51 has {d_av:.2f} m of structure (blueprint KW51-06). A simply supported '
    f'steel deck girder of the same span would have a traditional minimum overall depth of {d_ov:.2f} m.', body)

# ---------------------------------------------------------------- fig 5: one arch plane, to scale, with forces
W, H = 900, 390
s = 7.0                                        # px per m
ox, oy = 45, 300                               # x = 0, z = 0
P = lambda x, z: (ox + x * s, oy - z * s)
body = [text(20, 28, 'KW51, one arch plane drawn from the FE model geometry, permanent load of the model', 'tt')]
xs = np.linspace(C.X_A0, C.X_A1, 200)
pts = ' '.join(f'{P(x, C.z_arch(x))[0]:.1f},{P(x, C.z_arch(x))[1]:.1f}' for x in xs)
body.append(f'<polyline points="{pts}" fill="none" stroke="#534AB7" stroke-width="3"/>')
body.append(line(*P(C.xn[0], C.Z_GIRDER), *P(C.xn[-1], C.Z_GIRDER), '#0F6E56', 4))
for l, u in C.pairs:
    body.append(line(*P(l, C.Z_CONN), *P(u, C.z_arch(u)), '#5F5E5A', 1.4))
for xb, lab, free in ((C.X_B, 'fixed (Brussels)', False), (C.X_L, 'sliding (Leuven)', True)):
    bx, by = P(xb, C.Z_GIRDER)
    body.append(f'<polygon points="{bx:.1f},{by + 3:.1f} {bx - 9:.1f},{by + 16:.1f} {bx + 9:.1f},{by + 16:.1f}" fill="none" stroke="#2C2C2A"/>')
    if free:
        body.append(f'<circle cx="{bx - 5:.1f}" cy="{by + 20:.1f}" r="3.2" fill="none" stroke="#2C2C2A"/>')
        body.append(f'<circle cx="{bx + 5:.1f}" cy="{by + 20:.1f}" r="3.2" fill="none" stroke="#2C2C2A"/>')
        body.append(line(bx - 12, by + 24, bx + 12, by + 24, '#2C2C2A', 1))
    else:
        body.append(line(bx - 12, by + 17, bx + 12, by + 17, '#2C2C2A', 1))
    body.append(text(bx, by + 40, lab, 'ts', 'middle'))
mx, mz = P(C.X_MID, C.Z_GIRDER)
_, ma = P(C.X_MID, C.z_top)
body.append(line(mx, ma, mx, mz, '#993C1D', 1, '4 3'))
body.append(text(mx + 6, (ma + mz) / 2, f'f = {R["1.5 lever arm f (arch axis to girder axis) m"]:.2f} m', 'ts', halo=True))
body.append(arrow(mx + 120, ma - 14, mx + 40, ma - 14))
body.append(text(mx + 128, ma - 9, f'arch {fmt(R["1.5 frame2d arch force at crown kN"])} kN compression', 'ts', halo=True))
body.append(arrow(mx + 40, mz + 18, mx + 120, mz + 18, '#0F6E56'))
body.append(text(mx + 128, mz + 23, f'tie {fmt(R["1.5 frame2d tie force at midspan kN"])} kN tension', 'ts', halo=True))
body.append(text(20, 60, f'Hand: H = M0 / f = {fmt(R["1.5 M0 at midspan kNm"])} / {R["1.5 lever arm f (arch axis to girder axis) m"]:.2f} = '
                 f'{fmt(R["1.5 H = M0/f kN"])} kN per plane, under {fmt(R["1.5 load on one plane kN"])} kN of permanent load on the plane.', 'ts'))
body.append(text(20, 78, f'frame2d: {fmt(R["1.5 frame2d tie force at midspan kN"])} kN in the tie at midspan '
                 f'({100 * R["1.5 frame2d / hand"]:.1f}% of the hand value); the tie bends '
                 f'with at most {fmt(R["1.5 frame2d largest tie sagging moment kNm"])} kNm.', 'ts'))
body.append(text(20, H - 10, f'Bearing span {C.SPAN:.3f} m, arch chord {R["1.1 arch chord (end to end) m"]:.1f} m, '
                 f'16 diagonals per plane. Scale {s:.0f} px per m, both directions.', 'ts'))
svg('fig-b1-05-tie-thrust.svg', W, H, 'The tie carries the arch thrust',
    'Elevation of one arch plane of KW51 drawn from the coordinates in the published finite element model, with '
    'the tie force at midspan by hand and by a plane frame model.', body)

# ---------------------------------------------------------------- fig 9: natural frequencies, real data
import scipy.io as sio
import datetime as dt
md = sio.loadmat(os.path.join(KW, 'monitoring', 'trackedmodes', 'trackedmodes.mat'),
                 squeeze_me=True, struct_as_record=False)['modes']
t, fq, Ts = md.sdn, md.f, md.env[:, 0]
t0 = dt.date(2018, 10, 1).toordinal() + 366
t1 = dt.date(2020, 1, 16).toordinal() + 366
W, H = 900, 440
L0, R0, T0, B0 = 70, 880, 60, 300
fx = lambda d: L0 + (d - t0) / (t1 - t0) * (R0 - L0)
f_lo, f_hi = 2.45, 3.10
fy = lambda v: B0 - (v - f_lo) / (f_hi - f_lo) * (B0 - T0)
body = [text(20, 28, 'KW51 natural frequencies of two vertical modes, daily median, Oct 2018 to Jan 2020', 'tt')]
r0 = fx(dt.date(2019, 5, 15).toordinal() + 366); r1 = fx(dt.date(2019, 9, 27).toordinal() + 366)
body.append(f'<rect x="{r0:.1f}" y="{T0}" width="{r1 - r0:.1f}" height="{B0 - T0}" fill="#F1EFE8"/>')
body.append(text((r0 + r1) / 2, T0 + 16, 'retrofit', 'ts', 'middle'))
for v in np.arange(2.5, 3.11, 0.1):
    body.append(line(L0, fy(v), R0, fy(v), '#E5E3DC', 1))
    body.append(text(L0 - 8, fy(v) + 4, f'{v:.1f}', 'ts', 'end'))
body.append(text(18, (T0 + B0) / 2, 'Hz', 'ts'))
days = np.floor(t)
for j, col in ((5, '#534AB7'), (6, '#0F6E56')):
    ok = np.isfinite(fq[:, j - 1]) & (fq[:, j - 1] > f_lo) & (fq[:, j - 1] < f_hi)
    for d in np.unique(days[ok]):
        v = np.median(fq[ok & (days == d), j - 1])
        body.append(f'<circle cx="{fx(d + 0.5):.1f}" cy="{fy(v):.1f}" r="1.6" fill="{col}"/>')
body.append(text(R0, fy(2.62), 'mode 5', 'ts', 'end', True))
body.append(text(R0, fy(3.03), 'mode 6', 'ts', 'end', True))
# temperature strip
TT0, TB0 = 350, 415
ty = lambda v: TB0 - (v + 10) / 50 * (TB0 - TT0)
okT = np.isfinite(Ts)
for d in np.unique(days[okT]):
    v = np.median(Ts[okT & (days == d)])
    body.append(f'<circle cx="{fx(d + 0.5):.1f}" cy="{ty(v):.1f}" r="1.3" fill="#854F0B"/>')
body.append(line(L0, ty(0), R0, ty(0), '#B4B2A9', 1, '3 3'))
body.append(text(L0 - 8, ty(0) + 4, '0 °C', 'ts', 'end'))
body.append(text(L0 - 8, ty(30) + 4, '30', 'ts', 'end'))
body.append(text(R0, TT0 - 6, 'steel surface temperature, daily median', 'ts', 'end'))
for y, m in ((2018, 10), (2019, 1), (2019, 4), (2019, 7), (2019, 10), (2020, 1)):
    x = fx(dt.date(y, m, 1).toordinal() + 366)
    body.append(line(x, B0, x, B0 + 4, '#5F5E5A', 1))
    body.append(text(x, B0 + 18, f'{dt.date(y, m, 1):%b %Y}', 'ts', 'middle'))
svg('fig-b1-09-frequencies.svg', W, H, 'Natural frequencies before, during and after the retrofit',
    'Daily median of the hourly natural frequencies of modes 5 and 6 from the KU Leuven tracked modal data, '
    'with the retrofit period shaded and the steel surface temperature below.', body)
