# RFC-001 — Capa de Optimización Evolutiva para el Protector con Gradiente de Rigidez

| Campo | Valor |
|---|---|
| Título | Optimización multi-objetivo (NSGA-II) de la lattice paramétrica del protector |
| Autor | Omar Francisco Velázquez Juárez |
| Estado | Propuesta (borrador para revisión en aula) |
| Relación | **Extiende** el SRS del protector (`SRS_protector_picogk.md`, SRS-1). NO lo reemplaza. |
| Ámbito | Proyecto personal de aula (ciencia ciudadana). NO es investigación doctoral. |
| Fecha | 2026 |

---

## 1. Contexto y alcance

El SRS-1 especifica un generador geométrico determinista: dados unos parámetros
(radios de viga, paso de celda, grosor, resolución de voxel), PicoGK produce una
malla STL de la estructura protectora. Ese generador **ya está implementado y
funciona**.

Este RFC añade una **capa de optimización** por encima del generador: en lugar de
que un humano elija los parámetros a mano, un algoritmo evolutivo multi-objetivo
(NSGA-II) busca automáticamente los conjuntos de parámetros que mejor equilibran
**rigidez** y **economía de material**, produciendo un frente de soluciones de
compromiso (frente de Pareto).

### Dentro de alcance
- Bucle automático headless: generar → evaluar → seleccionar → repetir.
- Evaluación de dos niveles (proxy barato en el bucle; validación fuera del bucle).
- Frente de Pareto rigidez-vs-material como entregable.
- Entorno reproducible vía conda.

### Fuera de alcance
- No se modifica el generador geométrico del SRS-1 (se invoca tal cual).
- No se usa LLM como operador evolutivo (descartado por sobreingeniería para este ámbito).
- No se usa optimización topológica de forma libre (mantenemos la lattice paramétrica).
- No se simula impacto dinámico real dentro del bucle (ver §5, limitación del proxy).

---

## 2. Objetivos de optimización

Problema multi-objetivo. Minimizamos un vector de objetivos (convención NSGA-II:
todo se plantea como minimización).

| Objetivo | Símbolo | Sentido | Cómo se obtiene |
|---|---|---|---|
| Material | `f1 = masa` | minimizar | Volumen de Voxels (PicoGK) × densidad TPU |
| Flexibilidad interior (inverso de rigidez) | `f2 = desplazamiento_bajo_carga` | minimizar | Frame-FEM (PyNite): desplazamiento nodal máximo bajo carga de prueba |

Minimizar `f2` equivale a maximizar la rigidez. Plantear ambos como minimización
es la convención que NSGA-II espera.

### Variables de decisión (genotipo)

| Variable | Tipo | Rango sugerido (mm) | Restricción |
|---|---|---|---|
| `RadioVigaExterior` | float | [0.4, 1.5] | `< RadioVigaInterior` |
| `RadioVigaInterior` | float | [1.0, 3.0] | `> RadioVigaExterior` |
| `PasoCelda` | float | [3.0, 8.0] | — |
| `GrosorProtector` | float | [8.0, 20.0] | — |

`ResolucionVoxel` se mantiene fija durante la optimización (no es variable de
diseño; afecta solo precisión/tiempo de render). Las dimensiones de la caja son
constantes del problema.

### Restricciones
- `RadioVigaExterior < RadioVigaInterior` (gradiente unidireccional, heredada del SRS-1).
- `2 * RadioVigaExterior >= DiametroBoquilla` (imprimibilidad, guardrail A.2 del SRS-1).
- Estas se implementan como restricciones de pymoo (`n_constr`), penalizando o
  descartando individuos inválidos. NO se confía en que el optimizador las respete
  por sí solo.

---

## 3. Arquitectura del pipeline

```
                 ┌─────────────────────────────────────────────┐
                 │  OPTIMIZADOR  (Python, pymoo NSGA-II)         │
                 │  propone población de genotipos               │
                 └───────────────┬─────────────────────────────┘
                                 │ parámetros (JSON)
                                 ▼
        ┌────────────────────────────────────────────────────┐
        │  PUENTE C#↔Python  (intercambio por archivos)         │
        └───────────────┬───────────────────────┬─────────────┘
                        │                         │
            params.json ▼                         ▲ metrics.json
        ┌───────────────────────────┐   ┌─────────────────────────┐
        │ GENERADOR  (C# / PicoGK)   │   │ EVALUADOR  (Python)      │
        │ - lee params.json          │   │ - lee malla/volumen      │
        │ - construye lattice         │   │ - construye frame-FEM    │
        │ - exporta STL               │   │   (PyNite) desde la      │
        │ - reporta VOLUMEN a disco   │   │   lattice                │
        └───────────────────────────┘   │ - corre analyze_linear   │
                                          │ - extrae desplazamiento  │
                                          │ - escribe metrics.json   │
                                          └─────────────────────────┘
```

El bucle es headless: sin viewer, sin intervención humana, hasta convergencia o
número máximo de generaciones. El frente de Pareto resultante se guarda a disco.

---

## 4. Contrato de datos (puente C#↔Python)

El acoplamiento se hace **por archivos en disco** (la vía más simple y robusta
para cruzar dos runtimes; evita interoperabilidad binaria frágil). Por cada
individuo evaluado:

### Entrada al generador — `params.json`
```json
{
  "id": "gen003_ind017",
  "RadioVigaExterior": 0.7,
  "RadioVigaInterior": 2.1,
  "PasoCelda": 4.5,
  "GrosorProtector": 12.0,
  "ResolucionVoxel": 0.3,
  "DimensionesCaja": [80.0, 60.0, 40.0],
  "DiametroBoquilla": 0.4
}
```

### Salida del generador — `geometry_report.json`
El generador C# debe reportar, además de exportar el STL:
```json
{
  "id": "gen003_ind017",
  "ok": true,
  "volumen_mm3": 14820.5,
  "n_nodos": 512,
  "n_beams": 1340,
  "ruta_stl": "out/gen003_ind017.stl"
}
```
`volumen_mm3` se obtiene del objeto `Voxels` de PicoGK. `n_nodos`/`n_beams` y la
lista de conectividad alimentan el frame-FEM (ver nota de implementación abajo).

### Salida del evaluador — `metrics.json`
```json
{
  "id": "gen003_ind017",
  "ok": true,
  "f1_masa_g": 17.78,
  "f2_desplazamiento_mm": 0.42,
  "violaciones": []
}
```

### Nota de implementación del frame-FEM
PyNite necesita la **topología de la lattice** (nodos + conectividad + radio por
viga), no la malla STL. Dos opciones:
- (a) El generador C# exporta también la lista de nodos/beams en un JSON aparte
  (`lattice_graph.json`), que el evaluador Python consume directamente. **Recomendada.**
- (b) El evaluador reconstruye la topología desde la misma parametrización en
  Python (duplicando la lógica de poblado de la lattice). Más frágil, evitar.

Con la opción (a), el evaluador mapea cada viga a un `add_member` de PyNite, con
área de sección `A = π·r²` derivada del radio, material TPU (E, G, nu, rho).

---

## 5. Esquema de evaluación de dos niveles

### Nivel 1 — Proxy barato (dentro del bucle, cada individuo)
- **Material:** volumen de PicoGK × densidad. Exacto, milisegundos.
- **Rigidez:** frame-FEM lineal-estático (PyNite). Se fija el interior, se aplica
  una carga de prueba en el exterior, se mide el desplazamiento. Rápido.

### Nivel 2 — Validación (FUERA del bucle, solo finalistas del frente de Pareto)
- FEA más completo o ensayo físico de impresión sobre los pocos diseños del
  frente que interesen.

### LIMITACIÓN CRÍTICA DEL PROXY (declaración obligatoria)
El frame-FEM del Nivel 1 es **lineal-elástico y cuasi-estático**. El objetivo
físico real del protector —absorber impacto **colapsando** localmente— es un
fenómeno **no-lineal y dinámico** (deformación grande, pandeo, contacto). El
proxy lineal **NO modela el colapso real**: sirve para *ordenar y comparar*
diseños entre sí por rigidez relativa, NO para predecir el comportamiento
absoluto ante impacto. Cualquier afirmación de "este diseño absorbe X energía de
impacto" requiere el Nivel 2. Esta limitación es parte del diseño, no un defecto
a ocultar, y debe enseñarse explícitamente (ver documento didáctico).

---

## 6. Entorno y dependencias (requisito duro: conda, nunca en base)

### Regla de entorno
**Todo el lado Python se instala en un entorno conda dedicado. Nunca en el
entorno `base`.** Verificar el entorno activo antes de instalar nada.

```bash
# Crear entorno dedicado (NumPy preinstalado, como recomienda pymoo)
conda create -n protector-opt -y python=3.12 numpy
conda activate protector-opt

# Confirmar que NO estamos en base antes de instalar
python -c "import sys; print(sys.prefix)"   # debe apuntar a .../envs/protector-opt

# Instalar dependencias Python vía pip dentro del entorno activo
pip install -U pymoo
pip install PyNiteFEA
pip install matplotlib   # visualización del frente de Pareto
```

### Dependencias — lado Python (en conda)
| Paquete | Uso | Import verificado |
|---|---|---|
| pymoo | NSGA-II, frente de Pareto, hipervolumen | `from pymoo.algorithms.moo.nsga2 import NSGA2` |
| PyNite (paquete `PyNiteFEA`) | Frame-FEM 3D | `from Pynite import FEModel3D` |
| numpy | base numérica (requerido por pymoo) | `import numpy` |
| matplotlib | gráfica del frente | `import matplotlib.pyplot` |

> Nota: el paquete se instala como `PyNiteFEA` pero se importa como `Pynite`
> (con P mayúscula y resto minúsculas en versiones modernas).

### Dependencia — lado C# (FUERA de conda)
PicoGK corre sobre .NET, no sobre Python. NO vive en el entorno conda. Es el
proyecto del SRS-1 / runbook Windows 11 ya existente. El entorno conda y el
proyecto .NET coexisten; el puente §4 los comunica por archivos.

---

## 7. Configuración de NSGA-II (referencia verificada de pymoo)

Firma y operadores confirmados contra la documentación oficial de pymoo:

```python
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PM
from pymoo.operators.sampling.rnd import FloatRandomSampling
from pymoo.optimize import minimize

algorithm = NSGA2(
    pop_size=40,
    n_offsprings=10,
    sampling=FloatRandomSampling(),
    crossover=SBX(prob=0.9, eta=15),
    mutation=PM(eta=20),
    eliminate_duplicates=True,
)
# res = minimize(problem, algorithm, ('n_gen', 50), seed=1, verbose=True)
# res.F -> objetivos del frente de Pareto ; res.X -> parámetros correspondientes
```

El problema se define heredando de `pymoo.core.problem.Problem` (o
`ElementwiseProblem`), donde `_evaluate` invoca el puente §4: escribe
`params.json`, lanza el generador C#, lee `geometry_report.json` y `metrics.json`,
y devuelve `out["F"]` (objetivos) y `out["G"]` (restricciones).

---

## 8. Rol de Claude Code

Claude Code **construye el arnés**, no es el optimizador ni decide diseños:
- El `Problem` de pymoo y el wrapper de NSGA-II.
- El puente §4 (escritura/lectura de JSON, invocación del proceso C#).
- El traductor `lattice_graph.json` → modelo PyNite.
- El extractor de volumen del lado C# (si no existe ya en el SRS-1).
- El script de visualización y guardado del frente de Pareto.

Una vez construido, el bucle corre solo. El LLM no participa en cada iteración.

---

## 9. Criterios de aceptación

```
[ ] El entorno conda 'protector-opt' existe y NO es base; sys.prefix lo confirma.
[ ] pymoo y Pynite importan sin error dentro del entorno.
[ ] El generador C# lee params.json y escribe geometry_report.json + lattice_graph.json + STL.
[ ] El evaluador construye el frame-FEM desde lattice_graph.json y corre analyze_linear sin excepción.
[ ] Las restricciones (radio ext<int; imprimibilidad) se aplican como G en pymoo; individuos inválidos penalizados.
[ ] El bucle corre headless N generaciones sin intervención.
[ ] Produce un frente de Pareto no vacío (res.F con >1 solución no dominada).
[ ] El frente se guarda a disco (CSV/JSON) y se grafica (material vs desplazamiento).
[ ] La limitación del proxy (§5) está documentada en la salida, no oculta.
[ ] Reproducibilidad: misma seed -> mismo frente.
```

---

## 10. Pendientes / decisiones abiertas
- Definir la carga de prueba exacta del frame-FEM (magnitud, dirección, nodos de
  aplicación y de apoyo) que represente el caso de uso del protector. Requiere
  criterio de ingeniería; no asumir valores sin justificar.
- Confirmar densidad y propiedades elásticas (E, G, nu) del TPU específico a usar,
  de ficha técnica del material, no de memoria.
- Decidir tamaño de población y nº de generaciones según el coste real de una
  evaluación (medir el tiempo de un ciclo generar+evaluar antes de fijar N).
