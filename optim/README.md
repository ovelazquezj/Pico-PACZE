# optim/ — Capa de optimización evolutiva (RFC-001)

Optimización multi-objetivo (NSGA-II / pymoo) de la lattice paramétrica del
protector. **Extiende** el generador C#/PicoGK del SRS-1; no lo reemplaza.
Busca el frente de Pareto **material (masa) vs. rigidez (desplazamiento)**.

## Arquitectura (puente C#↔Python por archivos JSON)

```
pymoo NSGA-II (problem.py)
   │  batch_g###.json (genotipos de la generación)
   ▼
ProtectorApp  modo `graph-batch`   ← C# PURO, sin PicoGK, sin ventana (rápido)
   │  lattice_graph_<id>.json (nodos+vigas+radios)
   ▼
evaluator.py
   ├─ f1 masa   = volumen analítico (Σ frustums) × densidad TPU
   └─ f2 rigidez = desplazamiento máx, frame-FEM PyNite (base fija + carga superior)
   ▼
frente de Pareto → resultados/frente_pareto.{csv,png} + meta.json
```

## Decisiones de ingeniería (medidas, no asumidas)

- **Volumen analítico en el bucle, PicoGK exacto para finalistas.** Medido:
  voxelizar a 0.13 mm cuesta **~27 s/individuo** → inviable para cientos de
  evaluaciones (el supuesto del RFC de "milisegundos" quedó refutado por medición,
  RFC §10). El volumen analítico (Σ π·L/3·(rA²+rArB+rB²)) es **monótono** con el
  real → válido para **rankear**; sobreestima solapes (~38 % en una prueba). El
  volumen PicoGK **exacto** se recalcula solo para los finalistas (`finalize.py`).
- **`graph-batch` (un proceso C# por generación, sin PicoGK)** en vez de un proceso
  por individuo: PicoGK 2.2.0 **no tiene modo headless** y abriría una ventana GLFW
  por evaluación. El grafo es geometría pura → no necesita el runtime nativo.
- **Voxel 0.13 = resolución de impresión** (chequeo G3, cubre radioExt∈[0.4,1.5]),
  NO se usa para medir en el bucle.
- **Frame con flexión** (secciones circulares A=πr², I=πr⁴/4, J=πr⁴/2; radio
  representativo = promedio por viga). Material TPU = **placeholder citado**
  (`tpu_material.py`); E y ρ son escalas globales → no alteran el orden del frente.

## LIMITACIÓN CRÍTICA del proxy (declarada, RFC §5)

El frame-FEM es **lineal-elástico y cuasi-estático**. **NO** modela el colapso real
(no-lineal, dinámico). Sirve para **ordenar** diseños por rigidez relativa, **NO**
para predecir absorción de impacto absoluta. Eso exige el Nivel 2 (FEA dinámico
no-lineal o ensayo físico), fuera del bucle.

## Reproducir

```bash
# 1) Entorno (NUNCA en base) — ya creado como 'protector-opt'
conda env create -f optim/environment.yml      # o: conda create -n protector-opt python=3.12 numpy
conda activate protector-opt                    # y: pip install pymoo PyNiteFEA matplotlib

# 2) Compilar el generador C# (desde ProtectorApp/)
dotnet build -c Release

# 3) Optimizar (headless). Config por variables de entorno:
POP=24 GEN=15 SEED=1 conda run -n protector-opt python optim/run_optimization.py
#   -> optim/resultados/frente_pareto.csv, .png, meta.json

# 4) Reproducibilidad (misma seed -> mismo frente)
conda run -n protector-opt python optim/repro_check.py

# 5) Finalistas: volumen PicoGK exacto + STL de diseños del frente
conda run -n protector-opt python optim/finalize.py
```

Variables: `POP`, `GEN`, `NOFF`, `SEED`, `CAJA` (p.ej. `40,30,20`), `PASO_MIN`.

## RFC-002 — exploración de formas (topologías + cáscara) con evidencia

Extiende la optimización para comparar **topologías de viga** y **formas macro**, y
deja un **paquete de evidencia inmutable por experimento** (RFC-002 §5).

- **Topologías** (`Topologia` en params): `ortogonal`, `diag_cara`, `diag_cuerpo` (BCC),
  `octet` (FCC). Todas en C# puro (modo `graph`), sin PicoGK en el bucle.
- **Formas macro** (`FormaMacro`): `caja`, `cilindro`, `esfera` (prueba de banda y
  gradiente de rigidez analíticos por forma). *(Malla arbitraria vía SDF: ver RFC-002
  §4, no incluida en este pase.)*

```bash
# Matriz completa (Fase A topologías × caja + Fase B cilindro/esfera) + comparación:
POP=16 GEN=8 SEED=1 conda run -n protector-opt python optim/run_rfc002.py

# Un experimento suelto:  python optim/experimento.py <fase> <forma> <topologia> [seed]
conda run -n protector-opt python optim/experimento.py A caja octet 1

# Re-generar solo el análisis comparativo sobre los experimentos existentes:
conda run -n protector-opt python optim/comparar.py
```

**Evidencia recuperable** (`optim/experimentos/<stamp>_<fase>_<forma>_<topo>_seed<N>/`):
`run_manifest.json` (config + seed + **versiones + git commit** + comando), `frente_pareto.csv/.png`,
`meta.json`, `frente_imprimible.csv`, `log.txt`. Índice navegable en
`experimentos/INDEX.md` + `registro.csv`. Análisis cruzado en `optim/comparacion/<stamp>/`:
`frentes_superpuestos.png`, `hipervolumen.csv` (calidad por config), `dominancia.csv`
(frente combinado no dominado). Inmutable (append-only) y reproducible (seed + manifest).

## Versiones verificadas

PicoGK 2.2.0 (NuGet) · .NET 9.0.7 / SDK 10 · pymoo 0.6.1.6 · PyNite (PyNiteFEA) 3.0.0 ·
numpy 2.4.3 · matplotlib 3.10.9.

## Archivos

| Archivo | Rol |
|---|---|
| `tpu_material.py` | Propiedades TPU (placeholder citado). |
| `evaluator.py` | Volumen analítico (f1) + frame-FEM PyNite (f2). |
| `problem.py` | `Problem` de pymoo; puente por archivos a `graph-batch`. |
| `run_optimization.py` | Driver NSGA-II; guarda y grafica el frente. |
| `repro_check.py` | Verifica reproducibilidad por semilla. |
| `finalize.py` | Volumen exacto PicoGK + STL de finalistas. |
| `filtrar_imprimibles.py` | Filtro de imprimibilidad (Ø viga, claro de puente). |
| `experimento.py` | RFC-002: una corrida → paquete de evidencia + manifest + índice. |
| `comparar.py` | RFC-002: frentes superpuestos, hipervolumen, dominancia. |
| `run_rfc002.py` | RFC-002: driver de la matriz forma×topología + comparación. |
| `bridge/` | Intercambio JSON en disco (runtime). |
| `resultados/` | Frente de Pareto (CSV/PNG/meta) y finalistas (RFC-001). |
| `experimentos/` | RFC-002: paquetes de evidencia inmutables + INDEX/registro. |
| `comparacion/` | RFC-002: análisis comparativo entre configuraciones. |
