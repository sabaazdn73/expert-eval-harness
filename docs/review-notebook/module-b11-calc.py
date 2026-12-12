"""Bridge Module B11, Inspection, rating and monitoring: every number, on railway bridge KW51.

Inputs:
  - the KW51 blueprints and finite element model (Zenodo 17366772): span, tie section, sensor positions;
  - Module B1 (module-b1-calc.py): the tie force of the plane model under the permanent load;
  - the tracked modal data trackedmodes.mat (Zenodo 3745914): hourly natural frequencies, mode shapes
    at the accelerometers, steel surface temperature.
Blueprints, model and data: K. Maes, M. van de Velde and G. Lombaert, Zenodo 2025, doi:10.5281/zenodo.17366771,
and K. Maes and G. Lombaert, Zenodo 2020, doi:10.5281/zenodo.3745914, both CC BY-NC-SA 4.0.
Rules quoted: 23 CFR 650.311 and 49 CFR 237.101 (eCFR), EN 1993-1-1 3.2.6 and Table 3.1.

The monitoring part (B11.5 to B11.8) needs the data file; pass its path as the first argument.
Run: python3 module-b11-calc.py path/to/trackedmodes.mat   (needs module-b1-calc.py and frame2d.py here)
"""
import contextlib
import datetime as dt
import importlib.util
import io
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = sys.argv[1] if len(sys.argv) > 1 else None
sys.argv = sys.argv[:1]
with contextlib.redirect_stdout(io.StringIO()):
    sys.path.insert(0, HERE)
    spec = importlib.util.spec_from_file_location('b1', os.path.join(HERE, 'module-b1-calc.py'))
    B1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(B1)

R = {}


def put(k, v, nd=3):
    R[k] = round(float(v), nd) if not isinstance(v, str) else v
    print(f'{k:<58} {R[k]}')
    return R[k]


# ------------------------------------------------------------------ B11.1 inspection regimes: dates
D = dt.date
put('11.1 days, 15 Jan 2025 to 20 Dec 2026', (D(2026, 12, 20) - D(2025, 1, 15)).days, 0)
last = D(2026, 3, 3)
# 49 CFR 237.101(a): once in each calendar year, and not more than 540 days between inspections
latest = min(last + dt.timedelta(days=540), D(last.year + 1, 12, 31))
put('11.1 49 CFR 237: next inspection after 3 Mar 2026 at the latest', latest.isoformat())
put('11.1 49 CFR 237: days allowed', (latest - last).days, 0)
# 23 CFR 650.311(a)(1)(i) and (e)(2): 24 months, tolerance up to 3 months after the month in which it is due
put('11.1 NBIS 24-month routine after Mar 2026: due month', '2028-03')
put('11.1 NBIS tolerance: inspection by end of', '2028-06-30')

# ------------------------------------------------------------------ B11.2 where to look: thermal movement
ALPHA = 12e-6                                   # 1/K, EN 1993-1-1 3.2.6
SPAN = B1.SPAN                                  # m, bearing to bearing
put('11.2 bearing span m', SPAN, 3)
put('11.2 free movement at the Leuven bearings mm per C', 1000 * ALPHA * SPAN, 3)

# ------------------------------------------------------------------ B11.4 section loss and the margin for traffic
A_TIE = 0.07688                                 # m2, main girder in model_kw51.m
FY = 215e3                                      # kN/m2: S235, 80 mm bottom flange, EN 1993-1-1 Table 3.1 (40 < t <= 80)
N_PERM = B1.R['1.5 frame2d tie force at midspan kN']   # kN, plane model, girder as the tie, permanent load
npl = put('11.4 N_pl = A fy, whole section at 215 MPa kN', A_TIE * FY, 0)
put('11.4 permanent tie force (B1.5) kN', N_PERM, 0)
u = put('11.4 share of N_pl used by permanent load', N_PERM / npl, 3)
m0 = put('11.4 margin left for traffic, intact kN', npl - N_PERM, 0)
for loss in (0.05, 0.10, 0.20):
    m = npl * (1 - loss) - N_PERM
    put(f'11.4 margin with {int(100 * loss)}% section loss kN', m, 0)
    put(f'11.4 margin lost with {int(100 * loss)}% section loss %', 100 * (1 - m / m0), 1)
# share used when the permanent load is factored: 1.25 DC against 0.95 N_pl (LRFR, steel, Strength I),
# or 1.35 G against N_pl / 1.0 (EN 1990 6.10 with the recommended gamma_G and gamma_M0)
for tag, uf in (('1.25 / 0.95', 1.25 * N_PERM / (0.95 * npl)), ('1.35 / 1.0', 1.35 * N_PERM / npl)):
    put(f'11.4 share used, factored {tag}', uf, 3)
    put(f'11.4 margin lost with 10% loss, factored {tag} %', 100 * 0.10 / (1 - uf), 1)
put('11.4 section loss that halves the margin %', 100 * 0.5 * (1 - u), 1)

if DATA is None:
    sys.exit(0)

# ------------------------------------------------------------------ monitoring data
import scipy.io as sio
md = sio.loadmat(DATA, squeeze_me=True, struct_as_record=False)['modes']
t, F, P, env = md.sdn, md.f, md.m, md.env
LE, LM = list(md.labels_env), list(md.labels_m)
TS, TA = env[:, LE.index('tBD31A')], env[:, LE.index('tVL')]
dn = lambda y, mo, d: D(y, mo, d).toordinal() + 366          # MATLAB datenum
date = lambda x: D.fromordinal(int(x) - 366)
PRE = t < dn(2019, 5, 15)                       # Phase I: before the works
POST = t > dn(2019, 9, 27)                      # after the works (as in B1.9)
NM = F.shape[1]

# B11.5 what was measured and what is missing
put('11.5 hourly records', len(t), 0)
put('11.5 first record', date(t[0]).isoformat()); put('11.5 last record', date(t[-1]).isoformat())
for j in range(1, NM + 1):
    put(f'11.5 mode {j} availability %', 100 * np.isfinite(F[:, j - 1]).mean(), 1)
arch = np.isfinite(P[:, :, 6:]).any(axis=(1, 2))
put('11.5 first record with arch channels', date(t[arch][0]).isoformat())
put('11.5 records with arch channels', arch.sum(), 0)
put('11.5 records with arch channels before 27 Sep 2019', (arch & (t < dn(2019, 9, 27))).sum(), 0)
put('11.5 first steel temperature', date(t[np.isfinite(TS)][0]).isoformat())
put('11.2 steel surface temperature min C', np.nanmin(TS), 1)
put('11.2 steel surface temperature max C', np.nanmax(TS), 1)
put('11.2 movement over the recorded steel range mm', 1000 * ALPHA * SPAN * (np.nanmax(TS) - np.nanmin(TS)), 1)
okT = np.isfinite(TS) & np.isfinite(TA)
put('11.6 steel minus air temperature, median C', np.median(TS[okT] - TA[okT]), 2)
put('11.6 steel vs air temperature, correlation', np.corrcoef(TS[okT], TA[okT])[0, 1], 3)
put('11.6 Phase I hours with steel below 0 C', (PRE & (TS < 0)).sum(), 0)
put('11.6 Phase I hours with air below 0 C', (PRE & (TA < 0)).sum(), 0)
put('11.6 Phase I hours with air below 0 C, steel sensor running', (PRE & (TA < 0) & np.isfinite(TS)).sum(), 0)
put('11.6 Phase I lowest steel temperature C', np.nanmin(TS[PRE]), 1)

# B11.6 temperature first: f = a + b T, Phase I, steel temperature >= 2 C
FIT = {}
for j in (3, 5, 6, 9, 13):
    y = F[:, j - 1]
    w = PRE & np.isfinite(y) & np.isfinite(TS) & (TS >= 2)
    b, a = np.polyfit(TS[w], y[w], 1)
    r = y[w] - (a + b * TS[w]); sd = r.std(ddof=2)
    FIT[j] = (a, b, sd)
    put(f'11.6 mode {j} hours in fit', w.sum(), 0)
    put(f'11.6 mode {j} a Hz', a, 4); put(f'11.6 mode {j} b Hz per C', b, 5)
    put(f'11.6 mode {j} b % per C', 100 * b / a, 3)
    put(f'11.6 mode {j} R2', 1 - r.var() / y[w].var(), 3)
    put(f'11.6 mode {j} residual sd Hz', sd, 4)
    c = PRE & np.isfinite(y) & (TS < 0)
    rc = np.median(y[c] - (a + b * TS[c]))
    put(f'11.6 mode {j} hours below 0 C', c.sum(), 0)
    put(f'11.6 mode {j} median residual below 0 C Hz', rc, 4)
    put(f'11.6 mode {j} median residual below 0 C in sd', rc / sd, 1)


# B11.7 detecting the retrofit from daily residuals of modes 6, 9 and 13
def daily(fitted, use_cold, modes=(6, 9, 13)):
    """Daily mean of the standardized residuals; days with at least 12 hourly values of each mode.
    A warm day has every hour with a temperature reading at 2 C or more."""
    day = np.floor(t)
    rows = []
    for d in np.unique(day):
        h = day == d
        if not use_cold and (np.nanmin(TS[h]) < 2 if np.isfinite(TS[h]).any() else True):
            continue
        v = []
        for j in modes:
            a, b, sd = fitted[j]
            rr = (F[h, j - 1] - (a + b * TS[h])) / sd
            rr = rr[np.isfinite(rr)]
            if len(rr) < 12:
                break
            v.append(rr.mean())
        if len(v) == len(modes):
            rows.append((d, *v))
    return np.array(rows)


def chart(X, lam):
    """Hotelling T2 (lam = 1) or MEWMA (Lowry et al. 1992) on the daily vectors; Phase I = before 15 May 2019."""
    ph1 = X[:, 0] < dn(2019, 5, 15)
    mu = X[ph1, 1:].mean(0); S = np.cov(X[ph1, 1:].T)
    Z = np.zeros(X.shape[1] - 1); stat = []
    Sz = lam / (2 - lam) * S
    Si = np.linalg.inv(Sz)
    for x in X[:, 1:] - mu:
        Z = lam * x + (1 - lam) * Z
        stat.append(Z @ Si @ Z)
    stat = np.array(stat)
    h = np.quantile(stat[ph1], 0.99)                # in-sample 99th percentile of Phase I
    return ph1, stat, h


def report(tag, X, lam):
    ph1, stat, h = chart(X, lam)
    put(f'11.7 {tag} lam {lam}: days', len(X), 0)
    put(f'11.7 {tag} lam {lam}: Phase I days', ph1.sum(), 0)
    put(f'11.7 {tag} lam {lam}: limit (Phase I 99th percentile)', h, 2)
    al = X[ph1 & (stat > h), 0]
    put(f'11.7 {tag} lam {lam}: Phase I days above the limit', len(al), 0)
    put(f'11.7 {tag} lam {lam}: Phase I alarm dates', ', '.join(date(d).isoformat() for d in al))
    after = (~ph1) & (stat > h)
    if after.any():
        put(f'11.7 {tag} lam {lam}: first alarm after Phase I', date(X[after, 0][0]).isoformat())
    po = X[:, 0] > dn(2019, 9, 27)
    if po.any():
        put(f'11.7 {tag} lam {lam}: days after the works', po.sum(), 0)
        put(f'11.7 {tag} lam {lam}: share of them above the limit %', 100 * (stat[po] > h).mean(), 1)
    return ph1, stat, h


XW = daily(FIT, use_cold=False)
CH = {}
for lam in (1.0, 0.3):
    CH[lam] = report('warm days', XW, lam)
for k, j in enumerate((6, 9, 13)):
    po = XW[:, 0] > dn(2019, 9, 27); ph = XW[:, 0] < dn(2019, 5, 15)
    put(f'11.7 mode {j} daily residual, Phase I mean (sd units)', XW[ph, k + 1].mean(), 2)
    put(f'11.7 mode {j} daily residual, Phase I sd (sd units)', XW[ph, k + 1].std(ddof=1), 2)
    put(f'11.7 mode {j} daily residual after the works, mean (sd units)', XW[po, k + 1].mean(), 2)
# a rule fixed before looking at the shifts: every mode found in at least 85% of the hours (3, 5, 6, 9, 13)
SEL = tuple(j for j in range(1, NM + 1) if np.isfinite(F[:, j - 1]).mean() >= 0.85)
put('11.7 modes found in at least 85% of the hours', ' '.join(str(j) for j in SEL))
X5 = daily(FIT, use_cold=False, modes=SEL)
for lam in (1.0, 0.3):
    report('five modes', X5, lam)
put('11.7 Phase I days above an interpolated 99th percentile of 145 values', 145 - (int(np.floor(0.99 * 144)) + 1), 0)
XC = daily(FIT, use_cold=True)
for lam in (1.0, 0.3):
    report('all days', XC, lam)
# cold days judged against the chart trained on warm days (Hotelling, lam = 1)
ph1w = XW[:, 0] < dn(2019, 5, 15)
mu, S = XW[ph1w, 1:].mean(0), np.cov(XW[ph1w, 1:].T)
T2 = np.einsum('ij,jk,ik->i', XC[:, 1:] - mu, np.linalg.inv(S), XC[:, 1:] - mu)
h1 = CH[1.0][2]
ph1c = XC[:, 0] < dn(2019, 5, 15)
cold = np.array([np.nanmin(TS[np.floor(t) == d]) < 2 if np.isfinite(TS[np.floor(t) == d]).any() else True
                 for d in XC[:, 0]])
put('11.7 cold Phase I days (min steel < 2 C or no temperature)', (ph1c & cold).sum(), 0)
put('11.7 of them above the warm-day limit', (ph1c & cold & (T2 > h1)).sum(), 0)
al = XC[ph1c & cold & (T2 > h1), 0]
put('11.7 first and last of them', f'{date(al[0]).isoformat()} to {date(al[-1]).isoformat()}' if len(al) else '-')


# B11.8 frequencies against mode shapes
def shapes(rows, j, ch):
    S = P[rows][:, j - 1, :][:, ch]
    S = S[np.all(np.isfinite(S), axis=1)]
    k = np.argmax(np.abs(S).mean(0))
    S = S * np.exp(-1j * np.angle(S[:, k]))[:, None]
    return S / np.linalg.norm(S, axis=1)[:, None]


def mac(A, b):
    return np.abs(A.conj() @ b) ** 2 / ((np.abs(A) ** 2).sum(-1) * np.vdot(b, b).real)


DECK = list(range(6))                           # aBD11Az, aBD17Ay, aBD17Az, aBD17Cz, aBD23Ay, aBD23Az
put('11.8 deck channels', ', '.join(LM[c] for c in DECK))
for j in range(1, NM + 1):
    A, B = shapes(PRE, j, DECK), shapes(POST, j, DECK)
    a = A.mean(0)
    put(f'11.8 mode {j} shapes before / after', f'{len(A)} / {len(B)}')
    put(f'11.8 mode {j} MAC(mean after, mean before)', mac(B.mean(0)[None, :], a)[0], 4)
    put(f'11.8 mode {j} MAC hourly before to mean before, median', np.median(mac(A, a)), 3)
    put(f'11.8 mode {j} MAC hourly after to mean before, median', np.median(mac(B, a)), 3)
    y = F[:, j - 1]
    w = PRE & np.isfinite(y) & np.isfinite(TS) & (TS >= 2)
    v = POST & np.isfinite(y) & np.isfinite(TS) & (TS >= 2)
    b, a0 = np.polyfit(TS[w], y[w], 1)
    r = y[w] - (a0 + b * TS[w])
    s = np.median(y[v] - (a0 + b * TS[v]))
    put(f'11.8 mode {j} median before Hz (steel >= 2 C)', np.median(y[w]), 4)
    put(f'11.8 mode {j} shift after, temperature adjusted Hz', s, 4)
    put(f'11.8 mode {j} shift after, temperature adjusted %', 100 * s / np.median(y[w]), 2)
    put(f'11.8 mode {j} shift in residual sd', s / r.std(ddof=2), 1)

# values handed to the harness tasks
mu, S = XW[ph1w, 1:].mean(0), np.cov(XW[ph1w, 1:].T)
put('11.7 Phase I mean of daily residuals (6, 9, 13)', ' '.join(f'{v:.3f}' for v in mu))
put('11.7 Phase I covariance (6, 9, 13), row by row', ' '.join(f'{v:.4f}' for v in S.ravel()))
Sr = np.round(S, 4); mur = np.round(mu, 3)
for d in ((2019, 5, 10), (2019, 5, 14), (2019, 5, 15), (2019, 10, 15)):
    i = np.where(XW[:, 0] == dn(*d))[0][0]
    x = np.round(XW[i, 1:], 2)
    put(f'11.7 daily residuals {D(*d).isoformat()}', ' '.join(f'{v:.2f}' for v in x))
    put(f'11.7 T2 {D(*d).isoformat()} from rounded inputs', (x - mur) @ np.linalg.inv(Sr) @ (x - mur), 1)
    put(f'11.7 T2 {D(*d).isoformat()} exact (Figure B11.3)', CH[1.0][1][i], 1)
for j in (6,):
    a = shapes(PRE, j, DECK).mean(0); b = shapes(POST, j, DECK).mean(0)
    a = np.round(a / a[np.argmax(np.abs(a))], 3); b = np.round(b / b[np.argmax(np.abs(b))], 3)
    put(f'11.8 mode {j} mean shape before (normalized)', ' '.join(f'{v.real:.3f}{v.imag:+.3f}j' for v in a))
    put(f'11.8 mode {j} mean shape after (normalized)', ' '.join(f'{v.real:.3f}{v.imag:+.3f}j' for v in b))
    put(f'11.8 mode {j} MAC from rounded shapes', abs(np.vdot(a, b)) ** 2 / (np.vdot(a, a).real * np.vdot(b, b).real), 4)
    put(f'11.8 mode {j} MAC from rounded real parts', np.dot(a.real, b.real) ** 2 / (np.dot(a.real, a.real) * np.dot(b.real, b.real)), 4)
X_BEAR = (1.059, 115.257)
for lab, x in (('aBD11', 34.558), ('aBD17', 58.158), ('aBD23', 81.758), ('aAR0910', 28.658), ('aAR1516', 52.258), ('aAR2122', 75.858)):
    put(f'11.5 {lab} position along the span x/L', (x - X_BEAR[0]) / (X_BEAR[1] - X_BEAR[0]), 4)
