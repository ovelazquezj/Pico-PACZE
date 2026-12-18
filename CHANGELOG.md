# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the
project uses [Semantic Versioning](https://semver.org/).

## [1.0.0] — Unreleased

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
