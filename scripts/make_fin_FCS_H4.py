"""
FCS H4 Center Fin STL generator.

Geometry source: published FCS specs (evo.com, surffcs.com pages for FCS II H4 medium)
    base = 4.40" = 111.76 mm
    depth = 4.61" = 117.09 mm
    area = 14.58 in^2 = 9406 mm^2
    sweep = 37.2 deg
    planform = "highly raked elliptical"
    foil = thicker base, tapered tip

Parametrization:
    Elliptical chord  c(s) = c_base * (1 - s^2)^p          p tuned to hit target area
    Raked LE          x_le(s) = depth*tan(sweep) * s^1.2   accelerating rake
    Tapered foil      t(s)/c(s) = 0.09 at base -> 0.06 at tip
    Tip truncation    s in [0, 0.98] -> small but finite tip section
"""
import numpy as np
from pathlib import Path
from collections import defaultdict

# ---- published dimensions ----
base_chord    = 0.11176              # m
depth         = 0.11709              # m
sweep_deg     = 37.2
area_target   = 0.009406             # m^2

# foil thickness ratio (chord-relative), linearly tapered along span
t_root        = 0.09
t_tip         = 0.06

# planform exponent: c(s) = c_base * (1 - s^2)^p
# fitted below to match target area
n_span        = 60
n_chord       = 200
s_max         = 0.98                 # tip truncation

# ---- fit planform exponent p to match published area ----
def planform_area(p, s_max=0.98):
    s = np.linspace(0, s_max, 4000)
    c = base_chord * (1 - s**2)**p
    return depth * np.trapezoid(c, s) if hasattr(np, 'trapezoid') else depth * np.trapz(c, s)

# bisect for p that yields the target area
lo, hi = 0.3, 1.5
for _ in range(60):
    mid = 0.5*(lo+hi)
    a = planform_area(mid)
    if a > area_target: lo = mid
    else:               hi = mid
p_fit = 0.5*(lo+hi)
print(f"Planform exponent p = {p_fit:.4f}")
print(f"Achieved area     = {planform_area(p_fit)*1e6:.1f} mm^2  (target {area_target*1e6:.0f})")

# ---- NACA 4-digit symmetric thickness ----
def naca_thickness(xc, t):
    return 5*t * (0.2969*np.sqrt(xc) - 0.1260*xc - 0.3516*xc**2
                  + 0.2843*xc**3 - 0.1015*xc**4)

# cosine-spaced chord points (concentrates at LE and TE)
beta = np.linspace(0.0, np.pi, n_chord)
xc   = 0.5 * (1.0 - np.cos(beta))

# ---- span grid (uniform up to s_max) ----
s_arr = np.linspace(0.0, s_max, n_span)

# ---- generate top/bot vertex grids ----
sweep_rad = np.deg2rad(sweep_deg)
top = np.zeros((n_span, n_chord, 3))
bot = np.zeros((n_span, n_chord, 3))
for i, s in enumerate(s_arr):
    c    = base_chord * (1.0 - s**2)**p_fit
    t    = t_root + (t_tip - t_root) * s
    yt   = naca_thickness(xc, t)
    x_le = depth * np.tan(sweep_rad) * s**1.2
    y    = depth * s
    for j in range(n_chord):
        top[i,j] = [x_le + xc[j]*c, y,  c*yt[j]]
        bot[i,j] = [x_le + xc[j]*c, y, -c*yt[j]]

# ---- triangulate ----
tris = []
def quad(v1, v2, v3, v4, flip=False):
    if flip:
        tris.append([v1, v3, v2]); tris.append([v1, v4, v3])
    else:
        tris.append([v1, v2, v3]); tris.append([v1, v3, v4])

# upper & lower skins
for i in range(n_span - 1):
    for j in range(n_chord - 1):
        quad(top[i,j], top[i+1,j], top[i+1,j+1], top[i,j+1])
        quad(bot[i,j], bot[i+1,j], bot[i+1,j+1], bot[i,j+1], flip=True)

# trailing-edge close-out (closes finite TE thickness from NACA)
for i in range(n_span - 1):
    quad(top[i,-1], top[i+1,-1], bot[i+1,-1], bot[i,-1])

# TIP CAP (centroid fan, no duplicate LE point)
tip_poly = [top[-1, 0]] + [top[-1, j] for j in range(1, n_chord)] \
           + [bot[-1, j] for j in range(n_chord - 1, 0, -1)]
centroid = np.mean(tip_poly, axis=0)
for k in range(len(tip_poly)):
    v1 = tip_poly[k]
    v2 = tip_poly[(k+1) % len(tip_poly)]
    tris.append([centroid, v2, v1])

# BASE CAP (LE collapses to point at base: c*yt[0] = c*0 = 0)
tris.append([top[0,0], top[0,1], bot[0,1]])
for j in range(1, n_chord - 1):
    quad(top[0,j], top[0,j+1], bot[0,j+1], bot[0,j], flip=True)

tris = np.asarray(tris)
print(f"Triangles: {len(tris)}")

# ---- watertightness check ----
edge_count = defaultdict(int)
for t in tris:
    a = tuple(round(x, 9) for x in t[0])
    b = tuple(round(x, 9) for x in t[1])
    c = tuple(round(x, 9) for x in t[2])
    for u, v in [(a,b), (b,c), (c,a)]:
        edge_count[frozenset([u, v])] += 1
bad = sum(1 for n in edge_count.values() if n != 2)
print(f"Non-manifold edges: {bad}")
print(f"Watertight: {bad == 0}")

# ---- write ASCII STL ----
def tri_normal(t):
    n = np.cross(t[1]-t[0], t[2]-t[0])
    nrm = np.linalg.norm(n)
    return n/nrm if nrm > 0 else np.array([0,0,1.0])

# Output path: case/constant/triSurface/fin.stl, relative to this script
import sys
script_dir = Path(__file__).resolve().parent
out_dir    = script_dir.parent / "case" / "constant" / "triSurface"
out_dir.mkdir(parents=True, exist_ok=True)
stl_path = str(out_dir / "fin.stl")
with open(stl_path, "w") as f:
    f.write("solid FCS_H4_center\n")
    for t in tris:
        n = tri_normal(t)
        f.write(f"  facet normal {n[0]:.6e} {n[1]:.6e} {n[2]:.6e}\n")
        f.write("    outer loop\n")
        for v in t:
            f.write(f"      vertex {v[0]:.6e} {v[1]:.6e} {v[2]:.6e}\n")
        f.write("    endloop\n  endfacet\n")
    f.write("endsolid FCS_H4_center\n")

import os
print(f"\nSaved: {stl_path}  ({os.path.getsize(stl_path)/1024:.1f} KB)")
print(f"\nGeometry summary:")
print(f"  Base chord:      {base_chord*1000:.2f} mm")
print(f"  Depth:           {depth*1000:.2f} mm")
print(f"  Sweep:           {sweep_deg:.1f} deg")
print(f"  Planform area:   {planform_area(p_fit)*1e6:.1f} mm^2")
print(f"  Aspect ratio:    {depth**2/planform_area(p_fit):.2f}")
print(f"  Foil at base:    NACA 00{int(t_root*100):02d}")
print(f"  Foil at tip:     NACA 00{int(t_tip*100):02d}")
print(f"  Tip chord:       {base_chord * (1 - s_max**2)**p_fit * 1000:.2f} mm at s={s_max}")
print(f"  LE tip offset:   {depth*np.tan(sweep_rad)*s_max**1.2*1000:.2f} mm")
