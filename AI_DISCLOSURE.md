# Generative AI usage disclosure

This project was developed with substantial assistance from generative AI. This
statement describes what the AI did and what the human author did, so that users,
reviewers and readers can judge the work accordingly.

## Tools

- **Claude Code** (Anthropic), used as an agentic coding assistant in the repository,
  with task-specific subagents defined in `.claude/agents/` (`verificador-api`,
  `implementador`, `probador`; configured with the `sonnet` model alias).
- Models: Anthropic Claude models through Claude Code (June 2026). The commit metadata
  of the main sessions recorded Claude Opus 4.8; the subagents used the `sonnet` alias.
- The orchestration prompts used to drive the work are versioned in
  `requirements/PROMPT_EQUIPO_CLAUDE_CODE.md` and
  `requirements/PROMPT_EQUIPO_CLAUDE_CODE_v2.md`.

## What the human author did

Omar Francisco Velázquez Juárez:

- Conceived the project: a protective enclosure with a programmed, asymmetric stiffness
  gradient, and its use case (a 1U CubeSat shell for a parachute descent).
- Defined the content of the requirements and design contracts that the code had to
  follow (problem, scope, variables, algorithms, guardrails and acceptance criteria):
  `requirements/SRS_protector_picogk.md`, `requirements/SRS-2_generador_unificado.md`,
  `requirements/RFC-001_optimizacion_evolutiva.md`,
  `requirements/RFC-001_rev2_optimizacion_dual.md` and
  `requirements/RFC-002_exploracion_formas.md`. The text of these documents was written
  by the AI assistant from the author's definitions, and reviewed and approved by him.
- Made the key design decisions (geometry families, stiffness gradient, optimization
  objectives, dual evaluator, load case, acceptance criteria) and the decisions on
  issues escalated during development.
- Reviewed, accepted or rejected the generated code and results, and is responsible for
  the content of this repository.

## What the AI assistant did

- Wrote the text of the SRS and RFC documents from the author's definitions.
- Verified the PicoGK API signatures against the upstream source
  (`documents/firmas_verificadas.md`).
- Implemented the C# generator and the Python optimization layer following the SRS/RFC
  contracts, and wrote the validation and reproducibility checks.
- Drafted parts of the technical documentation (runbook, quickstart, integration notes,
  comparison reports).
- Ran the experiments and produced the result files and figures.

## Verification and known issues

- Results were checked against analytical cases and physical bounds (see
  `optim/calib_validacion.py` and `comparacion/`).
- Two bugs in the gyroid path inflated its mass by about 4.7×. They were detected and
  corrected; the correction and its effect are documented in `comparacion/CONCLUSIONES.md`.
  The gyroid finalist in `finalistas_ensayo/` comes from the pre-correction run and is
  marked as obsolete there. In `optim/resultados_gyroide_1U/`, the folders whose masses
  fall outside the corrected 598–1500 g range (`*_2515g_*`, `*_3050g_*`) also predate
  the correction.
- The linear quasi-static stiffness proxy ranks designs; it does not predict real impact
  deceleration. No physical drop tests have been performed yet.
