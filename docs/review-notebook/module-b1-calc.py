"""Bridge Module B1, Bridge types and choosing the system: every number, on railway bridge KW51.

KW51 is the KU Leuven benchmark bridge (Leuven, Belgium). Inputs come from three places only:
  - the blueprints (levels, spacings, bearing data, materials), read off the drawings;
  - the finite element model model_kw51.m (geometry, section properties, densities);
  - the tracked modal data trackedmodes.mat (natural frequencies, temperatures).
Blueprints, model and data: K. Maes, M. van de Velde and G. Lombaert, Zenodo 2025,
doi:10.5281/zenodo.17366771, and K. Maes and G. Lombaert, Zenodo 2020, doi:10.5281/zenodo.3745914,
both CC BY-NC-SA 4.0. Code values: AASHTO LRFD 9th ed. (2020), EN 1993-1-1 and EN 10025-2 as cited.

The tied-arch thrust is computed two ways: by hand (H = M0 / f) and with frame2d on the real
geometry of one arch plane. The monitoring section needs the data file; pass its path as the first
argument, otherwise that section is skipped.
Run: python3 module-b1-calc.py [path/to/trackedmodes.mat]   (needs frame2d.py in the same folder)
"""
import math
import sys
import numpy as np
from frame2d import Frame

R = {}


def put(k, v, nd=3):
    R[k] = round(float(v), nd)
    print(f'{k:<44} {R[k]}')
    return R[k]


G = 9.81                                   # m/s2
FT = 0.3048                                # m per ft

# ================================================================ Part A. The bridge
# B1.1 Levels on the general arrangement, blueprint KW51-01A (m, Belgian levels as printed)
RAIL_L, RAIL_B = 26.938, 25.981            # "Rail oplegging": top of rail at the bearings, Leuven / Brussels
FL_L, FL_B = 25.034, 24.073                # "Onderkant flensplaat": underside of the girder flange
WATER = 17.600                             # "Waterpeil kanaal"
CROWN = 44.728                             # level printed at the crown
put('1.1 construction depth Leuven m', RAIL_L - FL_L)
put('1.1 construction depth Brussels m', RAIL_B - FL_B)
put('1.1 underside above water Leuven m', FL_L - WATER)
put('1.1 underside above water Brussels m', FL_B - WATER)

# Geometry of the FE model (model_kw51.m), x along the bridge from the Brussels end, mm in the source
xn = [0, 658, 2313 / 3, 658 + 401, 2313 / 3 * 2, 2313]
xn += [xn[-1] + 1878 * f for f in (0.5, 1)]
xn += [xn[-1] + 3534 * f for f in (0.5, 1)]
xn += [xn[-1] + 3533 * f for f in (0.5, 1)]
xn += [xn[-1] + 3833 * f for f in (0.5, 1)]
last = xn[-1]
xn += [last + 3834 / 2, last + 5900 - 3833, last + 3834]
xn += [xn[-1] + 3833 * f for f in (0.5, 1)]
for _ in range(3):
    xn += [xn[-1] + 3933 * f for f in (0.5, 1)]
    xn += [xn[-1] + 3934 * f for f in (0.5, 1)]
    xn += [xn[-1] + 3933 * f for f in (0.5, 1)]
xn += [115000 / 2 + 658 - 13767 - 23400, 115000 / 2 + 658 - 13767]
xn = sorted(xn)
xn = xn + [xn[-1] + (xn[-1] - v) for v in xn[-2::-1]]
xn = sorted(set(round(v, 3) for v in xn))
# the model keeps two nodes 0.5 mm apart on each side (x = 44.3905 and 44.391 m, and mirrored);
# one node is enough for a plane frame, so nodes closer than 1 mm are merged
xn = np.array([v for i, v in enumerate(xn) if i == 0 or v - xn[i - 1] > 1.0]) / 1000.0
X_MID = (115000 / 2 + 658) / 1000          # centre of the bridge
X_B, X_L = 1.059, (115000 + 658 - 401) / 1000   # bearings N1/N2 (Brussels) and N3/N4 (Leuven)
L_DECK = xn[-1] - xn[0]
SPAN = X_L - X_B
put('1.1 deck length in model m', L_DECK)
put('1.1 span between bearings m', SPAN)
put('1.1 longitudinal gradient (rail) %', 100 * (RAIL_L - RAIL_B) / SPAN)
put('1.1 longitudinal gradient (flange) %', 100 * (FL_L - FL_B) / SPAN)
rail_mid = (RAIL_L + RAIL_B) / 2
put('1.1 crown above rail at midspan m', CROWN - rail_mid)

# arch neutral axis z(x) and the levels of the model (m above the reference at the girder)
A2, B2, C2 = -0.0056679878, 0.659277672, 0.341695
def z_arch(x):
    return A2 * x ** 2 + B2 * x + C2
Z_GIRDER, Z_CONN = 0.2719, (80 + 693) / 1000
X_A0, X_A1 = 658 / 1000, (115000 + 658) / 1000     # arch ends
z_top = z_arch(X_MID)
put('1.1 arch chord (end to end) m', X_A1 - X_A0)
put('1.1 arch end level above girder axis m', z_arch(X_A0) - Z_GIRDER)
put('1.1 arch crown above girder axis f m', z_top - Z_GIRDER)
put('1.1 rise above arch ends m', z_top - z_arch(X_A0))
put('1.1 rise / chord', (z_top - z_arch(X_A0)) / (X_A1 - X_A0))

# ================================================================ B1.2 Parts and the load path
# Section properties and densities as given in model_kw51.m ("calculated from the blueprints")
SEC = {'girder': 7.688e-2, 'arch': 2.097e-1, 'diag': 2.089e-2, 'brace': 3.289e-2,
       'rib': 1.339e-2, 'cross': 5.244e-2}
I_IN = {'girder': 1.010e-2, 'arch': 5.430e-2, 'diag': 3.760e-4}   # in-plane bending
T_PLATE, H_BALLAST = 0.015, 0.6
RHO_S, RHO_B = 7850, 1700                    # kg/m3: steel; porphyry ballast
E_S = 200e6                                  # kN/m2, the model's default Es = 200 GPa
B_GIRDERS = 11.750                           # girder axes A and C (blueprint KW51-06: 5875 + 5875)
N_RIB, RIB_SP = 12, 0.750                    # U-ribs at 750 mm (KW51-06)
Y_BAL0, Y_BAL1 = 5.875 - 5.076, 5.875 + 5.076   # ballast width in the model
B_BAL = Y_BAL1 - Y_BAL0
xdl = [658 + 10600, 658 + 10600 + 11500] + [658 + 10600 + 11500 + 11800 * k for k in range(1, 7)]
xdl += [xdl[-1] + 11500]
xdu = [658 + 10600 + 5900, 658 + 10600 + 5900 + 5600 + 5900] + \
      [658 + 10600 + 5900 + 5600 + 5900 + 11800 * k for k in range(1, 6)]
xdu += [xdu[-1] + 5600 + 5900]
xdl = np.array(xdl) / 1000; xdu = np.array(xdu) / 1000
pairs = [(xdl[i], xdu[i]) for i in range(8)] + [(xdl[i + 1], xdu[i]) for i in range(8)]
L_diag = [math.hypot(u - l, z_arch(u) - Z_CONN) for l, u in pairs]
xa = xn[(xn >= X_A0 - 1e-9) & (xn <= X_A1 + 1e-9)]
L_arch = float(np.sum(np.hypot(np.diff(xa), np.diff(z_arch(xa)))))
x_cross = [0, 2313, 2313 + 1878]
x_cross += [x_cross[-1] + 3534, x_cross[-1] + 3534 + 3533]
x_cross += [x_cross[-1] + 3833, x_cross[-1] + 3833 + 3834, x_cross[-1] + 3833 + 3834 + 3833]
for _ in range(3):
    x_cross += [x_cross[-1] + 3933, x_cross[-1] + 3933 + 3934, x_cross[-1] + 3933 + 3934 + 3933]
x_cross = x_cross + [x_cross[-1] + (x_cross[-1] - v) for v in x_cross[-2::-1]]
N_CROSS = len(x_cross)
put('1.2 number of cross beams', N_CROSS, 0)
put('1.2 typical cross-beam spacing m', 3.933)
put('1.2 arch length (one) m', L_arch)
put('1.2 diagonal lengths min m', min(L_diag)); put('1.2 diagonal lengths max m', max(L_diag))

mass = {
    'main girders (2)': 2 * SEC['girder'] * L_DECK * RHO_S,
    'arches (2)': 2 * SEC['arch'] * L_arch * RHO_S,
    'diagonals (32)': 2 * sum(L_diag) * SEC['diag'] * RHO_S,
    'braces (4)': 4 * SEC['brace'] * B_GIRDERS * RHO_S,
    'U-ribs (12)': N_RIB * SEC['rib'] * L_DECK * RHO_S,
    'cross beams': N_CROSS * SEC['cross'] * B_GIRDERS * RHO_S,
    'deck plate': T_PLATE * B_GIRDERS * L_DECK * RHO_S,
    'ballast': H_BALLAST * B_BAL * L_DECK * RHO_B,
}
for k, v in mass.items():
    put(f'1.2 mass {k} t', v / 1000, 1)
M_STEEL = sum(v for k, v in mass.items() if k != 'ballast')
M_TOT = M_STEEL + mass['ballast']
put('1.2 steel mass in model t', M_STEEL / 1000, 1)
put('1.2 total permanent mass in model t', M_TOT / 1000, 1)
W_TOT = M_TOT * G / 1000                     # kN
put('1.2 total weight kN', W_TOT, 0)
put('1.2 per bearing (4, by symmetry) kN', W_TOT / 4, 0)
q_bal = H_BALLAST * RHO_B * G / 1000
put('1.2 ballast pressure kN/m2', q_bal)
put('1.2 ballast per metre of bridge kN/m', q_bal * B_BAL)
w_line = W_TOT / L_DECK
put('1.2 permanent load per metre kN/m', w_line)
# closure: the deck load reaches the bearings; the steel of the deck system alone, one cross beam
q_cross = q_bal * 3.933                     # kN/m along one typical cross beam (ballast only)
put('1.2 ballast on a cross beam kN/m', q_cross)
put('1.2 cross-beam end shear (ballast) kN', q_cross * B_BAL / 2)

# ================================================================ Part B. Why a tied arch here
# B1.3 Structure depth against the traditional minimum depth of a deck-type girder.
# KW51-06 (section away from the ends): top of deck plate at the centreline (0.000), underside of the
# main girder flange (-1.202). The rest of the 1.90 m rail-to-underside depth is the track on the deck.
D_STRUCT = 1.202
put('1.3 structure depth below deck plate m', D_STRUCT)
put('1.3 track build-up at the bearings (Leuven) m', (RAIL_L - FL_L) - D_STRUCT)
# AASHTO LRFD Table 2.5.2.6.3-1, simple spans, steel: composite I-beam overall 0.040L, I-beam 0.033L, truss 0.100L
put('1.3 overall depth 0.040L m', 0.040 * SPAN)
put('1.3 I-beam portion 0.033L m', 0.033 * SPAN)
put('1.3 truss depth 0.100L m', 0.100 * SPAN)
put('1.3 depth ratio 0.040L / structure depth', 0.040 * SPAN / D_STRUCT)
put('1.3 rail rise for a deck girder, same track m', 0.040 * SPAN - D_STRUCT)

# B1.4 Span in feet against the BIRM range for steel arches
put('1.4 span ft', SPAN / FT, 1)
put('1.4 steel arch up to 1700 ft in m', 1700 * FT, 0)

# ================================================================ B1.5 The tie carries the thrust
# Loads on one plane, where they act: deck system and ballast on the tie (uniform over the deck);
# arch, diagonals and braces as nodal loads on the arch and at the diagonal ends.
gk = RHO_S * G / 1000                          # kN/m3 of steel
w_deck = (mass['main girders (2)'] + mass['U-ribs (12)'] + mass['cross beams'] + mass['deck plate']
          + mass['ballast']) * G / 1000 / L_DECK / 2
P_arch = {}                                    # arch self-weight lumped at arch nodes (half of each segment)
for a, b in zip(xa[:-1], xa[1:]):
    wseg = SEC['arch'] * gk * math.hypot(b - a, z_arch(b) - z_arch(a))
    P_arch[a] = P_arch.get(a, 0) + wseg / 2
    P_arch[b] = P_arch.get(b, 0) + wseg / 2
x_brace = [X_MID + d / 1000 for d in (-23400 - 13767, -13767, 13767, 13767 + 23400)]
for xb in x_brace:                             # half of each brace per plane, at its arch node
    xk = min(xa, key=lambda v: abs(v - xb))
    P_arch[xk] += SEC['brace'] * gk * B_GIRDERS / 2
P_low, P_up = {}, {}                           # diagonal weight, half to each end
for (l, u), Ld in zip(pairs, L_diag):
    P_low[l] = P_low.get(l, 0) + SEC['diag'] * gk * Ld / 2
    uk = min(xa, key=lambda v: abs(v - u))
    P_up[uk] = P_up.get(uk, 0) + SEC['diag'] * gk * Ld / 2
pts = [(x, P) for x, P in P_arch.items()] + [(x, P) for x, P in P_up.items()] + \
      [(min(xn, key=lambda v: abs(v - x)), P) for x, P in P_low.items()]
W_plane = w_deck * L_DECK + sum(P for _, P in pts)
put('1.5 deck load per plane kN/m', w_deck)
put('1.5 arch, diagonals and braces per plane kN', sum(P for _, P in pts), 0)
put('1.5 load on one plane kN', W_plane, 0)
put('1.5 check: half the model weight kN', W_TOT / 2, 0)
# simply supported span with the overhangs: reactions and the moment at midspan
RB = (w_deck * L_DECK * (X_L - L_DECK / 2) + sum(P * (X_L - x) for x, P in pts)) / SPAN
M0 = RB * (X_MID - X_B) - w_deck * (X_MID - xn[0]) ** 2 / 2 - sum(P * (X_MID - x) for x, P in pts if x < X_MID)
f_lev = z_top - Z_GIRDER
H_hand = M0 / f_lev
put('1.5 M0 at midspan kNm', M0, 0)
put('1.5 lever arm f (arch axis to girder axis) m', f_lev)
put('1.5 H = M0/f kN', H_hand, 0)
# if the deck plate and ribs work with the girder, the tie's centroid rises
A_plate, A_ribs = T_PLATE * B_GIRDERS / 2, N_RIB * SEC['rib'] / 2
Z_PLATE, Z_RIB = 1.156, 1.011                  # model levels of the plate and of the U-rib axes
A_tie_deck = SEC['girder'] + A_plate + A_ribs
z_c = (SEC['girder'] * Z_GIRDER + A_plate * Z_PLATE + A_ribs * Z_RIB) / A_tie_deck
put('1.5 tie area with deck m2', A_tie_deck, 4)
put('1.5 tie centroid with deck m', z_c)
put('1.5 lever arm with deck m', z_top - z_c)
put('1.5 H with deck kN', M0 / (z_top - z_c), 0)
put('1.5 H with deck / H girder axis', (z_top - Z_GIRDER) / (z_top - z_c))


def plane_model(A_tie, I_arch=I_IN['arch'], roller=True, deck=True, w_extra=0.0, x_extra=None):
    """One arch plane: tie on the girder axis, arch on its neutral axis, diagonals to the connection
    level 0.773 m, stiff offsets from the girder axis to that level, bearings on the girder axis.
    deck=True puts the permanent load of the model where it acts; w_extra adds a uniform load on the
    tie from x = 0 to x_extra."""
    f = Frame()
    RIG = (1.0, 0.1)                           # A, I of the stiff offsets (much stiffer than any member)
    g = {}
    for x in xn:
        g[x] = f.node(x, Z_GIRDER)
    tie = []
    for a, b in zip(xn[:-1], xn[1:]):
        e = f.elem(g[a], g[b], E_S, A_tie, I_IN['girder'])
        q = (w_deck if deck else 0.0) + (w_extra if x_extra is not None and b <= x_extra + 1e-9 else 0.0)
        if q:
            f.udl(e, -q)
        tie.append((a, b, e))
    arch = {}
    for x in xa:
        arch[x] = f.node(x, z_arch(x))
    arch_el = []
    for a, b in zip(xa[:-1], xa[1:]):
        arch_el.append((a, b, f.elem(arch[a], arch[b], E_S, SEC['arch'], I_arch)))
    for xe in (xa[0], xa[-1]):                   # arch ends: stiff link down to the girder axis
        f.elem(arch[xe], g[xe], E_S, *RIG)
    low = {}
    for x in xdl:
        xk = min(xn, key=lambda v: abs(v - x))
        low[x] = f.node(xk, Z_CONN)
        f.elem(low[x], g[xk], E_S, *RIG)
    diag = []
    for l, u in pairs:
        uk = min(xa, key=lambda v: abs(v - u))
        diag.append(f.elem(low[l], arch[uk], E_S, SEC['diag'], I_IN['diag']))
    if deck:
        for x, P in P_arch.items():
            f.load(arch[x], fy=-P)
        for x, P in P_up.items():
            f.load(arch[x], fy=-P)
        for x, P in P_low.items():
            f.load(low[x], fy=-P)
    nB = g[min(xn, key=lambda v: abs(v - X_B))]
    nL = g[min(xn, key=lambda v: abs(v - X_L))]
    f.support(nB, ux=0.0, uy=0.0)
    if roller:
        f.support(nL, uy=0.0)
    else:
        f.support(nL, ux=0.0, uy=0.0)
    f.solve()
    tmid = [e for a, b, e in tie if a <= X_MID < b][0]
    amid = [e for a, b, e in arch_el if a <= X_MID < b][0]
    Mt = max(f.M_extremes(e)[0] for a, b, e in tie)
    return dict(f=f, N_tie=f.ef[tmid][3], N_arch=-f.ef[amid][3], uL=f.disp(nL)[0] if roller else 0.0,
                RyB=f.reac(nB, 1), RyL=f.reac(nL, 1), RxL=f.reac(nL, 0) if not roller else 0.0,
                M_tie_max=Mt, N_diag=[f.ef[e][3] for e in diag])


m = plane_model(SEC['girder'])
put('1.5 frame2d tie force at midspan kN', m['N_tie'], 0)
put('1.5 frame2d arch force at crown kN', m['N_arch'], 0)
put('1.5 frame2d / hand', m['N_tie'] / H_hand)
put('1.5 frame2d reactions sum kN', m['RyB'] + m['RyL'], 0)
put('1.5 frame2d largest tie sagging moment kNm', m['M_tie_max'], 0)
put('1.5 tie force x f kNm', m['N_tie'] * f_lev, 0)
put('1.5 M0 - tie force x f (left to bending) kNm', M0 - m['N_tie'] * f_lev, 0)
put('1.5 frame2d roller movement, girder alone mm', 1000 * m['uL'], 1)
put('1.5 hand tie elongation, girder alone mm', 1000 * m['N_tie'] * SPAN / (E_S * SEC['girder']), 1)
put('1.5 hand tie elongation, deck working mm', 1000 * m['N_tie'] * SPAN / (E_S * A_tie_deck), 1)
put('1.5 hand tie elongation, deck working, H with deck mm', 1000 * R['1.5 H with deck kN'] * SPAN / (E_S * A_tie_deck), 1)
# both ends held along the bridge, on rigid supports on the girder axis (an idealisation)
mp = plane_model(SEC['girder'], roller=False)
put('1.5 both ends held: tie force kN', mp['N_tie'], 0)
put('1.5 both ends held: horizontal reaction kN', mp['RxL'], 0)

# B1.6 diagonals: permanent load, and an assumed 50 kN/m on the Brussels half only (illustration)
put('1.6 diagonal force, permanent, min kN', min(m['N_diag']), 0)
put('1.6 diagonal force, permanent, max kN', max(m['N_diag']), 0)
md2 = plane_model(A_tie_deck)                  # deck area lumped on the girder axis: stiffer tie
put('1.6 diagonal force, permanent, deck working, min kN', min(md2['N_diag']), 0)
put('1.6 diagonal force, permanent, deck working, max kN', max(md2['N_diag']), 0)
mh = plane_model(SEC['girder'], deck=False, w_extra=50.0, x_extra=X_MID)
put('1.6 diagonal force, half-span 50 kN/m, min kN', min(mh['N_diag']), 0)
put('1.6 diagonal force, half-span 50 kN/m, max kN', max(mh['N_diag']), 0)
put('1.6 diagonals in tension, half-span load', sum(1 for v in mh['N_diag'] if v > 0), 0)

# ================================================================ Part C. Materials and supports
# B1.7 Minimum yield strength by thickness. S355 (EN 10025-2, SteelConstruction.info table):
# t <= 16: 355; 16 < t <= 40: 345; 40 < t <= 63: 335. S235 (EN 1993-1-1 Table 3.1 as tabulated by
# eurocodeapplied.com): t <= 40: 235; 40 < t <= 80: 215.
def fy_s355(t):
    return 355 if t <= 16 else 345 if t <= 40 else 335 if t <= 63 else None
put('1.7 S355 fy, 16 mm walls MPa', fy_s355(16), 0)
put('1.7 S355 fy, 20 and 25 mm plates MPa', fy_s355(25), 0)
put('1.7 S355 fy, 45 mm gussets MPa', fy_s355(45), 0)
put('1.7 S235 fy, 80 mm girder flange MPa', 215, 0)

# B1.8 Bearings: movement per 10 K over the expansion length (fixed at Brussels, free at Leuven)
ALPHA_US = 6.5e-6 * 1.8                      # AASHTO 6.4.1: 6.5e-6 in./in./F
ALPHA_EU = 12e-6                             # EN 1993-1-1 3.2.6
put('1.8 alpha US per C x1e6', ALPHA_US * 1e6, 2)
put('1.8 movement per 10 K (US alpha) mm', 1000 * ALPHA_US * 10 * SPAN, 2)
put('1.8 movement per 10 K (EN alpha) mm', 1000 * ALPHA_EU * 10 * SPAN, 2)
put('1.8 drawing range +106 to -34 mm, total', 106 + 34, 0)
put('1.8 E AASHTO 29000 ksi in GPa', 29000 * 6.894757 / 1000, 1)

# ================================================================ Part D. In service
# B1.9 Retrofit: steel boxes around the diagonal ends (64 boxes, 333 kg each in the model)
N_BOX, M_BOX = 16 * 2 * 2, 333
put('1.9 boxes', N_BOX, 0)
put('1.9 added mass t', N_BOX * M_BOX / 1000, 2)
put('1.9 added mass / model permanent mass %', 100 * N_BOX * M_BOX / M_TOT, 2)
# if the added mass were spread like the existing mass (it is not: the boxes sit at the diagonal ends)
put('1.9 frequency change, mass spread like the rest %', 100 * (1 / math.sqrt(1 + N_BOX * M_BOX / M_TOT) - 1), 2)

if len(sys.argv) > 1:
    import datetime as dt
    import scipy.io as sio
    md = sio.loadmat(sys.argv[1], squeeze_me=True, struct_as_record=False)['modes']
    t, fq, env = md.sdn, md.f, md.env
    dn = lambda y, mo, d: dt.date(y, mo, d).toordinal() + 366
    pre = t < dn(2019, 5, 15); post = t > dn(2019, 9, 27)
    put('1.9 samples', len(t), 0); put('1.9 samples before', pre.sum(), 0); put('1.9 samples after', post.sum(), 0)
    Ts = env[:, 0]
    put('1.9 median steel temp before C', np.nanmedian(Ts[pre]), 1)
    put('1.9 median steel temp after C', np.nanmedian(Ts[post]), 1)
    for j in (5, 6, 9):
        a, b = np.nanmedian(fq[pre, j - 1]), np.nanmedian(fq[post, j - 1])
        put(f'1.9 mode {j} median before Hz', a, 4)
        put(f'1.9 mode {j} median after Hz', b, 4)
        put(f'1.9 mode {j} change %', 100 * (b / a - 1), 2)
    # same temperature band before and after: 0 to 10 C steel surface temperature
    band = (Ts >= 0) & (Ts <= 10)
    for j in (5, 6):
        a = np.nanmedian(fq[pre & band, j - 1]); b = np.nanmedian(fq[post & band, j - 1])
        put(f'1.9 mode {j} median before, 0-10 C Hz', a, 4)
        put(f'1.9 mode {j} median after, 0-10 C Hz', b, 4)
        put(f'1.9 mode {j} change at 0-10 C %', 100 * (b / a - 1), 2)
        put(f'1.9 mode {j} samples before at 0-10 C', np.isfinite(fq[pre & band, j - 1]).sum(), 0)
        put(f'1.9 mode {j} samples after at 0-10 C', np.isfinite(fq[post & band, j - 1]).sum(), 0)
