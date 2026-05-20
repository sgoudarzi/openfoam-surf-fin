#!/usr/bin/env python3
"""
AoA polar sweep driver for the surfboard-fin case.

Clones the base case once per (U, alpha) combination, edits the inlet
U vector and the forceCoeffs lift/drag directions, runs Allrun, and
collates final Cl/Cd/Cm into polar.csv.

Run from the case root (the directory containing Allrun). Outputs go
to ../surfboardFin_sweep/ by default.

Examples:
    # default polar at 6 m/s, alphas -10..+10
    python3 scripts/runAoASweep.py

    # single explicit speed and alpha set (comma-separated, avoids argparse
    # mis-parsing negative numbers as flags)
    python3 scripts/runAoASweep.py --speeds=6.0 --alphas=-10,-5,0,5,10

    # multi-speed sweep
    python3 scripts/runAoASweep.py --speeds=4.0,6.0,8.0 --alphas=-5,0,5

Sign convention:
    Uz   = +U_inf * sin(alpha)
    drag = ( cos α, 0, +sin α)
    lift = (−sin α, 0,  cos α)
    pitchAxis = (0, 1, 0)
All three rotate consistently in the X–Z plane.
"""
from __future__ import annotations
import argparse, math, re, shutil, subprocess, sys, csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "case"


def rotate_inlet(case: Path, Uinf: float, alpha_deg: float) -> None:
    a  = math.radians(alpha_deg)
    Ux = Uinf * math.cos(a)
    Uz = Uinf * math.sin(a)
    vec    = f"({Ux:.6f} 0 {Uz:.6f})"
    Ufile  = case / "0.orig" / "U"
    txt    = Ufile.read_text()
    txt    = re.sub(r"uniform \([^)]*\)", f"uniform {vec}", txt)
    Ufile.write_text(txt)


def rotate_forces(case: Path, Uinf: float, alpha_deg: float) -> None:
    a    = math.radians(alpha_deg)
    drag = ( math.cos(a),  0.0,  math.sin(a))
    lift = (-math.sin(a),  0.0,  math.cos(a))
    cd   = case / "system" / "controlDict"
    txt  = cd.read_text()

    def repl(name: str, v, s):
        return re.sub(
            rf"({name}\s+)\([^)]+\);",
            rf"\1({v[0]:.6f} {v[1]:.6f} {v[2]:.6f});", s)
    txt = repl("liftDir", lift, txt)
    txt = repl("dragDir", drag, txt)
    txt = re.sub(r"(magUInf\s+)[\d.eE+\-]+;", rf"\g<1>{Uinf:.4f};", txt)
    cd.write_text(txt)


def clone_case(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, symlinks=False,
                    ignore=shutil.ignore_patterns(
                        "processor*", "postProcessing", "0",
                        "log.*", "*.foam", "runlog*"))


def read_final_coeffs(case: Path):
    """Read converged Cl, Cd, CmPitch from the last forceCoeffs1 write."""
    files = sorted((case / "postProcessing" / "forceCoeffs1").glob(
        "*/coefficient.dat"))
    if not files:
        return None
    header = last = None
    for line in files[-1].read_text().splitlines():
        s = line.rstrip()
        if s.startswith("# Time"):
            header = s.lstrip("#").split()
        elif s and not s.startswith("#"):
            last = s.split()
    if not header or not last:
        return None
    idx = {n: i for i, n in enumerate(header)}
    try:
        return float(last[idx["Cl"]]), float(last[idx["Cd"]]), \
               float(last[idx["CmPitch"]])
    except KeyError:
        return None


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--speeds",
                   type=lambda s: [float(x) for x in s.split(",")],
                   default=[6.0],
                   help="comma-separated freestream speeds in m/s")
    p.add_argument("--alphas",
                   type=lambda s: [float(x) for x in s.split(",")],
                   default=[-10, -5, -3, 0, 3, 5, 10],
                   help="comma-separated angles of attack in deg")
    p.add_argument("--out", default="../surfboardFin_sweep",
                   help="output directory for cases + polar.csv")
    p.add_argument("--dry-run", action="store_true",
                   help="set up cases but don't run the solver")
    args = p.parse_args()

    out_root = (BASE.parent.parent / Path(args.out).name).resolve() \
               if args.out.startswith("..") else Path(args.out).resolve()
    out_root.mkdir(parents=True, exist_ok=True)

    rows = []
    for U in args.speeds:
        for a in args.alphas:
            tag = (f"U{U:.1f}_a{a:+.1f}"
                   .replace("+", "p").replace("-", "m").replace(".", "p"))
            case = out_root / tag
            print(f"\n=== {tag}  (U = {U} m/s, AoA = {a:+.1f} deg) ===",
                  flush=True)
            clone_case(BASE, case)
            rotate_inlet(case, U, a)
            rotate_forces(case, U, a)
            if args.dry_run:
                continue
            rc = subprocess.run(
                ["./Allrun", str(U), str(a)], cwd=case).returncode
            if rc != 0:
                print(f"  !! Allrun returned {rc}; skipping.", flush=True)
                continue
            c = read_final_coeffs(case)
            if c is None:
                print(f"  !! no coefficients written for {tag}", flush=True)
                continue
            Cl, Cd, Cm = c
            LoD = Cl / Cd if Cd else float("nan")
            print(f"   Cl = {Cl:+.4f}   Cd = {Cd:+.4f}   "
                  f"Cm = {Cm:+.4f}   L/D = {LoD:+.2f}", flush=True)
            rows.append([U, a, Cl, Cd, Cm, LoD])

    if not args.dry_run and rows:
        csv_path = out_root / "polar.csv"
        with csv_path.open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["U_inf", "alpha_deg", "Cl", "Cd", "Cm", "L_over_D"])
            w.writerows(rows)
        print(f"\nPolar written: {csv_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
