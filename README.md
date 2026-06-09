# Programmable Asymmetric Crush Zone Enclosure

A computational-engineering project that algorithmically generates a perimeter
protective structure for an enclosure, featuring **programmed asymmetric
deformation zones** (selective collapsibility) for 3D printing in TPU.

The outer region absorbs impact by collapsing locally (low stiffness), while
the inner region remains rigid (high stiffness). The stiffness gradient is
achieved through a beam lattice whose beam radius varies continuously with
spatial depth, generated with the [PicoGK](https://github.com/leap71/PicoGK)
geometry kernel in C#.

## What's in this repository

Documentation is organized in two folders: **`requirements/`** (SDD: SRS, RFCs,
orchestration prompt) and **`documents/`** (runbook, quickstart, integration,
reference). `README.md` and the licenses stay at the root.

| File | Purpose |
|------|---------|
| `README.md` | This file. |
| `LICENSE` | MIT License — applies to source code. |
| `LICENSE-CONTENT.md` | CC BY 4.0 — applies to content and documentation. |
| `requirements/SRS_protector_picogk.md` | Software Requirements Specification (the contract): verified API signatures, input schema, algorithmic flow, guardrails, acceptance checklist. |
| `requirements/RFC-001_optimizacion_evolutiva.md` | RFC: evolutionary multi-objective optimization (NSGA-II) layer. |
| `requirements/RFC-002_exploracion_formas.md` | RFC: shape exploration (lattice topologies + macro forms). |
| `requirements/PROMPT_EQUIPO_CLAUDE_CODE.md` | Orchestration prompt used to drive the build. |
| `documents/Runbook_entorno_Windows11_PicoGK.md` | Environment runbook: install, run, visualize, 3D-printability validation (Windows 11). |
| `documents/QUICKSTART_nuevo_objeto.md` | Quick recipes to generate a protector for a new object/shape. |
| `documents/COMPARACION_figuras.md` | Side-by-side comparison of the macro shapes: Pareto front (mass vs stiffness, hypervolume, dominance) + exact-volume table — the document to evaluate which shape wins where. |
| `documents/INTEGRACION.md` | How the generated C# integrates and builds; acceptance-checklist status. |
| `documents/firmas_verificadas.md` | Verified PicoGK API signatures (against `leap71/PicoGK`). |
| `documents/Documento_didactico_diseno_evolutivo.md` | Teaching companion to the RFCs (the *why* and *what*). |
| `src/` | C# generator: `ProtectorCrushZone` (geometry) + `ProtectorGenerador` (JSON bridge). |
| `ProtectorApp/` | Runnable .NET project (references `PicoGK 2.2.0` via NuGet). |
| `optim/` | Python optimization layer (pymoo NSGA-II + PyNite); see `optim/README.md`. |
| `examples/` | Reproducible shape recipes (box, cylinder, sphere, N-gon prisms) — JSON configs + `examples/README.md` with one-line generate commands. STLs are not versioned. |

## Technical summary

- **Kernel:** PicoGK (C# wrapper over a native C++ / OpenVDB core).
- **Mechanism:** Beam lattice with variable beam radius (`Lattice.AddBeam`),
  not implicit gyroids.
- **Gradient:** Beam radius interpolated linearly from `RadioVigaExterior`
  (outer, collapsible) to `RadioVigaInterior` (inner, rigid) as a function of
  perpendicular depth within the protective band.
- **Boolean consolidation:** Native PicoGK boolean operations on voxel
  level-sets, which guarantee a manifold (watertight) result.
- **Output:** STL file via `Mesh.SaveToStlFile`. (PicoGK has no verified
  native 3MF export; convert in your slicer if 3MF is required.)
- **Supported platform:** Windows 64-bit (and macOS on Apple Silicon).
  Linux/WSL is not officially supported.

For full requirements, variable schemas, and code guardrails, read the SRS.
For setup and printing, read the runbook.

## Code and optimization layer

- **Generator (C# / PicoGK):** `src/ProtectorCrushZone.cs` builds the beam-lattice
  protector — box, cylinder, sphere, **regular N-gon prism** (triangle, pentagon,
  hexagon…) or **arbitrary mesh** — with a continuous
  stiffness gradient and selectable lattice topology; `src/ProtectorGenerador.cs` is
  the JSON bridge. Runnable via `ProtectorApp/` (`dotnet run -c Release`). Output: STL.
- **Optimization layer (Python / `optim/`):** NSGA-II (pymoo) + a linear frame-FEM
  proxy (PyNite) search the material-vs-stiffness **Pareto front** (RFC-001). RFC-002
  adds lattice topologies (orthogonal / face-diagonal / BCC / octet) and macro shapes,
  leaving an **immutable, reproducible evidence package per experiment**. The FEM proxy
  ranks relative stiffness; it does **not** predict impact collapse (see RFC-001 §5).
- **Examples gallery:** ready-made, reproducible shape recipes (box, cylinder,
  sphere and N-gon prisms — triangle, pentagon, hexagon, octagon) live in
  **`examples/`**, each a `params.json` with the one-line command to regenerate its
  STL. Start there to see the shapes; see `examples/README.md`.
- **Quick start:** to generate a protector for a new object or shape, read
  `documents/QUICKSTART_nuevo_objeto.md`.

> Build artifacts (`bin/`, `obj/`), generated meshes (`*.stl`) and the PicoGK source
> zip are git-ignored; the native runtime is restored from the `PicoGK` NuGet package.

## Licensing

This project uses a **dual-license** model that separates code from
documentation:

### Code — MIT License

All source code (C# scripts, build files, and any executable logic) is
licensed under the **MIT License**. You may use, copy, modify, merge, publish,
distribute, sublicense, and sell copies of the code, provided the original
copyright notice and the MIT license text are retained. See the `LICENSE`
file for the full text.

### Content and documentation — CC BY 4.0

All content and documentation (the SRS, the runbook, this README, diagrams,
and any other written material) is licensed under the **Creative Commons
Attribution 4.0 International License (CC BY 4.0)**. You may share and adapt
this material, including commercially, provided you give appropriate credit
to the author, link to the license, and indicate any changes. See the
`LICENSE-CONTENT.md` file for details and the link to the full legal code.

### Why a dual license?

Code and prose carry different reuse expectations. MIT is the standard
permissive choice for software and keeps the code maximally reusable, while
CC BY is designed for creative and documentation works and ensures the author
is credited when the writing is reused or adapted. Keeping them separate
removes ambiguity about which terms apply to which artifact.

### Attribution

When reusing material from this project, please credit:

> **Omar Francisco Velázquez Juárez** — <ovelazquezj@gmail.com>

## Copyright

Copyright (c) 2026 Omar Francisco Velázquez Juárez <ovelazquezj@gmail.com>.
All rights reserved under the terms of the licenses described above.
