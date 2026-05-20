#!/usr/bin/env python3
"""
Plot a 3-panel polar (Cl, Cd, L/D vs alpha) from polar.csv.

Usage:
    python3 plotForces.py [path-to-polar.csv] [output.png]

Defaults to ../surfboardFin_sweep/polar.csv -> ./baseline_polar.png
"""
from __future__ import annotations
import csv, sys
from pathlib import Path
import matplotlib.pyplot as plt


def main():
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 \
               else Path("../surfboardFin_sweep/polar.csv")
    out      = Path(sys.argv[2]) if len(sys.argv) > 2 \
               else Path("baseline_polar.png")

    a, cl, cd, ld = [], [], [], []
    with csv_path.open() as fh:
        next(fh)
        for row in csv.reader(fh):
            a.append(float(row[1])); cl.append(float(row[2]))
            cd.append(float(row[3])); ld.append(float(row[5]))

    fig, ax = plt.subplots(1, 3, figsize=(13, 4), facecolor='white')

    ax[0].plot(a, cl, 'o-', color='#1E3A8A', lw=2, markersize=7)
    ax[0].axhline(0, c='gray', lw=0.4); ax[0].axvline(0, c='gray', lw=0.4)
    ax[0].set_xlabel(r'$\alpha$  [deg]'); ax[0].set_ylabel(r'$C_L$')
    ax[0].set_title('Lift coefficient', loc='left', fontsize=11)
    ax[0].grid(alpha=0.3)

    ax[1].plot(a, cd, 'o-', color='#DC2626', lw=2, markersize=7)
    ax[1].set_xlabel(r'$\alpha$  [deg]'); ax[1].set_ylabel(r'$C_D$')
    ax[1].set_title('Drag coefficient', loc='left', fontsize=11)
    ax[1].grid(alpha=0.3)

    ax[2].plot(a, ld, 'o-', color='#059669', lw=2, markersize=7)
    ax[2].axhline(0, c='gray', lw=0.4); ax[2].axvline(0, c='gray', lw=0.4)
    ax[2].set_xlabel(r'$\alpha$  [deg]'); ax[2].set_ylabel('L / D')
    ax[2].set_title('Lift-to-drag', loc='left', fontsize=11)
    ax[2].grid(alpha=0.3)

    fig.suptitle(r'FCS H4 center fin polar — $U_\infty$ = 6 m/s, '
                 r'OpenFOAM v2512 + k–$\omega$ SST',
                 fontsize=12, y=1.02)
    plt.tight_layout()
    plt.savefig(out, dpi=150, bbox_inches='tight')
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()
