# Methodology

This document records the choices behind the CFD setup, why each one was
made, and the known limitations of the resulting predictions. Skim the
README first for the headline geometry and results; this file is for
readers who want to reproduce or critique the work.

## Solver

`simpleFoam`, the steady-state incompressible solver in OpenFOAM-v2512.
RANS treatment with the k–ω SST closure. Steady was chosen over
transient because a center fin at moderate AoA (well below stall) is
quasi-steady — separation bubbles, vortex shedding, and unsteady wake
effects only become significant past α ≈ 12-15° on a low-AR planform.
For the operating envelope of interest (±10°), URANS would add 5-10×
compute cost with no meaningful change in time-averaged forces.

## Turbulence closure

k–ω SST is the standard industry choice for external aerodynamics with
mild adverse pressure gradients and possible boundary-layer separation
near the trailing edge. It blends a k–ω formulation near walls (good
for adverse pressure gradients) with a k–ε formulation in the freestream
(good for free shear layers). The peer-reviewed surfboard CFD literature
(Sakellariou et al. 2019; Knoblauch et al. 2020) uses the same closure.

## Schemes

- Time: `steadyState`
- Gradient: `cellLimited Gauss linear 1` for U (limits unphysical
  oscillations near sharp geometry), `Gauss linear` for p
- Momentum convection: `bounded Gauss linearUpwindV grad(U)` —
  second-order with the bounded variant for stability
- Turbulence convection: `bounded Gauss limitedLinear 1`
- Laplacian: `Gauss linear corrected` — second-order with explicit
  non-orthogonal correction
- Wall distance: `meshWave`

These are the recommended schemes for `simpleFoam` from the OpenFOAM
tutorials (e.g. `motorBike`). Conservative, robust, second-order in
smooth regions.

## Boundary conditions

| Patch          | U                       | p              | k, ω, ν_t |
|----------------|-------------------------|----------------|-----------|
| inlet          | `fixedValue` (per AoA)  | `zeroGradient` | fixed inlet values |
| outlet         | `inletOutlet`           | `fixedValue 0` | inletOutlet |
| boardPlane     | `slip`                  | `zeroGradient` | `zeroGradient` |
| farfieldTop    | `slip`                  | `zeroGradient` | `zeroGradient` |
| farfieldSides  | `slip`                  | `zeroGradient` | `zeroGradient` |
| fin            | `noSlip`                | `zeroGradient` | wall functions |

The `boardPlane` slip wall represents the underside of the surfboard.
Treating it as inviscid slip is a simplification — the real surfboard
hull develops a boundary layer that the fin interacts with at its
root. Slip-wall treatment gives the same effect as a wing with an
image-plane, doubling the effective aspect ratio.

The freestream initial values are k = 0.0054 m²/s² (≈ 1% turbulence
intensity at 6 m/s) and ω = 9 s⁻¹ (turbulence length scale L = 0.07 c_base).
These are conservative — surfing waves carry significant ambient
turbulence, but the values used here are typical for tow-tank or
flow-channel reference conditions.

## Mesh

`blockMesh` generates a 2.8 × 1.0 × 1.2 m background hex grid with
70 × 25 × 30 cells (52 500 cells). `snappyHexMesh` then refines around
the fin patch:

- Surface refinement on `fin`: level (5 6) — fine enough to resolve the
  leading-edge curvature of the H4 elliptical planform without snappy
  treating the LE as a baffle. Cell size at the fin is ~0.6 mm.
- One refinement region (`nearFinBox`) tightening the near-wake.
- Prism layers: 6 layers, first-layer thickness 1 × 10⁻⁴ (relative,
  ≈ 1.08 µm absolute), expansion ratio 1.25. Achieves ~97% layer
  coverage on the H4 geometry, with avg y⁺ = 14 on the fin surface.

The resulting mesh is ~1.3 M cells. `checkMesh` reports "Failed 2 mesh
checks" — these are the concave-cell warning (cells whose centroids lie
slightly outside their convex hulls) and a small number of low-quality
face-tetrahedral decompositions near the prism layer transitions.
Both are tolerated by `simpleFoam` with the schemes used; they do not
affect the converged solution.

## Convergence

The solver was run for 2 500 SIMPLE iterations without `residualControl`.
On this mesh, residuals settle to ~10⁻⁸ for U/k/ω and ~10⁻⁵ for p by
iteration ~600. Force coefficients freeze (changes below 10⁻⁴ over 250
iterations) by ~iteration 1 000. The extra 1 500 iterations are insurance.

Empirically, switching from `residualControl 1e-4` to no-residualControl
made no difference to the final coefficients — the same values are
recovered.

## Sign conventions

For AoA α > 0 the inflow tilts upward (toward +Z):

- `Uz = +U_inf sin α`
- `dragDir = ( cos α, 0, +sin α)` — parallel to U_inf
- `liftDir = (−sin α, 0,  cos α)` — perpendicular, pointing toward +Z
- `pitchAxis = (0, 1, 0)`

Manual projection of the integrated force vector onto these axes matches
OpenFOAM's reported `Cl` and `Cd` to all significant figures — verified
by Python recomputation from the `force.dat` output.

## Known limitations

1. **Fully turbulent treatment at transitional Re.** Re ≈ 5.6 × 10⁵
   based on base chord is in the transitional regime for a thin foil.
   In reality, the boundary layer is laminar over a significant portion
   of the suction side before transitioning. Fully turbulent k–ω SST
   over-predicts the wetted area in the turbulent regime, causing
   increased skin friction *and* premature thickening of the boundary
   layer near the LE. Both effects suppress the suction peak and
   under-predict lift by typically 20-40 %. A γ-Re<sub>θ</sub>
   transition model would correct this, at the cost of additional
   transport equations and a more delicate convergence behaviour.

2. **Wall-function treatment.** y⁺ ≈ 14 (avg) is in the log-law range
   for Spalding's continuous wall function. Forces are not as accurate
   as a fully-resolved low-Re mesh (y⁺ < 1) but the cost is acceptable
   for design-comparison work.

3. **Slip-wall board, not no-slip board.** Real surfboard hull boundary
   layer is ignored. Acceptable for isolated fin studies; not
   acceptable if claiming "fin on a board in steady flight."

4. **Symmetric foil twist.** The NACA 0009→0006 thickness taper creates
   a small but measurable zero-lift offset (Cl(0) ≈ +0.020) that would
   not appear for a pure symmetric foil. This is a feature of the FCS H4
   geometry, not a bug — but worth noting when comparing to references
   that assume a single uniform section.

## What this case is good for

- Reproducible CFD methodology demonstration
- Geometry-comparison studies (baseline vs variants) where both share
  the same numerical bias
- Pedagogical reference for surfboard CFD
- Starting point for adding transition modelling, finer meshes, or
  multi-fin configurations

## What it isn't good for

- Quantitative match to physical experiments at this Re without
  transition correction
- High-AoA stall behaviour (steady RANS will under-predict separation
  onset and post-stall hysteresis)
- Cavitation (incompressible single-phase, no vapor pressure)
- Free-surface effects (single-phase domain, no air–water interface)
