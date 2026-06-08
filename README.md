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

| File | Purpose |
|------|---------|
| `SRS_protector_picogk.md` | Software Requirements Specification, written for an AI code-generation agent. Verified PicoGK API signatures, input schema, algorithmic flow, code guardrails, and acceptance checklist. |
| `Runbook_entorno_Windows11_PicoGK.md` | Human-facing environment runbook: installation, execution, visualization, and 3D-printability validation on Windows 11. |
| `LICENSE` | MIT License — applies to source code. |
| `LICENSE-CONTENT.md` | CC BY 4.0 — applies to content and documentation. |
| `README.md` | This file. |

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
