# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the
project uses [Semantic Versioning](https://semver.org/).

## [1.1.0] — 2026-12-21

### Added
- **Mass-coupled impact load** (`--acoplar-masa` in `optim/run_beams_1U.py` and
  `optim/run_gyroide_1U.py`): the enclosure mass is added to the payload, so the
  equivalent load scales with the total mass squared and the descent speed with its
  square root. Off by default; with the flag off, results are bit-identical to 1.0.0.
- **Gyroid validity filter**: a design whose worst-case displacement exceeds 1e6 mm is
  a mechanism (volume pieces joined only by edges or vertices, which SfePy solves
  without failing) and is penalized as a violated constraint. Face connectivity is
  logged as a diagnostic only.
- **Knee selection** by distance to the normalized utopia point (beams use log10 of the
  displacement), replacing the middle index of the front.
- 1U fronts with the coupled load and a flag-off verification
  (`resultados_1U_masa_acoplada/`).
- `optim/cs_run.py`: shared retry for the intermittent native .NET crash
  (0xC0000374) in every call to `ProtectorApp`.
- `optim/limpiar_stl.py`: removes small closed islands from an exported STL before
  printing.
- Regenerated test pieces in `finalistas_ensayo/` (beam and gyroid knees of the
  coupled fronts), drop-test protocol with two series and a print bill of materials.

### Changed
- TPU parameters calibrated to a commercial TPU 95A data sheet: E = 9.8 MPa (was
  45 MPa) and density 1220 kg/m³ (was 1210). Because the model is linear, E is an exact
  global scale: published fronts keep the reference values and their ranking does not
  change; test-piece masses and displacements were recalculated.
- RFC-001 rev2: errata note in §3.1 on the descent speed.

### Fixed
- The gyroid test piece in `finalistas_ensayo/` predated the 1.0.0 gyroid fixes; it is
  now regenerated with the corrected code.

### Known limitations
- The linear quasi-static proxy ranks designs; it does not predict real impact
  deceleration. No physical drop tests yet.
- The gyroid validity filter changes the NSGA-II trajectory, so the flag-off gyroid
  front differs from 1.0.0 (beams is byte-identical).
- Fronts use pop = 12 / gen = 5 and show signs of incomplete convergence.
- The exported gyroid STL keeps non-manifold edges at the corners of the outer skin;
  check it in the slicer before printing.

## [1.0.0] — 2026-12-18

First public release.

### Added
- **Beam-lattice generator** (C# / PicoGK): perimeter protector with a continuous
  stiffness gradient (beam radius from outer, collapsible, to inner, rigid), for box,
  cylinder, sphere, regular N-gon prism and arbitrary-mesh macro shapes, with
  orthogonal, face-diagonal, BCC and octet topologies and spherical lattice nodes.
- **TPMS gyroid generator** (`ImplicitGyroidGraded`) with a radial enveloping
  wall-thickness gradient, under a unified `TipoGeometria` selector (SRS-2).
- **Optimization layer** (Python): NSGA-II (pymoo) mass-vs-stiffness Pareto search with
  a dual evaluator — PyNite frame-FEM for beams, SfePy volume FEA for the gyroid —
  under an equivalent quasi-static CubeSat impact load, plus calibration and
  reproducibility checks (RFC-001, RFC-001 rev2, RFC-002).
- 1U CubeSat case study and beam-vs-gyroid comparison (`comparacion/`).
- Example gallery (`examples/`), runbook, quickstart and design documents.
- `NOTICE`, `CITATION.cff`, `.zenodo.json`, `AI_DISCLOSURE.md` and this changelog.

### Changed
- Code license changed from MIT to **Apache License 2.0**; documentation remains
  CC BY 4.0.
- Result reports and scripts now use repository-relative paths instead of absolute
  local paths.

### Fixed
- Gyroid level-set compared a dimensionless field against a thickness in mm, producing
  an almost solid gyroid.
- Gyroid volume measured with `CalculateProperties` was inflated for hollow shells;
  it is now measured by occupancy sampling. Together, both bugs inflated gyroid mass
  by about 4.7× (see `comparacion/CONCLUSIONES.md`).

### Known limitations
- The linear quasi-static proxy ranks designs; it does not predict real impact
  deceleration. No physical drop tests yet.
- The gyroid finalist in `finalistas_ensayo/` predates the gyroid fixes and is marked
  as obsolete.
- Supported platforms: Windows 64-bit and macOS on Apple Silicon (PicoGK runtime).
