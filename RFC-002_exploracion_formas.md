# RFC-002 — Exploración de formas: topologías de lattice y cáscara macro

| Campo | Valor |
|---|---|
| Título | Exploración de geometrías alternativas (topología de la microestructura y forma de la cáscara) para enriquecer la selección |
| Autor | Omar Francisco Velázquez Juárez |
| Estado | Propuesta (borrador para revisión en aula) |
| Relación | **Extiende** RFC-001 (`RFC-001_optimizacion_evolutiva.md`) y el SRS (`SRS_protector_picogk.md`). NO los reemplaza. |
| Ámbito | Proyecto personal de aula (ciencia ciudadana). NO es investigación doctoral. |
| Fecha | 2026-06-08 |

---

## 1. Contexto y motivación

El generador del SRS-1 y la capa de optimización del RFC-001 producen un protector
con **dos restricciones de forma fijas**: la cáscara es una **caja** (paralelepípedo)
y la microestructura es una **rejilla de vigas ortogonal** (celda cúbica). El
optimizador solo mueve radios, paso y grosor **dentro de esa única topología**.

Esto limita el proceso de selección: no se puede comparar *mecanismos* distintos,
solo parámetros de uno. Distintas topologías de lattice tienen eficiencia
rigidez/masa muy diferente (p. ej. un octet truss es mucho más rígido por gramo que
una rejilla ortogonal), y muchos objetos a proteger no son cajas. Este RFC añade la
capacidad de **explorar formas** —micro y macro— para que el frente de Pareto
compare alternativas reales y la selección sea mejor fundamentada.

### Dentro de alcance
- **Eje micro (topología de viga):** familias de lattice de vigas adicionales a la
  ortogonal, manteniendo el mecanismo "beam lattice" del SRS.
- **Eje macro (cáscara):** formas de la banda protectora distintas a la caja
  (cilindro, esfera y, finalmente, malla arbitraria del objeto real).
- **Evidencia recuperable por fase** (§5): cada experimento deja un paquete inmutable
  y autodescrito para análisis posterior.

### Fuera de alcance (decisiones explícitas)
- **TPMS / gyroid / `IImplicit`:** el SRS los excluyó explícitamente. Meterlos reabre
  esa decisión de contrato → es un RFC aparte, no este.
- **Optimización topológica de forma libre** (densidad por elemento): seguimos en
  lattice paramétrica.
- **Simulación dinámica no-lineal** del colapso: igual que RFC-001, sigue siendo
  Nivel 2 fuera del bucle (la limitación del proxy lineal del RFC-001 §5 se hereda).

---

## 2. Los dos ejes de "forma" (no mezclar)

| Eje | Hoy | Alternativas de este RFC | Determinado por |
|---|---|---|---|
| **Micro — topología** | rejilla ortogonal (celda cúbica) | + diagonales de cara, + diagonales de cuerpo (BCC), octet/FCC | conectividad y nodos en `PoblarGrafo` (C#) |
| **Macro — cáscara** | caja | cilindro, esfera, malla arbitraria | dominio y prueba de banda en `CalcularGrafo` (FUNCIÓN 1) + confinamiento |

Se tratan por separado porque tienen **costo y valor distintos**: el eje micro es de
**mayor valor para la selección y menor riesgo** (conserva el camino rápido); el eje
macro es valioso para aplicabilidad pero más caro (ver §4).

---

## 3. FASE A — Topologías de viga (micro)

### 3.1 Familias propuestas
Todas son lattices de **vigas** (consistentes con el SRS; nada de TPMS):

| Topología | Nodos | Conectividad adicional a la ortogonal | Nota |
|---|---|---|---|
| `ortogonal` | rejilla de esquinas | — (X,Y,Z) | actual; baseline |
| `diag_cara` | rejilla de esquinas | diagonales en las 3 caras de la celda | ya existe el flag `bIncluirDiagonales` |
| `diag_cuerpo` (BCC) | esquinas + **centro de celda** | esquina↔centro | requiere familia de nodos extra (centros) |
| `octet` (FCC) | esquinas + **centros de cara** | aristas octet entre centros de cara | requiere centros de cara + struts específicos |

> Honestidad de implementación: `ortogonal` y `diag_cara` usan solo la rejilla de
> esquinas actual. `diag_cuerpo` y `octet` requieren **añadir familias de nodos**
> (centro de celda / centros de cara) y sus struts en `PoblarGrafo`. El gradiente de
> radio (`fRadio`) y el confinamiento por filtrado de nodos se reutilizan tal cual.

### 3.2 Camino computacional (clave)
Todas estas topologías son **grafos de nodos analíticos** → conservan el **modo
`graph` puro sin PicoGK** del RFC-001 (ms/individuo, sin ventana). NO reintroducen el
costo de voxelizar en el bucle. El volumen analítico y el frame-FEM PyNite se aplican
igual; el voxelizado exacto + STL sigue siendo solo para finalistas.

### 3.3 Estrategia de optimización (recomendada): frentes superpuestos
En vez de un gen categórico mixto (más complejo), **una corrida NSGA-II por
topología** (reusa el optimizador continuo actual) y luego **superposición de los
frentes** para comparar. Ventajas: bajo riesgo, comparación limpia de qué topología
domina cada región del trade-off. Alternativa futura: gen categórico único
(pymoo mixed-variable) si se quiere una sola corrida.

---

## 4. FASE B — Cáscara macro (forma del protector)

### 4.1 Formas
`caja` (actual) → `cilindro`, `esfera` → `malla` (STL del objeto real).

### 4.2 Tensión técnica a resolver (declarada, no oculta)
El bucle rápido del RFC-001 depende de que "¿el nodo está en la banda?" sea una
**prueba analítica de caja**. Para una forma arbitraria, "¿está dentro de la cáscara?"
necesita un **campo de distancia con signo (SDF)**. Hay dos vías:
- **Voxelizar por individuo** → reintroduce los **~27 s/individuo medidos** (RFC-001):
  inviable.
- **Precomputar el SDF UNA vez** (la forma macro es constante del problema, no
  variable de diseño) y consultarlo barato por nodo. **Recomendada.**

Para `cilindro`/`esfera` la prueba de banda es **analítica** (sin SDF) → baratas y de
bajo riesgo; se abordan primero. La `malla` arbitraria usa el SDF precomputado.

### 4.3 Condiciones de frontera del FEM
"Base empotrada + carga superior" asume caras planas z-min/z-max. Para formas no-caja
hay que **redefinir** apoyos y carga por **región/normal** (p. ej. apoyo en la zona de
menor Z; carga sobre la superficie exterior según su normal). Es una decisión de
ingeniería que debe documentarse por forma (no asumir).

### 4.4 API de PicoGK implicada (a VERIFICAR antes de usar — no inventar)
Capacidades que el SRS/firmas ya reconocen y que habrá que confirmar para esta fase:
`Voxels.Offset` (cáscara, ya verificada), `Mesh.mshFromStlFile` (cargar objeto, vista
en `IO/MeshIo.cs`), `new Voxels(in Mesh)`, SDF vía `IImplicit.fSignedDistance` /
muestreo de un `Voxels`. **El subagente verificador-api confirma cada firma contra
`leap71/PicoGK` antes de implementarla.**

---

## 5. Evidencia recuperable por fase (requisito central)

> Cada experimento (una corrida de optimización para una combinación
> topología×forma) deja un **paquete inmutable, autodescrito y recuperable** para
> análisis posterior. Nada de resultados sin proveniencia.

### 5.1 Estructura de directorios (inmutable por experimento)
```
optim/experimentos/<AAAAMMDD-HHMM>_<fase>_<forma>_<topologia>_seed<N>/
  run_manifest.json        # proveniencia completa (§5.2)  -- NO se sobrescribe
  frente_pareto.csv        # F + X de todas las soluciones no dominadas
  frente_pareto.png
  meta.json                # n_frente, tiempo, material, limitacion del proxy
  frente_imprimible.csv    # tras el filtro de imprimibilidad + umbrales usados
  finalistas/              # STL + geometry_report de los representativos
  log.txt                  # stdout de la corrida (verbose NSGA-II por generacion)
optim/experimentos/INDEX.md        # un renglon por experimento (registro navegable)
optim/experimentos/registro.csv    # mismo registro, legible por maquina
optim/comparacion/<AAAAMMDD-HHMM>/  # analisis cruzado (Fase A)
  frentes_superpuestos.png          # todas las topologias en un eje masa-desplazamiento
  dominancia.csv                    # que topologia domina cada region
  hipervolumen.csv                  # indicador de calidad por topologia
```
Regla: el directorio del experimento es **append-only**; re-correr genera uno nuevo
con su propia marca de tiempo. Así un análisis posterior siempre recupera el estado
exacto que produjo cada frente.

### 5.2 `run_manifest.json` (proveniencia — esquema)
```json
{
  "id_experimento": "20260608-1530_A_caja_octet_seed1",
  "fecha_utc": "2026-06-08T21:30:00Z",
  "rfc": "RFC-002", "fase": "A",
  "config": {
    "forma_macro": "caja", "topologia": "octet",
    "caja_mm": [30,24,18], "voxel_print_mm": 0.13,
    "rangos": {"radioExt":[0.4,1.5],"radioInt":[1.0,3.0],"paso":[4,8],"grosor":[8,14]}
  },
  "nsga2": {"pop":24,"gen":15,"n_offsprings":12,"seed":1},
  "filtro_imprimible": {"diam_min_mm":1.0,"paso_max_mm":6.0,"boquilla_mm":0.4},
  "versiones": {"picogk":"2.2.0","pymoo":"0.6.1.6","pynite":"3.0.0","dotnet":"9.0.x","git_commit":"<hash>"},
  "material": "PLACEHOLDER TPU 95A (E,nu,rho) — reemplazar por ficha real",
  "comando": "POP=24 GEN=15 SEED=1 TOPOLOGIA=octet FORMA=caja python optim/run_optimization.py",
  "limitacion_proxy": "FEM lineal-estatico: ordena rigidez relativa, NO predice colapso por impacto."
}
```

### 5.3 Recuperabilidad y reproducibilidad
- **Reproducible:** `run_manifest.json` (seed + config + versiones + commit) ⇒ re-correr
  reproduce el mismo frente (criterio heredado del RFC-001 §9).
- **Navegable:** `INDEX.md` / `registro.csv` listan cada experimento con sus claves
  (forma, topología, seed, nº frente, hipervolumen, fecha) → se localiza y recupera
  cualquier corrida sin reejecutar.
- **Inmutable:** los paquetes no se sobrescriben; el análisis posterior siempre tiene
  el artefacto original.

---

## 6. Contrato de datos (extensiones al RFC-001 §4)

`params.json` gana dos campos (con valores por defecto = comportamiento actual):
```json
{ "...": "campos del RFC-001",
  "Topologia": "ortogonal|diag_cara|diag_cuerpo|octet",
  "FormaMacro": "caja|cilindro|esfera|malla",
  "RutaMallaMacro": "opcional, STL del objeto si FormaMacro=malla"
}
```
`lattice_graph_<id>.json` y `geometry_report_<id>.json` no cambian de esquema (el
grafo ya es genérico: nodos+vigas+radios). El generador C# elige la conectividad y la
prueba de banda según `Topologia`/`FormaMacro`.

---

## 7. Guardrails y veracidad (heredados del SRS / RFC-001)

- **Beam lattice únicamente** (sin TPMS/`IImplicit` en este RFC). Salida **STL**.
- **No inventar API de PicoGK:** cada firma nueva (mesh load, SDF, Offset, voxelizado
  de malla) se verifica contra `leap71/PicoGK` antes de usarse.
- **Camino rápido preservado** en Fase A y en macro analítico (cilindro/esfera): el
  bucle no voxeliza por individuo. La `malla` arbitraria usa **SDF precomputado una
  vez**, nunca voxelizado por individuo.
- **Guardrails G1–G13 del SRS vigentes** por individuo (validación abortante →
  `ok:false`, sin tronar el lote).
- **No asumir valores sin justificar** (cargas, propiedades, umbrales de
  imprimibilidad por forma): se declaran y se hacen configurables.

---

## 8. Métricas de comparación (para "mejor selección")

- **Dominancia entre frentes:** qué topología/forma aporta soluciones no dominadas en
  cada región del trade-off masa–desplazamiento.
- **Hipervolumen** (pymoo) por configuración: indicador único de calidad del frente
  (mismo punto de referencia para todas).
- **Frente combinado:** unión no dominada de todas las configuraciones → el menú real
  del que el ingeniero elige.

---

## 9. Criterios de aceptación

```
[ ] Fase A: las 4 topologías generan grafo válido (no vacío) y corren el bucle headless.
[ ] Fase A: una corrida por topología produce su frente; se generan frentes superpuestos,
    dominancia.csv e hipervolumen.csv en optim/comparacion/.
[ ] Fase B (cilindro/esfera): prueba de banda analítica; frente no vacío; BCs del FEM
    documentadas por forma.
[ ] Fase B (malla): SDF precomputado UNA vez; el bucle NO voxeliza por individuo.
[ ] EVIDENCIA: cada experimento deja un directorio inmutable con run_manifest.json,
    frente CSV/PNG, meta, filtro, finalistas y log. INDEX.md/registro.csv actualizados.
[ ] REPRODUCIBLE: re-correr desde un manifest (misma seed/versiones) reproduce el frente.
[ ] No se introdujo API de PicoGK sin verificar contra la fuente oficial.
[ ] Se mantiene beam-lattice + salida STL; TPMS no se incluyó.
[ ] La limitación del proxy (RFC-001 §5) sigue declarada en cada salida.
```

---

## 10. Riesgos y decisiones abiertas

- **octet/BCC requieren familias de nodos extra** (centros de cara/celda): más código
  en `PoblarGrafo` y revisar el filtrado de banda para esos nodos.
- **SDF de malla arbitraria:** definir resolución del SDF precomputado (precisión vs
  memoria) y validar que la consulta por nodo es barata.
- **BCs del FEM por forma:** definir apoyo/carga para cilindro/esfera/malla con
  criterio físico (no asumir); afecta `f2` y la estabilidad del solver.
- **Imprimibilidad por forma/topología:** los umbrales del filtro (Ø de viga, claro
  de puente) pueden depender de la topología (los voladizos de octet ≠ ortogonal);
  parametrizar por configuración.
- **Costo total:** N topologías × M formas = varias corridas; calibrar pop/gen por el
  costo medido (como RFC-001 §10) y dejar todo recuperable.

---

## 11. Rol de Claude Code

Construye el arnés, no decide diseños: generaliza `PoblarGrafo` (topologías) y
`CalcularGrafo` (formas), añade el precómputo de SDF para malla, el sistema de
**paquetes de evidencia** (§5) con manifest/índice, y el análisis comparativo
(frentes superpuestos, dominancia, hipervolumen). Verifica cada firma de PicoGK
contra la fuente. Una vez construido, el bucle y la comparación corren solos.

---

> Documento de contenido (CC BY 4.0). Acompaña al RFC-001 y al SRS. El RFC dice *cómo*
> se construye; las decisiones de carga, material y umbrales requieren criterio de
> ingeniería y se declaran, no se inventan.
