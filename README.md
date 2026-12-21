# Programmable Asymmetric Crush Zone Enclosure

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25403772.svg)](https://doi.org/10.5281/zenodo.25403772)

A computational-engineering project that algorithmically generates a perimeter
protective structure for an enclosure, featuring **programmed asymmetric
deformation zones** (selective collapsibility) for 3D printing in TPU.

The outer region absorbs impact by collapsing locally (low stiffness), while
the inner region remains rigid (high stiffness). Two geometry families produce
this stiffness gradient under a **unified selector** (`TipoGeometria`):

- **`lattice_beams`** — a beam lattice whose beam radius varies continuously
  with spatial depth (the original SRS-1 path).
- **`tpms_gyroid`** — a TPMS gyroid implicit surface whose wall thickness grows
  toward the inner cavity via a **radial enveloping gradient** (SRS-2).

Both are generated with the [PicoGK](https://github.com/leap71/PicoGK) geometry
kernel in C#. The driving use case is a **1U CubeSat protective shell** for a
parachute descent from a balloon (see SRS-2 / RFC-001 rev2).

![Example gallery: beam-lattice centerlines colored by beam radius](documents/img/gallery_shapes.png)

*Example shapes from `examples/` (beam-lattice centerlines, colored by beam radius:
thin and collapsible outside, thick and rigid inside). Regenerate with
`documents/img/render_gallery.py`.*

**Status:** v1.1.0, research software. Results come from simulation only (see
[Limitations](#limitations)). Developed with generative-AI assistance; see
[`AI_DISCLOSURE.md`](AI_DISCLOSURE.md).

## What's in this repository

Documentation is organized in two folders: **`requirements/`** (SDD: SRS, RFCs,
orchestration prompt) and **`documents/`** (runbook, quickstart, integration,
reference). `README.md` and the licenses stay at the root.

| File | Purpose |
|------|---------|
| `README.md` | This file. |
| `LICENSE` | Apache License 2.0 — applies to source code. |
| `NOTICE` | Copyright and attribution notice required by Apache 2.0. |
| `CITATION.cff` | How to cite this software. |
| `AI_DISCLOSURE.md` | Statement on the use of generative AI in this project. |
| `CHANGELOG.md` | Release history. |
| `LICENSE-CONTENT.md` | CC BY 4.0 — applies to content and documentation. |
| `requirements/SRS_protector_picogk.md` | SRS-1 (the contract): verified API signatures, input schema, algorithmic flow, guardrails, acceptance checklist (beam lattice). |
| `requirements/SRS-2_generador_unificado.md` | SRS-2 (contract): unified generator — beam lattice + TPMS gyroid with radial enveloping gradient under one `TipoGeometria` selector. |
| `requirements/RFC-001_optimizacion_evolutiva.md` | RFC: evolutionary multi-objective optimization (NSGA-II) layer. |
| `requirements/RFC-001_rev2_optimizacion_dual.md` | RFC-001 rev 2 (contract): dual evaluator (PyNite for beams \| SfePy for gyroid), equivalent quasi-static impact load, calibration mode. |
| `requirements/RFC-002_exploracion_formas.md` | RFC: shape exploration (lattice topologies + macro forms). |
| `requirements/PROMPT_EQUIPO_CLAUDE_CODE.md` | Orchestration prompt used to drive the build. |
| `requirements/PROMPT_EQUIPO_CLAUDE_CODE_v2.md` | Orchestration prompt (v2) for the gyroid + dual-evaluator iteration. |
| `documents/Runbook_entorno_Windows11_PicoGK.md` | Environment runbook: install, run, visualize, 3D-printability validation (Windows 11). |
| `documents/QUICKSTART_nuevo_objeto.md` | Quick recipes to generate a protector for a new object/shape. |
| `documents/COMPARACION_figuras.md` | Side-by-side comparison of the macro shapes: Pareto front (mass vs stiffness, hypervolume, dominance) + exact-volume table — the document to evaluate which shape wins where. |
| `documents/INTEGRACION.md` | How the generated C# integrates and builds; acceptance-checklist status. |
| `documents/firmas_verificadas.md` | Verified PicoGK API signatures (against `leap71/PicoGK`). |
| `documents/Documento_didactico_diseno_evolutivo.md` | Teaching companion to the RFCs (the *why* and *what*). |
| `src/` | C# generator: `ProtectorCrushZone` (beam geometry) + `ProtectorGyroide` (`ImplicitGyroidGraded` TPMS path) + `ProtectorGenerador` (JSON bridge + unified `TipoGeometria` selector). |
| `ProtectorApp/` | Runnable .NET project (references `PicoGK 2.2.0` via NuGet). |
| `optim/` | Python optimization layer (pymoo NSGA-II + PyNite); see `optim/README.md`. |
| `examples/` | Reproducible shape recipes (box, cylinder, sphere, N-gon prisms) — JSON configs + `examples/README.md` with one-line generate commands. STLs are not versioned. |

## Technical summary

- **Kernel:** PicoGK (C# wrapper over a native C++ / OpenVDB core).
- **Two geometry paths under one selector (`TipoGeometria`):**
  - **`lattice_beams` (path A, SRS-1):** beam lattice with variable beam radius
    (`Lattice.AddBeam`). Radius is interpolated linearly from `RadioVigaExterior`
    (outer, collapsible) to `RadioVigaInterior` (inner, rigid) along the
    perpendicular depth within the protective band. **Byte-identical** to the
    original SRS-1 output (verified regression).
  - **`tpms_gyroid` (path B, SRS-2):** a gyroid TPMS implicit surface rendered
    via the `ImplicitGyroidGraded : IImplicit` class (`src/ProtectorGyroide.cs`,
    `RenderImplicit`). Wall thickness follows a **radial enveloping gradient**:
    it grows from `EspesorParedExterior` (outer surface, collapsible) to
    `EspesorParedInterior` (cavity wall, rigid), with depth measured as the SDF
    distance to the CubeSat cavity box (wraps all six faces, not one plane). The
    gyroid equation is transcribed from the LEAP71 LatticeLibrary reference (no
    NuGet dependency — no such package exists).
- **Boolean consolidation:** Native PicoGK boolean operations on voxel
  level-sets, which guarantee a manifold (watertight) result.
- **Output:** STL file via `Mesh.SaveToStlFile`, plus `geometry_report.json`
  with `volumen_mm3` and render time. Path A also exports `lattice_graph.json`
  (nodes + beams + radii); path B also exports a `volume_grid.json` hex-occupancy
  grid for volume FEA. (PicoGK has no verified native 3MF export; convert in your
  slicer if 3MF is required.)
- **Dual stiffness evaluator (RFC-001 rev2):** the optimizer routes by
  `TipoGeometria` — beams → **PyNite** (frame-FEM), gyroid → **SfePy** (voxel-based
  volume FEA). Load = equivalent quasi-static impact `F_eq = Ec/s` from the CubeSat
  parachute-descent chain, evaluated worst-case over impact orientations.
- **Supported platform:** Windows 64-bit (and macOS on Apple Silicon).
  Linux/WSL is not officially supported.

> **Scope caveat (read this):** the linear quasi-static proxy **ranks** designs by
> relative stiffness; it does **not** predict the real impact deceleration (g) the
> CubeSat experiences — that requires Level-2 non-linear dynamic FEA or a physical
> drop test (RFC-001 rev2 §3.3).

For full requirements, variable schemas, and code guardrails, read SRS-1 and SRS-2.
For setup and printing, read the runbook.

## Code and optimization layer

- **Generator (C# / PicoGK):** `src/ProtectorCrushZone.cs` builds the beam-lattice
  protector — box, cylinder, sphere, **regular N-gon prism** (triangle, pentagon,
  hexagon…) or **arbitrary mesh** — with a continuous stiffness gradient and
  selectable lattice topology. `src/ProtectorGyroide.cs` adds the **TPMS gyroid**
  path (`ImplicitGyroidGraded`, radial graded wall). `src/ProtectorGenerador.cs` is
  the JSON bridge and routes by `TipoGeometria`. Runnable via `ProtectorApp/`
  (`dotnet run -c Release`). Generate a gyroid with:
  `dotnet run -c Release -- gyroide <params.json> <out_dir>` (writes STL +
  `geometry_report` + `volume_grid`). Output: STL.
- **Optimization layer (Python / `optim/`):** NSGA-II (pymoo) searches the
  material-vs-stiffness **Pareto front** for either path. Stiffness is scored by a
  **dual evaluator** that routes on `TipoGeometria`: a linear frame-FEM proxy
  (**PyNite**) for beams, and a voxel-based volume FEA (**SfePy**) for the gyroid
  (RFC-001 rev2). The load is the equivalent quasi-static CubeSat impact, evaluated
  worst-case over impact orientations; a **calibration mode** (probe / sweep /
  analytical validation) is provided to fix the load before optimizing. The gyroid
  loop runs headless via `optim/run_gyroide.py` (measured ~11.5 s/cycle vs <1 ms for
  the beam graph mode). RFC-002 adds lattice topologies (orthogonal / face-diagonal /
  BCC / octet) and macro shapes, leaving an **immutable, reproducible evidence
  package per experiment**. The FEM proxy ranks relative stiffness; it does **not**
  predict impact collapse (see RFC-001 rev2 §3.3). See `optim/README.md`.
- **Examples gallery:** ready-made, reproducible shape recipes (box, cylinder,
  sphere and N-gon prisms — triangle, pentagon, hexagon, octagon) live in
  **`examples/`**, each a `params.json` with the one-line command to regenerate its
  STL. Start there to see the shapes; see `examples/README.md`.
- **Quick start:** to generate a protector for a new object or shape, read
  `documents/QUICKSTART_nuevo_objeto.md`.

> Build artifacts (`bin/`, `obj/`), generated meshes (`*.stl`) and the PicoGK source
> zip are git-ignored; the native runtime is restored from the `PicoGK` NuGet package.

## Limitations

- **Proxy, not prediction.** The linear quasi-static FEM proxy **ranks** designs by
  relative stiffness; it does **not** predict the real impact deceleration (g) or the
  collapse behaviour. That requires non-linear dynamic FEA or physical drop tests,
  which have not been performed yet.
- **No robust stiffness verdict between paths.** Beams (PyNite frame) and gyroid
  (SfePy continuum) are scored with different solvers; the winner flips with the
  model. Only **mass** is robustly comparable (see `comparacion/CONCLUSIONES.md`).
- **Material data come from a data sheet, not from tests.** Since 1.1.0 the TPU uses
  E = 9.8 MPa and ρ = 1220 kg/m³ from a commercial TPU 95A data sheet (ν = 0.48 from
  the literature). Published fronts keep the reference values (E = 45 MPa,
  1210 kg/m³); in the linear model E is an exact global scale, so their ranking holds.
- **Obsolete gyroid results.** Some gyroid result folders predate two gyroid bug fixes
  (see `CHANGELOG.md`); the gyroid test piece in `finalistas_ensayo/` was regenerated
  in 1.1.0.
- **Platforms.** Windows 64-bit and macOS on Apple Silicon (PicoGK runtime).

## How to cite

If you use this software, please cite it using the metadata in
[`CITATION.cff`](CITATION.cff) (GitHub shows a "Cite this repository" button).

> Velázquez Juárez, O. F. (2026). *Pico-PACZE: Programmable Asymmetric Crush Zone
> Enclosure* (Version 1.1.0) [Computer software]. Zenodo.
> https://doi.org/10.5281/zenodo.25403772

The DOI above always resolves to the latest version. Source code:
https://github.com/ovelazquezj/Pico-PACZE

Version 1.0.0 is also archived in [Software Heritage](https://www.softwareheritage.org):
[`swh:1:rev:94b06897d27d7e74d0d8b005dd04ee10c499e6f3`](https://archive.softwareheritage.org/swh:1:rev:94b06897d27d7e74d0d8b005dd04ee10c499e6f3;origin=https://github.com/ovelazquezj/Pico-PACZE)

## Licensing

This project uses a **dual-license** model that separates code from
documentation:

### Code — Apache License 2.0

All source code (C# and Python scripts, build files, and any executable logic) is
licensed under the **Apache License, Version 2.0**. You may use, copy, modify and
distribute the code, including commercially, provided you keep the copyright and
license notices, include the `NOTICE` file, and state significant changes. Apache 2.0
also includes an express patent license from contributors. See `LICENSE` for the full
text. Apache 2.0 is also the license of the PicoGK kernel this project builds on.

### Content and documentation — CC BY 4.0

All content and documentation (the SRS, the runbook, this README, diagrams,
and any other written material) is licensed under the **Creative Commons
Attribution 4.0 International License (CC BY 4.0)**. You may share and adapt
this material, including commercially, provided you give appropriate credit
to the author, link to the license, and indicate any changes. See the
`LICENSE-CONTENT.md` file for details and the link to the full legal code.

### Why a dual license?

Code and prose carry different reuse expectations. Apache 2.0 is a standard
permissive choice for software that keeps the code reusable and adds an explicit
patent grant, while
CC BY is designed for creative and documentation works and ensures the author
is credited when the writing is reused or adapted. Keeping them separate
removes ambiguity about which terms apply to which artifact.

### Attribution

When reusing material from this project, please credit:

> **Omar Francisco Velázquez Juárez** — <ovelazquezj@gmail.com>

## Copyright

Copyright (c) 2026 Omar Francisco Velázquez Juárez <ovelazquezj@gmail.com>.
All rights reserved under the terms of the licenses described above.
