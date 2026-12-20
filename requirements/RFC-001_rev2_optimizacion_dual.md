# RFC-001 (rev. 2) — Optimización Evolutiva con Evaluador Dual y Calibración de Impacto

| Campo | Valor |
|---|---|
| Título | Optimización multi-objetivo (NSGA-II) del protector CubeSat, rutas beams + gyroide |
| Autor | Omar Francisco Velázquez Juárez |
| Estado | Propuesta (revisión 2 — añade ruta gyroide, evaluador dual, modo calibración) |
| Relación | Sobre SRS-1 (beams) y SRS-2 (generador unificado). |
| Ámbito | Proyecto de aula. NO doctoral. |
| Fecha | 2026 |

> Revisión 2 respecto al RFC-001 original: (a) evaluador DUAL según tipo de
> geometría; (b) FEA voxel-based (SfePy) para gyroide; (c) modo CALIBRACIÓN previo
> al de optimización; (d) caso de carga = impacto de CubeSat bajo paracaídas como
> carga cuasi-estática equivalente, multi-orientación.

---

## 1. Alcance

Capa de optimización sobre el generador unificado (SRS-2). NSGA-II busca diseños
que equilibren rigidez y material, para CUALQUIERA de las dos rutas geométricas.
El evaluador de rigidez se enruta según el tipo. Headless, reproducible, conda.

---

## 2. Objetivos y variables

### Objetivos (minimización)
| Objetivo | Símbolo | Cómo se obtiene |
|---|---|---|
| Material | `f1 = masa` | Volumen (PicoGK) × densidad TPU |
| Flexibilidad (inverso de rigidez) | `f2 = desplazamiento_max` | FEM bajo carga de impacto equivalente |

### Variables de decisión — según ruta
- **Ruta beams:** RadioVigaExterior, RadioVigaInterior, PasoCelda, GrosorProtector.
- **Ruta gyroide:** EspesorParedExterior, EspesorParedInterior, TamanoCeldaGyroid, GrosorProtector.

### Restricciones (pymoo `n_constr`, penalización de inválidos)
- Invariante de gradiente (ext < int) según ruta.
- Imprimibilidad (radio o espesor vs boquilla).
- La cavidad debe alojar el CubeSat 1U (100×100×113.5 mm) + holgura.

---

## 3. Caso de carga: impacto de CubeSat como carga cuasi-estática equivalente

### 3.1 Cadena de cálculo (verificada, configurable)
```
Entradas configurables (defaults):
  m   = 1.33 kg           (masa CubeSat 1U)
  D_p = 0.97 m            (diámetro paracaídas)
  Cd  = 0.75              (coef. arrastre cúpula)
  ρ   = 1.013 kg/m³       (aire a ~1880 m, Aguascalientes)
  g   = 9.81 m/s²

Derivados:
  A   = π·(D_p/2)²                       = 0.739 m²
  v   = √(2·m·g / (ρ·Cd·A))              = 6.0 m/s   (velocidad terminal)
  Ec  = ½·m·v²                            = 23.9 J    (energía a disipar)

Carga cuasi-estática equivalente:
  s   = distancia de aplastamiento disponible = GrosorProtector (configurable)
  F_eq = Ec / s          (fuerza media equivalente que disipa Ec en distancia s)
  // Ejemplo: Ec=23.9 J, s=0.015 m -> F_eq ≈ 1593 N
```

> **Errata (2026-12-19).** Con las entradas de arriba, la fórmula da A = 0.739 m²,
> **v = 6.82 m/s** y **Ec = 30.9 J** (F_eq ≈ 2061 N con s = 0.015 m), no los 6.0 m/s y
> 23.9 J del texto. Para v ≈ 6.0 m/s hace falta **D_p = 1.10 m** (A = 0.950 m²,
> v = 6.01 m/s, Ec = 24.0 J, F_eq ≈ 1602 N). El código (`optim/impact_load.py`) aplica la
> fórmula; los casos 1U (`optim/run_gyroide_1U.py`, `optim/run_beams_1U.py`) usan D_p = 1.10 m. Se conserva el texto
> original del contrato y se registra aquí la corrección. F_eq es una escala global: no
> altera el orden del frente de Pareto.

### 3.2 Multi-orientación (impacto en cualquier cara/esquina)
Como la orientación de caída no está garantizada, el FEM evalúa la carga en
MÚLTIPLES orientaciones y se toma el PEOR caso (mayor desplazamiento):
```
orientaciones = { +X, -X, +Y, -Y, +Z, -Z, esquina(1,1,1) }   // configurable
f2 = max sobre orientaciones del desplazamiento máximo
```
Apoyo: la cara/esquina opuesta a la de impacto se fija (def_support / EssentialBC).

### 3.3 LIMITACIÓN CRÍTICA (declaración obligatoria, ahora central)
El caso de uso ES impacto. El FEM lineal-cuasi-estático **NO modela el colapso
dinámico real** (deformación grande, pandeo, contacto, tasa de deformación del TPU).
La carga cuasi-estática equivalente es un **proxy para comparar y ordenar** diseños,
NO una predicción de la desaceleración (g) que sufre el CubeSat. El número de g real
exige FEA dinámico explícito o ensayo físico de caída (Nivel 2, fuera del bucle).
Esta limitación es central, no marginal, porque el objetivo es protección de impacto.

---

## 4. Evaluador DUAL (enrutado por tipo de geometría)

```
                geometry_report.json (incluye TipoGeometria)
                              │
              ┌───────────────┴────────────────┐
              ▼                                  ▼
      "lattice_beams"                       "tpms_gyroid"
   ┌────────────────────┐            ┌──────────────────────────┐
   │ EVALUADOR FRAME-FEM │            │ EVALUADOR FEA VOXEL-BASED │
   │ PyNite (Pynite)     │            │ SfePy                     │
   │ lee lattice_graph   │            │ lee malla de volumen      │
   │ add_node/add_member │            │ Mesh/FEDomain/Field       │
   │ analyze_linear()    │            │ Problem.solve()           │
   └─────────┬──────────┘            └────────────┬─────────────┘
             └───────────────┬────────────────────┘
                             ▼
                  f2 = desplazamiento_max (peor orientación)
                  metrics.json
```

### 4.1 Ruta beams — PyNite (firmas verificadas)
```python
from Pynite import FEModel3D            # NOTA: import 'Pynite', paquete 'PyNiteFEA'
m = FEModel3D()
m.add_material('TPU', E, G, nu, rho)
m.add_section('viga_i', A=pi*r_i**2, Iy=..., Iz=..., J=...)   # A por radio del beam
m.add_node(name, X, Y, Z)                                     # desde lattice_graph
m.add_member(name, i_node, j_node, 'TPU', 'sec')
m.def_support(nodo_apoyo, support_DX=True, ...)               # cara opuesta al impacto
m.add_node_load(nodo_carga, 'FZ', -F_eq/n_nodos_carga, case='I')
m.add_load_combo('I', {'I': 1.0})
m.analyze_linear()
desp = m.nodes[nodo].DZ['I']            # desplazamiento por combo
```

### 4.2 Ruta gyroide — SfePy (firmas verificadas, API imperativa)
```python
from sfepy.discrete import (FieldVariable, Material, Integral, Equation,
                            Equations, Problem)
from sfepy.discrete.fem import Mesh, FEDomain, Field
from sfepy.terms import Term
from sfepy.discrete.conditions import Conditions, EssentialBC
from sfepy.solvers.ls import ScipyDirect
from sfepy.solvers.nls import Newton
from sfepy.mechanics.matcoefs import stiffness_from_youngpoisson

mesh   = Mesh.from_file('volumen_gyroid.vtk')   # malla de volumen de la ruta B
domain = FEDomain('domain', mesh)
omega  = domain.create_region('Omega', 'all')
# regiones de carga y apoyo por coordenadas (cara impacto / cara opuesta)
field  = Field.from_args('fu', np.float64, 'vector', omega, approx_order=1)
u = FieldVariable('u', 'unknown', field)
v = FieldVariable('v', 'test', field, primary_var_name='u')
mat = Material('solid', D=stiffness_from_youngpoisson(3, E, nu))
# término de elasticidad + carga de superficie equivalente; EssentialBC en apoyo
pb = Problem('elast', equations=Equations([...]))
pb.set_bcs(ebcs=Conditions([EssentialBC('fix', region_apoyo, {'u.all': 0.0})]))
pb.set_solver(Newton({}, lin_solver=ScipyDirect({})))
state = pb.solve()
desp  = np.abs(state()).max()           # desplazamiento máximo
```

### 4.3 Mallado de volumen para SfePy (paso que la STL no cubre)
SfePy necesita malla de VOLUMEN (hexaedros o tetraedros), no la superficie STL.
Dos vías, el agente elige la más simple y robusta, documentándola:
- (a) **Hexaédrica directa desde voxels:** la rejilla de voxels ocupados del gyroide
  mapea 1:1 a elementos brick (C3D8). Alineada con la rejilla, calidad uniforme.
  Preferida si el generador (SRS-2 ruta B) exporta la rejilla de ocupación.
- (b) **Tetraedralización de la STL:** vía una librería de mallado (p.ej. `meshio` +
  un tetraedralizador). Más frágil; usar solo si (a) no es viable. El agente DEBE
  verificar la librería en fuente oficial e instalarla en conda antes de usarla.

---

## 5. Modo CALIBRACIÓN (previo a la optimización)

Antes de optimizar hay que fijar la carga y los apoyos con criterio físico. El
agente construye y ejecuta; el juicio físico es del ingeniero. Tres mecanismos:

### 5.1 Sonda de un diseño
Script que toma UN diseño fijo y UN conjunto de carga/apoyo, corre el FEM y reporta:
desplazamiento máximo y su ubicación, reacciones en apoyos, y un render de la
deformada. El ingeniero cambia la carga, reejecuta, juzga si es físicamente
razonable. Salida visual obligatoria.

### 5.2 Barrido de sensibilidad
El agente corre el mismo diseño bajo un rango de velocidades de impacto / posiciones
de apoyo y tabula cómo cambia f2 y el ranking. Si el orden relativo de diseños se
mantiene, la elección exacta de carga importa poco; si se invierte, es crítica.

### 5.3 Validación contra caso analítico
Correr una viga en voladizo con carga puntual (solución de resistencia de materiales
conocida) y verificar que PyNite y SfePy reproducen el desplazamiento teórico dentro
de tolerancia. Test de montaje del evaluador, no de realismo de la carga.

**El agente NO decide la carga "correcta".** Produce la evidencia; el ingeniero fija
los valores. Los defaults de §3 quedan marcados como "a calibrar".

---

## 6. Pipeline de optimización (tras calibración)

```
NSGA-II (pymoo) propone población
   → params.json → generador unificado (SRS-2, C#/PicoGK)
      → geometry_report.json (+ lattice_graph.json | malla volumen)
   → evaluador DUAL (PyNite | SfePy) → metrics.json (f1, f2, violaciones)
NSGA-II selecciona → siguiente generación
→ frente de Pareto (material vs flexibilidad) guardado y graficado
→ finalistas → Nivel 2 (FEA dinámico / ensayo) FUERA del bucle
```

Configuración NSGA-II verificada (pymoo):
```python
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PM
from pymoo.operators.sampling.rnd import FloatRandomSampling
algorithm = NSGA2(pop_size=40, n_offsprings=10,
                  sampling=FloatRandomSampling(),
                  crossover=SBX(prob=0.9, eta=15),
                  mutation=PM(eta=20), eliminate_duplicates=True)
```

---

## 7. Entorno (conda, nunca base)

```bash
conda create -n protector-opt -y python=3.12 numpy
conda activate protector-opt
python -c "import sys; print(sys.prefix)"   # confirmar que NO es base
pip install -U pymoo
pip install PyNiteFEA            # import: 'from Pynite import FEModel3D'
pip install sfepy               # import: 'import sfepy'
pip install meshio matplotlib   # mallado/IO + visualización
```

| Paquete | Uso | Import |
|---|---|---|
| pymoo | NSGA-II, Pareto | `from pymoo.algorithms.moo.nsga2 import NSGA2` |
| PyNite (`PyNiteFEA`) | frame-FEM (beams) | `from Pynite import FEModel3D` |
| sfepy | FEA voxel-based (gyroide) | `from sfepy.discrete import Problem` |
| meshio | IO de mallas (tetraedralización vía b) | `import meshio` |
| matplotlib | gráfica del frente | `import matplotlib.pyplot` |

PicoGK (.NET) queda FUERA de conda; el puente por archivos JSON comunica ambos
runtimes (heredado del RFC-001 original).

---

## 8. Criterios de aceptación

```
[ ] Entorno conda 'protector-opt' existe y NO es base (sys.prefix lo confirma).
[ ] pymoo, Pynite, sfepy, meshio importan sin error en el entorno.
[ ] CALIBRACIÓN: las 3 herramientas (§5) corren y producen salida (incl. render).
[ ] El evaluador enruta por TipoGeometria: beams→PyNite, gyroide→SfePy.
[ ] SfePy recibe malla de VOLUMEN (no STL); el paso de mallado está implementado.
[ ] La carga cuasi-estática equivalente se calcula desde la cadena §3, configurable.
[ ] El FEM evalúa MÚLTIPLES orientaciones y toma el peor caso.
[ ] Las restricciones (gradiente, imprimibilidad, cavidad) se aplican como G.
[ ] El bucle corre headless y produce frente de Pareto no vacío para CADA ruta.
[ ] El frente se guarda y grafica.
[ ] La limitación del proxy (§3.3) está documentada en la salida, no oculta.
[ ] Reproducibilidad: misma seed → mismo frente.
[ ] Validación analítica (§5.3) pasa dentro de tolerancia para ambos solvers.
```

---

## 9. Pendientes (criterio de ingeniería / ficha técnica)
- Propiedades TPU (E, G, nu, densidad) de ficha técnica del material real.
- Tamaño de población / nº de generaciones: medir el costo de UN ciclo
  generar+evaluar para CADA ruta (la ruta gyroide es más cara) antes de fijar N.
- Holgura de montaje del CubeSat dentro de la cavidad (amortiguación de interfaz).
- Vía de mallado de volumen elegida (a hexaédrica / b tetraédrica), documentada.
