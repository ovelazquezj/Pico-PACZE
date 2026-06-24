# optim/ — Capa de optimización evolutiva (RFC-001 / rev2)

Optimización multi-objetivo (NSGA-II / pymoo) del protector paramétrico.
**Extiende** los generadores C#/PicoGK del SRS-1 (beams) y SRS-2 (gyroide); no los
reemplaza. Busca el frente de Pareto **material (masa) vs. rigidez (desplazamiento)**.

Hay **dos rutas** bajo el selector `TipoGeometria` (SRS-2), con un **evaluador
DUAL** (RFC-001 rev2):

- **`lattice_beams`** → frame-FEM **PyNite** (rápido, modo grafo sin PicoGK).
- **`tpms_gyroid`** → FEA de volumen voxel-based **SfePy** sobre malla hexaédrica.

La carga es el **impacto cuasi-estático equivalente** de un CubeSat 1U en descenso
con paracaídas (RFC-001 rev2 §3), evaluado **multi-orientación, peor caso**.

> Esta sección documenta el camino base RFC-001 (beams). El evaluador dual, la ruta
> gyroide y la calibración están más abajo (**Evaluador DUAL + ruta gyroide**).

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
conda env create -f optim/environment.yml      # trae sfepy + meshio por conda-forge
conda activate protector-opt                    # pymoo/PyNiteFEA/matplotlib por pip (en el yml)
#   sfepy y meshio se instalan por conda-forge (binarios robustos en Windows;
#   sfepy por pip a veces falla al compilar extensiones).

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

## Evaluador DUAL + ruta gyroide (RFC-001 rev2)

La rev2 añade una segunda ruta geométrica (gyroide TPMS) y un **router** que enruta
la evaluación de rigidez según `TipoGeometria` leído del `geometry_report.json`:

```
geometry_report.json (TipoGeometria)
        │
   ┌────┴─────────────────────────────┐
   ▼                                   ▼
"lattice_beams"                    "tpms_gyroid"
evaluator_beams_mo (PyNite)        evaluator_gyroide (SfePy)
lee lattice_graph.json             lee volume_grid.json -> malla hex (meshio)
   └─────────────┬────────────────────┘
                 ▼
   (masa_g, desp_max_mm peor-orientación, detalle)   ← evaluator_dual.py
```

### Cadena de carga de impacto (`impact_load.py`, RFC §3.1)

```
A   = π·(D_p/2)²
v   = √(2·m·g / (ρ·Cd·A))        velocidad terminal bajo paracaídas
Ec  = ½·m·v²                     energía a disipar
s   = GrosorProtector            distancia de aplastamiento (m)
F_eq = Ec / s                    fuerza cuasi-estática equivalente (N)
```

Defaults (m=1.33 kg, D_p=0.97 m, Cd=0.75, ρ=1.013 kg/m³) marcados **"a calibrar"**
con la misión real. **Nota / ERRATUM RFC §3.1:** con esos insumos la fórmula da
**v=6.82 m/s y Ec=30.9 J** (no v≈6.0 / Ec≈23.9, que requeriría ρ≈1.308). El código
aplica la fórmula correcta; el RFC no se edita (es contrato). Ver el docstring de
`impact_load.py`.

### Multi-orientación (RFC §3.2)

El FEM evalúa la carga en las 6 caras ortogonales (impacto en una cara, apoyo
empotrado en la opuesta) y toma el **peor caso** (mayor desplazamiento), porque la
caída con paracaídas no garantiza qué cara toca el suelo.

### Correr la ruta gyroide (headless)

```bash
# Demostrador barato (caja pequeña, malla gruesa). Config por variables de entorno:
POP=4 GEN=2 SEED=1 conda run -n protector-opt python optim/run_gyroide.py
#   -> optim/resultados_gyroide/frente_pareto_gyroide.{csv,png} + meta_gyroide.json

# Reproducibilidad gyroide (misma seed -> mismo frente; cadena dotnet+SfePy):
conda run -n protector-opt python optim/repro_gyroide.py
```

`run_gyroide.py` mide primero el **costo de 1 ciclo** generar+evaluar (medido
~11.5 s/ciclo, vs <1 ms del modo grafo de beams) y lo reporta en `meta_gyroide.json`,
junto con las notas de limitación (proxy) y de locking (SfePy). Si el frente saliera
vacío, relaja la restricción de boquilla y reintenta (RFC §8).

### Calibración (3 herramientas, RFC §5) — previa a optimizar

```bash
# §5.1 Sonda: 1 diseño + 1 caso de carga -> desp. máx., reacciones, render deformada (PNG)
conda run -n protector-opt python optim/calib_sonda.py <geometry_report.json> [grosor_mm] [orientaciones]

# §5.2 Barrido de sensibilidad del RANKING vs F_eq (veredicto ESTABLE/INESTABLE)
conda run -n protector-opt python optim/calib_barrido.py [--bridge DIR] [--report ...]

# §5.3 Validación analítica (viga en voladizo) de ambos solvers
conda run -n protector-opt python optim/calib_validacion.py
```

Estado verificado de la validación analítica (§5.3, viga en voladizo δ=8.889 mm):
PyNite **0.0 %**, SfePy ν=0.30 **3.5 %**, SfePy ν=0.48 (TPU) **15 %** — todos **PASS**.

### Caveats centrales (declarados, no ocultos)

1. **Proxy lineal cuasi-estático:** `F_eq` **ORDENA** diseños por rigidez relativa;
   **NO** predice los *g* reales del impacto. Eso es Nivel 2 (FEA dinámico /
   ensayo de caída). RFC §3.3, en el `detalle['limitacion']` de cada evaluación.
2. **Locking volumétrico** del hex Q1 de SfePy para TPU casi-incompresible
   (ν≈0.48): subestima el desplazamiento ~15 % con malla gruesa; es **sistemático**
   → no altera el ranking relativo. Ver `fea_sfepy.py` y `calib_validacion.py`.
3. **Costo** ruta gyroide ≫ beams (render PicoGK + SfePy multi-orientación).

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
**sfepy 2026.1** (conda-forge) · **meshio** (conda-forge) · numpy 2.4.3 · matplotlib 3.10.9.
Material TPU (`tpu_material.py`): valores de referencia citados E=45 MPa, ν=0.48,
ρ≈1210 kg/m³ (placeholder **"a calibrar"** con ficha técnica real).

## Archivos

| Archivo | Rol |
|---|---|
| `tpu_material.py` | Propiedades TPU (placeholder citado, "a calibrar"). |
| `evaluator.py` | Volumen analítico (f1) + frame-FEM PyNite (f2) — RFC-001 base. |
| `problem.py` | `Problem` de pymoo; puente por archivos a `graph-batch`. |
| `run_optimization.py` | Driver NSGA-II (beams); guarda y grafica el frente. |
| `repro_check.py` | Verifica reproducibilidad por semilla (beams). |
| `finalize.py` | Volumen exacto PicoGK + STL de finalistas. |
| `filtrar_imprimibles.py` | Filtro de imprimibilidad (Ø viga, claro de puente). |
| `experimento.py` | RFC-002: una corrida → paquete de evidencia + manifest + índice. |
| `comparar.py` | RFC-002: frentes superpuestos, hipervolumen, dominancia. |
| `run_rfc002.py` | RFC-002: driver de la matriz forma×topología + comparación. |
| **`impact_load.py`** | **rev2:** cadena de carga de impacto → `F_eq` (proxy cuasi-estático). |
| **`fea_sfepy.py`** | **rev2:** solver elástico lineal 3D sobre malla hexaédrica (SfePy). |
| **`evaluator_beams_mo.py`** | **rev2:** evaluador beams multi-orientación con `F_eq` (PyNite). |
| **`evaluator_gyroide.py`** | **rev2:** evaluador gyroide (SfePy) desde `volume_grid` + meshio. |
| **`evaluator_dual.py`** | **rev2:** router que enruta por `TipoGeometria` (beams\|gyroide). |
| **`problem_gyroide.py`** | **rev2:** `Problem` de pymoo para la ruta gyroide. |
| **`run_gyroide.py`** | **rev2:** driver NSGA-II gyroide headless (mide costo/ciclo). |
| **`repro_gyroide.py`** | **rev2:** reproducibilidad seed→frente de la cadena gyroide. |
| **`calib_sonda.py`** | **rev2 §5.1:** sonda de 1 diseño → render de la deformada. |
| **`calib_barrido.py`** | **rev2 §5.2:** sensibilidad del ranking vs `F_eq` (veredicto). |
| **`calib_validacion.py`** | **rev2 §5.3:** viga en voladizo vs analítico (PyNite/SfePy). |
| `bridge/` · `bridge_gyroide/` | Intercambio JSON en disco (runtime; gyroide aparte). |
| `resultados/` | Frente de Pareto beams (CSV/PNG/meta) y finalistas (RFC-001). |
| `resultados_gyroide/` · `resultados_barrido/` | Frente gyroide y barrido de sensibilidad. |
| `experimentos/` | RFC-002: paquetes de evidencia inmutables + INDEX/registro. |
| `comparacion/` | RFC-002: análisis comparativo entre configuraciones. |
