# Comparación APPLES-TO-APPLES: beams 1U vs gyroide 1U

> Generado por `analizar_comparacion.py`. Compara las dos rutas geométricas
> (beam lattice vs gyroide TPMS) **sobre el mismo CubeSat 1U, con la misma carga y
> la misma base de masa**. Supera a la comparación anterior (prismas vs gyroide), que
> no era comparable. Todo en esta carpeta (`comparacion/`).

## Qué se igualó (para que la comparación sea legítima)

| Parámetro | Beams 1U | Gyroide 1U |
|---|---|---|
| Dominio (cavidad) | 105×105×118.5 mm | 105×105×118.5 mm |
| Carga | F_eq impacto, D_p=1.10 m → v=6.01 m/s, Ec=24.0 J | idéntica |
| Orientaciones | 6 ortogonales, peor-caso | idénticas |
| Rango de GrosorProtector | [8, 16] mm | [8, 16] mm |
| Base de masa | volumen EXACTO PicoGK × densidad TPU | idéntica |
| Material TPU | E=45 MPa, ν=0.48, ρ≈1210 | idéntico |
| Seed | 1 | 1 |

## Caveat intrínseco (no removible)

El FEM es **inseparable del tipo de geometría**: beams se resuelve como **frame 3D
(PyNite)**, el gyroide como **continuo hexaédrico (SfePy, con locking ~15–35 %)**. Por
eso los **desplazamientos absolutos NO son comparables entre rutas** — son escalas de
modelos distintos. Lo que **sí** es comparable es la **masa** (misma base/dominio/carga).
Conclusión de diseño: la masa es el eje limpio; el desplazamiento, solo para rankear
dentro de cada ruta.

## Archivos
- `comparacion_resumen.csv` — una fila por frente (ruta/FEM/comparable_AA + rangos + rodilla).
- `comparacion_detalle.csv` — cada solución (incluye prismas como contexto histórico, `comparable_AA=False`).
- `comparacion_AA_masa.png` — **la comparación válida**: masa de cada frente en el mismo eje [g].
- `comparacion_AA_fronts_logy.png` — frentes masa-vs-desplazamiento (log-y), con el caveat.
- `comparacion_AA_normalizada.png` — forma del trade-off normalizada por frente.
- `rigidez_limpia.csv` / `comparacion_rigidez_limpia.png` / `rigidez_limpia_meta.json` — demostrador de rigidez con AMBAS rutas en el mismo solver SfePy hex (ver abajo).

## Resultados

> ⚠️ **Corrección de bug (gyroide):** una primera versión reportó gyroide 2386–3214 g por
> dos bugs (nivel-set casi-macizo + `CalculateProperties` inflando cáscaras huecas; masa
> ~4.7× inflada). Corregidos (volumen por ocupación `bIsInside`), las cifras reales son
> las de abajo. El **beams nunca tuvo bug**.

| Frente | n | Masa [g] | Desplazamiento [mm] | Rodilla (masa, desp) |
|---|---|---|---|---|
| **beams 1U** | 16 | **160 – 836** | 19.4 – 33 895 | 234 g, 1959 mm |
| **gyroide 1U** | 12 | **598 – 1500** | 1.58 – 30.8 | 824 g, 5.62 mm |

### 1. Masa — rutas COMPARABLES (corregido)
Para el mismo protector 1U, las dos rutas son **comparables en masa**: beams **160–836 g**,
gyroide **598–1500 g**. **Los rangos SE SOLAPAN** (~598–836 g; ver `comparacion_AA_masa.png`).
**beams alcanza un mínimo más ligero** (160 g vs 598 g del gyroide más liviano → ~3.7× solo
en el extremo); el **gyroide abarca diseños más pesados/rígidos** (hasta 1500 g). El "beams
3–15× más ligero" de la primera versión era un artefacto del bug del gyroide. Físicamente:
beams = struts dispersos; gyroide = paredes TPMS (con su gradiente de espesor).

### 2. Rigidez — NO comparable en crudo, pero el patrón es claro
En `comparacion_AA_fronts_logy.png` los dos frentes caen en zonas opuestas: beams
**ligero pero muy flexible** (arriba-izquierda), gyroide **pesado pero rígido**
(abajo-derecha). Los 3 beams más ligeros (160–200 g, >20 000 mm) son prácticamente
**mecanismos** bajo carga lineal: lattices tan dispersas que el FEM lineal explota. No
se puede afirmar "el gyroide es más rígido" como veredicto directo, porque (a) el solver
difiere y (b) el gyroide es mucho más denso — son dos efectos confundidos.

### 3. Lectura de ingeniería
Es el trade-off clásico **strut-lattice vs TPMS**: beams compran ligereza a costa de
rigidez; el gyroide ofrece rigidez a masa moderada (rodilla 824 g, ~0.6× el CubeSat — ya
NO "1.8–2.4×" como sugería el dato con bug). Con la masa ya comparable, **ninguna ruta
domina** — y el desplazamiento no es cross-comparable, así que el veredicto de protección
queda para Nivel 2.

## Rigidez con un solo solver — demostrador (y su límite)

Se evaluó un subconjunto representativo (4 beams + 4 gyroide) con el **MISMO solver
(SfePy hex Q1), misma resolución (PasoMalla=5.5 mm), misma carga F_eq y orientación +X**.
Voxelizando también la lattice de beams (exportación de rejilla en C#). Los 4 diseños
gyroide son del frente **CORREGIDO** (fix#1 nivel-set + fix#2 volumen `bIsInside`),
abarcando el rango real 598–1500 g. Resultado (`comparacion_rigidez_limpia.png`, `rigidez_limpia.csv`):

| Ruta | id | masa_g | desp_SfePy_mm | n_hexas |
|---|---|---|---|---|
| beams | beams_234g | 235 | 29.8 | 2100 |
| beams | beams_487g | 488 | 12.6 | 3990 |
| beams | beams_663g | 661 | 10.4 | 4083 |
| beams | **beams_836g** | **832** | **3.09** | 5430 |
| gyroide | gyroid_598g | 598 | 30.8 | 3393 |
| gyroide | gyroid_684g | 684 | 14.8 | 3971 |
| gyroide | **gyroid_824g** | **824** | **4.96** | 4305 |
| gyroide | gyroid_1500g | 1500 | 1.49 | 7683 |

Re-corrida del 19 dic 2026 con el código actual (`dotnet run --no-build`, volumen por
ocupación `bIsInside_ocupacion_2mm` en los 4 `geometry_report` del gyroide): masas y
desplazamientos **idénticos** a la tabla anterior; solo cambian los tiempos (total 4.7 min).

Nota de malla: el gyroide es ahora TPMS poroso real. A 5.5 mm las paredes más delgadas
(~1.8 mm del 598g) quedan subresueltas (paso > 2×espesor), pero SfePy convergió sin
singularidades para los 4 diseños (desplazamientos 1.5–31 mm, ninguno absurdo >1e4 mm).
No fue necesario refinar la malla para ningún diseño.

**Novedad respecto al demostrador anterior:** ahora beams (160–836 g) y gyroide (598–1500 g)
**SE SOLAPAN en masa** (~598–836 g). A masa comparable (~830 g), el beam da 3.09 mm y el
gyroide 4.96 mm en SfePy — beams parece más rígido. Pero el sesgo beams-continuo hace
que esa lectura sea engañosa (ver sección siguiente).

### El demostrador es engañoso — y este es el hallazgo real

Voxelizar la lattice de beams y resolverla como **continuo** la hace ver **mucho más
rígida de lo que es**: el mismo beam de 832 g da **3.09 mm en SfePy continuo vs 19.45 mm
en PyNite frame** — un factor **~6×**. El continuo "rellena" los nodos como sólido y a
5.5 mm los struts (radio ~1.8 mm) quedan subresueltos → sobreestima la rigidez.

Esto invierte el veredicto según el modelo que creas:
- **Continuo (SfePy):** beams más rígido por gramo.
- **Frame (PyNite, el modelo correcto para barras esbeltas):** con 19.45 mm, el beam de
  832 g es MUCHO más flexible que el gyroide de 824 g (4.96 mm en SfePy) — el **gyroide
  probablemente gana**, aunque los solvers difieren.

**Conclusión honesta: no hay un veredicto de rigidez-por-gramo robusto.** Los dos solvers
discrepan ~6× en beams y ninguno es inequívocamente correcto (frame ≠ continuo; un
lattice impreso con nodos gruesos está en algún punto intermedio). Forzar ambas rutas al
mismo solver NO elimina el sesgo: solo lo traslada al solver que es "equivocado" para una
de las dos geometrías. Una resolución fina (2 mm) reduciría el subresuelto pero costaría
>3 h (487 g tardó 24 min/eval) y NO arreglaría el problema de fondo (continuo vs frame).

**Observación nueva con el gyroide corregido:** con los rangos solapados (598–836 g), la
comparación de rigidez-por-gramo en el demostrador es más directa que antes. Sin embargo,
el sesgo de ~6× en beams persiste independientemente del gyroide, y el veredicto sigue
siendo indeterminado en el proxy lineal.

### Qué SÍ queda firme
**La comparación de MASA** (rangos solapados, ninguna ruta domina) es la conclusión que
no depende del solver de rigidez. Para un veredicto de rigidez real hay que ir a
**Nivel 2** (FEA dinámico no-lineal o ensayo de caída físico), no a más proxies lineales.

## Notas
- **Reproducibilidad:** ambas corridas son deterministas (misma seed → mismos individuos,
  confirmado en beams y gyroide). El "SKIP" del check mínimo (pop=4/gen=1) solo refleja
  que ese frente queda vacío, no falta de determinismo.
- **Contexto histórico:** los frentes de prismas (RFC-002, caja 22 mm, carga 1 N) quedan
  en `comparacion_detalle.csv` con `comparable_AA=False` — NO comparables con el 1U.
- **Limitación central (ambas rutas):** el proxy lineal cuasi-estático ORDENA diseños;
  NO predice los g reales del impacto (Nivel 2 = FEA dinámico / ensayo de caída).
