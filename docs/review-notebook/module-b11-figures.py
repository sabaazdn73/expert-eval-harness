"""Bridge Module B11 figures.

  - fig-b11-01: KU Leuven's overview of KW51 (diagonals 1-16, bearings N1-N4), as published, not redrawn;
  - fig-b11-02 to 04: drawn from the tracked modal data with the numbers of module-b11-calc.py.

Run: python3 module-b11-figures.py KW51_DIR
  KW51_DIR holds fe_model/overview.pdf and monitoring/trackedmodes/trackedmodes.mat
  (Zenodo records 17366772 and 3745914, CC BY-NC-SA 4.0). Needs pdftoppm (poppler), Pillow, NumPy, SciPy.
"""
import contextlib
import datetime as dt
import importlib.util
import io
import math
import os
import subprocess
import sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'figures')
KW = sys.argv[1]
sys.argv = [sys.argv[0], os.path.join(KW, 'monitoring', 'trackedmodes', 'trackedmodes.mat')]
with contextlib.redirect_stdout(io.StringIO()):
    spec = importlib.util.spec_from_file_location('b11', os.path.join(HERE, 'module-b11-calc.py'))
    C = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(C)
R = C.R

# ---------------------------------------------------------------- fig 1: the published overview
tmp = '/tmp/b11overview'
subprocess.run(['pdftoppm', '-r', '200', '-png', '-singlefile', os.path.join(KW, 'fe_model', 'overview.pdf'), tmp],
               check=True, stderr=subprocess.DEVNULL)
im = Image.open(tmp + '.png').convert('RGB')
bb = Image.eval(im.convert('L'), lambda v: 255 - v).getbbox()
im = im.crop((max(bb[0] - 20, 0), max(bb[1] - 20, 0), min(bb[2] + 20, im.width), min(bb[3] + 20, im.height)))
im = im.resize((1400, int(im.height * 1400 / im.width)), Image.LANCZOS).quantize(64, dither=Image.NONE)
im.save(os.path.join(OUT, 'fig-b11-01-overview.png'), optimize=True)
print('fig-b11-01-overview.png', im.size, os.path.getsize(os.path.join(OUT, 'fig-b11-01-overview.png')) // 1024, 'kB')

# ---------------------------------------------------------------- SVG helpers (as in module-b1-figures.py)
STYLE = ('<style>text{font-family:Inter,Helvetica,Arial,sans-serif;fill:#2C2C2A}'
         '.t{font-size:13px}.ts{font-size:12px;fill:#444441}.tt{font-size:15px;font-weight:600;fill:#2C2C2A}'
         '.halo{paint-order:stroke;stroke:#FFFFFF;stroke-width:4px;stroke-linejoin:round}'
         '.pw{fill:#534AB7;fill-opacity:.45}.pc{fill:#B5520F;fill-opacity:.45}</style>')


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


t, F, TS = C.t, C.F, C.TS
dn = C.dn
INK, GRID, WARM, COLD, ACC = '#2C2C2A', '#E5E3DC', '#534AB7', '#B5520F', '#0F6E56'

# ---------------------------------------------------------------- fig 2: mode 13 against steel temperature, Phase I
a, b, sd = C.FIT[13]
W, H = 760, 440
L0, R0, T0, B0 = 70, 740, 56, 380
x_lo, x_hi, y_lo, y_hi = -4, 32, 6.20, 6.75
fx = lambda v: L0 + (v - x_lo) / (x_hi - x_lo) * (R0 - L0)
fy = lambda v: B0 - (v - y_lo) / (y_hi - y_lo) * (B0 - T0)
body = [text(20, 28, 'KW51 mode 13 against steel surface temperature, hourly, before the retrofit', 'tt')]
for v in np.arange(6.2, 6.76, 0.1):
    body.append(line(L0, fy(v), R0, fy(v), GRID, 1))
    body.append(text(L0 - 8, fy(v) + 4, f'{v:.1f}', 'ts', 'end'))
for v in range(0, 31, 5):
    body.append(line(fx(v), B0, fx(v), B0 + 4, '#5F5E5A', 1))
    body.append(text(fx(v), B0 + 18, f'{v}', 'ts', 'middle'))
body.append(line(fx(2), T0, fx(2), B0, '#B4B2A9', 1, '4 3'))
body.append(text(fx(2) + 5, B0 - 8, '2 °C', 'ts'))
body.append(text((L0 + R0) / 2, B0 + 38, 'steel surface temperature tBD31A (°C)', 'ts', 'middle'))
body.append(text(18, T0 - 10, 'Hz', 'ts'))
y = F[:, 12]
ok = C.PRE & np.isfinite(y) & np.isfinite(TS) & (y > y_lo) & (y < y_hi) & (TS > x_lo) & (TS < x_hi)
for T, v in zip(TS[ok], y[ok]):
    body.append(f'<circle class="{"pw" if T >= 2 else "pc"}" cx="{fx(T):.1f}" cy="{fy(v):.1f}" r="1.5"/>')
body.append(line(fx(2), fy(a + b * 2), fx(30), fy(a + b * 30), INK, 2))
body.append(line(fx(-3), fy(a - b * 3), fx(2), fy(a + b * 2), INK, 1.5, '5 4'))
body.append(text(fx(9), fy(6.40),
                 f'fit on hours at 2 °C or more: f = {a:.4f} {b:+.5f} T  (R² {R["11.6 mode 13 R2"]:.2f})', 'ts', 'start', True))
body.append(text(fx(3), fy(6.60),
                 f'below 0 °C the median is {R["11.6 mode 13 median residual below 0 C Hz"]:.3f} Hz above the line, '
                 f'{R["11.6 mode 13 median residual below 0 C in sd"]:.0f} residual standard deviations', 'ts', 'start', True))
body.append(f'<circle cx="{R0 - 170}" cy="{H - 14}" r="4" fill="{WARM}"/>')
body.append(text(R0 - 160, H - 10, '2 °C or more', 'ts'))
body.append(f'<circle cx="{R0 - 70}" cy="{H - 14}" r="4" fill="{COLD}"/>')
body.append(text(R0 - 60, H - 10, 'below 2 °C', 'ts'))
body.append(text(20, H - 10, f'{ok.sum():,} hourly values, 22 Nov 2018 to 14 May 2019', 'ts'))
svg('fig-b11-02-frost.svg', W, H, 'Mode 13 against temperature, before the retrofit',
    'Hourly natural frequency of KW51 mode 13 against steel surface temperature before the retrofit, with the linear '
    'fit on hours at 2 degrees C or more; the cold hours sit well above the line.', body)

# ---------------------------------------------------------------- fig 3: control chart on warm days
X = C.XW
ph1, stat, h = C.CH[1.0]
t0, t1 = dn(2018, 11, 20), dn(2020, 1, 16)
W, H = 900, 420
L0, R0, T0, B0 = 76, 880, 56, 360
fx = lambda d: L0 + (d - t0) / (t1 - t0) * (R0 - L0)
lo, hi = -1, 4.5                                   # log10 of the statistic
fy = lambda v: B0 - (min(max(math.log10(max(v, 0.1)), lo), hi) - lo) / (hi - lo) * (B0 - T0)
body = [text(20, 28, 'Detecting the retrofit: Hotelling T² of daily residuals of modes 6, 9 and 13, warm days only', 'tt')]
r0, r1 = fx(dn(2019, 5, 15)), fx(dn(2019, 9, 27))
body.append(f'<rect x="{r0:.1f}" y="{T0}" width="{r1 - r0:.1f}" height="{B0 - T0}" fill="#F1EFE8"/>')
body.append(text((r0 + r1) / 2, B0 - 10, 'works, 15 May to 27 Sep 2019', 'ts', 'middle'))
for e in range(0, 5):
    v = 10 ** e
    body.append(line(L0, fy(v), R0, fy(v), GRID, 1))
    body.append(text(L0 - 8, fy(v) + 4, f'{v:,}', 'ts', 'end'))
body.append(line(L0, fy(h), R0, fy(h), COLD, 1.5, '6 4'))
body.append(text(L0 + 6, fy(h) - 6, f'limit {h:.1f} (99th percentile of the Phase I days)', 'ts', 'start', True))
for d, s, p in zip(X[:, 0], stat, ph1):
    col = WARM if p else ACC
    body.append(f'<circle cx="{fx(d + 0.5):.1f}" cy="{fy(s):.1f}" r="2.2" fill="{col}"/>')
body.append(text(fx(dn(2019, 2, 1)), fy(0.13), f'Phase I: {int(ph1.sum())} warm days before 15 May 2019', 'ts', 'middle', True))
body.append(text(fx(dn(2019, 11, 25)), fy(600), f'after: {R["11.7 warm days lam 1.0: share of them above the limit %"]:.0f}% of '
                 f'{R["11.7 warm days lam 1.0: days after the works"]:.0f} days above', 'ts', 'middle', True))
for yy, mm in ((2018, 12), (2019, 3), (2019, 6), (2019, 9), (2019, 12)):
    x = fx(dn(yy, mm, 1))
    body.append(line(x, B0, x, B0 + 4, '#5F5E5A', 1))
    body.append(text(x, B0 + 18, f'{dt.date(yy, mm, 1):%b %Y}', 'ts', 'middle'))
body.append(text(20, H - 12, 'Days with steel surface temperature of 2 °C or more all day and at least 12 hourly values of each mode. '
                 'Log scale.', 'ts'))
svg('fig-b11-03-control-chart.svg', W, H, 'Control chart of the daily residuals',
    'Daily Hotelling T-squared statistic of the temperature-corrected residuals of KW51 modes 6, 9 and 13, on days '
    'with steel temperature of 2 degrees C or more, with the limit set from the days before the works.', body)

# ---------------------------------------------------------------- fig 4: frequency shift against MAC, all modes
CLS = {1: 'arch', 2: 'arch', 4: 'arch', 7: 'arch', 8: 'arch', 14: 'arch', 3: 'lateral deck', 11: 'lateral deck',
       5: 'vertical', 6: 'vertical', 10: 'vertical', 12: 'vertical', 13: 'vertical', 9: 'torsional'}
COL = {'arch': '#534AB7', 'lateral deck': '#B5520F', 'vertical': '#0F6E56', 'torsional': '#854F0B'}
W, H = 860, 560
L0, R0, T0 = 250, 640, 70
row = 29
x_lo, x_hi = -1.5, 3.0
fx = lambda v: L0 + (v - x_lo) / (x_hi - x_lo) * (R0 - L0)
body = [text(20, 28, 'After the retrofit: frequency shift and mode-shape MAC, all 14 tracked modes', 'tt')]
body.append(text(20, 50, 'mode, median before (Hz), type', 'ts'))
body.append(text((L0 + R0) / 2, 50, 'shift at the same temperature (%)', 'ts', 'middle'))
body.append(text(R0 + 70, 50, 'MAC after to before', 'ts'))
for v in np.arange(-1, 3.01, 1):
    body.append(line(fx(v), T0 - 6, fx(v), T0 + 14 * row, GRID if v else '#8E8C85', 1))
    body.append(text(fx(v), T0 + 14 * row + 16, f'{v:+.0f}' if v else '0', 'ts', 'middle'))
for i, j in enumerate(range(1, 15)):
    yc = T0 + i * row + row / 2
    c = COL[CLS[j]]
    s = R[f'11.8 mode {j} shift after, temperature adjusted %']
    m = R[f'11.8 mode {j} MAC(mean after, mean before)']
    body.append(text(20, yc + 4, f'{j}', 't'))
    body.append(text(48, yc + 4, f'{R[f"11.8 mode {j} median before Hz (steel >= 2 C)"]:.3f}', 'ts'))
    body.append(text(110, yc + 4, CLS[j], 'ts'))
    x0, x1 = sorted((fx(0), fx(s)))
    body.append(f'<rect x="{x0:.1f}" y="{yc - 8:.1f}" width="{max(x1 - x0, 1):.1f}" height="16" rx="2" fill="{c}"/>')
    body.append(text(fx(s) + (6 if s >= 0 else -6), yc + 4, f'{s:+.2f}', 'ts', 'start' if s >= 0 else 'end', True))
    body.append(text(R0 + 70, yc + 4, f'{m:.4f}', 't' if m < 0.99 else 'ts'))
body.append(text(20, H - 30, 'Shift: median after the works minus the line fitted before them, hours at 2 °C or more. '
                 'MAC: mean shapes on the six deck accelerometers,', 'ts'))
body.append(text(20, H - 12, 'before (to 14 May 2019) and after (from 27 Sep 2019). Types as in the KU Leuven plotting script.', 'ts'))
svg('fig-b11-04-shift-mac.svg', W, H, 'Frequency shift and MAC after the retrofit',
    'For each of the 14 tracked modes of KW51: the change of natural frequency after the retrofit at the same '
    'temperature, as a bar, and the modal assurance criterion between the mean mode shapes before and after.', body)
