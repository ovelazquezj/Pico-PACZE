# Optimizaciones 1U con la masa de la carcasa acoplada a la carga

Fecha: 2026-12-20. Corridas NSGA-II de las dos rutas (beams y gyroide) para el CubeSat 1U.
Ahora la carga de impacto cuenta la masa de la carcasa: lo que cae es el CubeSat más la carcasa.
Los resultados de v1.0.0 (`resultados_beams_1U/`, `optim/resultados_gyroide_1U/`) no se tocaron.

## Qué cambió en la carga

- **v1.0.0:** se usa m = 1.33 kg (solo el CubeSat).
- **Ahora:** m_total = 1.33 kg + m_protector. Esa masa entra en la velocidad terminal y en la energía:
  v = √(2·m_total·g / (ρ·Cd·A)), Ec = ½·m_total·v² y F_eq = Ec/s. Por eso F_eq crece con m_total².
- El paracaídas sigue fijo: D_p = 1.10 m, ρ = 1.013 kg/m³, Cd = 0.75.
- **m_protector** es la misma masa que el NSGA-II usa como f1:
  - **gyroide:** volumen `bIsInside` del `geometry_report` × densidad del TPU.
  - **beams:** volumen ANALÍTICO de los troncos de cono × densidad. El CSV final da la masa EXACTA de
    PicoGK, que es menor (el analítico cuenta dos veces los solapes). Para el mismo diseño, la carga
    aplicada a beams sale entre 1.2 y 1.5 veces más alta que si se usara la masa exacta. Ese sesgo es
    conservador. La columna `masa_carga_g` del CSV guarda la masa que se usó en la carga.
- Código: `optim/impact_load.py` (parámetro `masa_protector_kg`, por defecto 0). Los scripts se
  activan con el flag `--acoplar-masa` de `optim/run_beams_1U.py` y `optim/run_gyroide_1U.py`.

## Dos cambios más que afectan la lectura

1. **Filtro de validez gyroide** (`optim/evaluator_gyroide.py`, decisión del autor, commit 9cddecc).
   Un individuo se marca NO válido y se penaliza como restricción violada (G3 = 1, F = 1e9) **solo si
   su desplazamiento es mayor del umbral** (mecanismo: SfePy devuelve 1e12–1e14 mm sin fallar). Estas
  corridas usaron 1e3 mm; desde el 2026-12-21 el umbral es 1e6 mm (margen con E = 9.8 MPa) y
  clasifica igual a los 119 individuos evaluados. La
   fracción del componente principal conexo por caras se registra como diagnóstico, sin invalidar.

   - **Corrida actual:** 8 de 60 individuos no válidos, todos por desplazamiento (1.8e13 a 1.0e14 mm).
     Su conectividad va de 4.1 % a 99.9 %: cinco tenían más del 95 %, así que la conectividad no
     detecta esos mecanismos.
   - **Ahora entran al frente** los dos diseños que la regla anterior descartaba por tener el 94.8 %
     de conectividad: `g000_i001` (771 g, 27.1 mm) y `g002_i011` (772 g, 27.0 mm).
   - **Corrida anterior** (regla doble: desplazamiento o conectividad < 95 %): descartó 11 de 60. Dos
     de ellos solo por el 94.8 %, con desplazamientos plausibles: `g000_i001` (771 g, 27 mm) y
     `g001_i008` (1198 g, 7 mm).
   - **Beams:** el umbral existe solo como opción (`--umbral-desp-mm`) y aquí **no** se activó, para
     no mezclar dos cambios contra v1.0.0.
2. **Rodilla = punto más cercano a la utopía normalizada** (`optim/seleccion_frente.py`, el mismo
   criterio que `comparacion/analizar_comparacion.py`), no el índice central n//2. Con este criterio,
   la rodilla de v1.0.0 habría sido: beams 234 g / 1959 mm (antes, 487 g / 266.5 mm); gyroide
   824 g / 5.62 mm (antes, 821 g / 5.82 mm).

## Parámetros de corrida (los mismos que v1.0.0)

| | beams | gyroide |
|---|---|---|
| pop / gen / seed | 16 / 6 / 1 | 12 / 5 / 1 |
| caja | 105×105×118.5 mm | 105×105×118.5 mm |
| voxel | 0.6 mm (impresión) | 0.6 mm; malla de volumen 5.5 mm |
| rangos | los de v1.0.0 | los de v1.0.0 |
| tiempo NSGA-II | 18 543 s (5.2 h) | 6 264 s (1.7 h; sonda 57 s/ciclo) |

Los tiempos de ciclo de beams fueron de 3 a 25 veces los de v1.0.0 (sonda: 322 s; v1.0.0: 13 s),
porque la máquina estaba cargada con otros trabajos. Los resultados no dependen del tiempo.

**Comando de la corrida gyroide** (2026-12-20, entorno conda `protector-opt`), lanzado con un
envoltorio que reintenta dotnet solo si sale con 0xC0000374 (ver Incidencias):

```
python run_con_reintento.py optim/run_gyroide_1U.py --acoplar-masa --pop 12 --gen 5 \
    --out-dir resultados_1U_masa_acoplada/gyroide --bridge-dir optim/bridge_gyroide_1U_acoplada
```

## Resultados frente a v1.0.0

| | beams v1.0.0 | beams acoplada | gyroide v1.0.0 | gyroide acoplada |
|---|---|---|---|---|
| soluciones | 16 | 16 | 12 | 11 (10 geometrías distintas) |
| masa (g) | 160–836 | 161–1174 | 598–1500 | 578–1466 |
| desplazamiento (mm) | 19.5–33 895 | 54.8–48 322 | 1.58–30.8 | 7.07–184.5 |
| F_eq (N) | 1504–2644 | 2950–9282 | 1515–2817 | 5320–7076 |
| m_total (kg) | 1.33 | 1.52–3.10 (masa analítica) | 1.33 | 1.91–2.80 |

- **Frente gyroide actual (filtro solo por desplazamiento):**
  - Las dos primeras filas del CSV son la misma geometría: `g003_i003` y `g004_i007` difieren en
    EspesorParedInterior en 1e-5 mm, y pymoo no las une (578.38 g, 184.5 mm).
  - Frente a la corrida anterior con la regla doble (7 soluciones, 513–1419 g, 6.79–42.2 mm,
    5744–7016 N), el frente tiene más puntos y otra trayectoria. El extremo ligero es más pesado y
    mucho más flexible: 578 g y 184 mm, contra 513 g y 42 mm. El extremo rígido es parecido: 1466 g
    y 7.07 mm, contra 1419 g y 6.79 mm.
- **Carga:** para cada diseño, F_eq se multiplica por (m_total/1.33)²: de 1.3 a 5.4 en beams (con la
  masa analítica) y de 2.1 a 4.4 en gyroide. En consecuencia, los desplazamientos suben en todo el
  frente. El más rígido pasa de 19.5 a 54.8 mm (beams) y de 1.58 a 7.07 mm (gyroide).
- **Forma del frente** (rehecho el 2026-12-21 con el frente gyroide vigente, de 11 filas; script
  `comparar_v1.py`; la parte de beams sale idéntica): el acoplamiento penaliza más a los diseños
  pesados, porque F_eq ∝ m_total².
  Si se re-escala el frente de v1.0.0 a posteriori (desp × (m_total/1.33)²; es exacto en un FEM lineal
  para gyroide, y en beams es aproximado porque usa la masa exacta y no la analítica),
  cambia poco el orden: en beams un punto (582 g) pasa a estar dominado, y en gyroide dos
  (636 y 704 g). Ver `comparacion_v1_vs_acoplada.png` / `.json`.
  - El re-escalado es exacto en gyroide: la rodilla acoplada (703.475 g, 34.246 mm) es la misma
    geometría que el individuo `g0 i7` de v1.0.0 (703.475 g, 14.650 mm), y 14.650 × (2.0335/1.33)²
    = 34.25 mm.
- **Re-optimizado contra v1.0.0 re-escalado.** Ningún frente domina al otro en todo el rango.
  - **Gyroide** (frente vigente, 11 filas; rehecho el 2026-12-21): el frente acoplado domina 7 de
    los 12 puntos re-escalados de v1.0.0, y v1.0.0 re-escalado domina 3 de las 10 geometrías
    acopladas (más la rodilla, que es la misma geometría y empata).
    - Gana en los extremos: más ligero (578 g, aunque muy flexible: 184 mm) y más rígido (1374 g y
      7.43 mm; 1466 g y 7.07 mm, contra 1500 g y 7.16 mm).
    - En el tramo medio gana `g003_i002` (775 g, 13.8 mm), que domina los cinco puntos re-escalados
      de 821 a 1362 g (14–15 mm). Así cambia la conclusión de la corrida anterior, en la que v1.0.0
      re-escalado ganaba entre 820 y 1360 g.
    - Pierde en 620.5 g (59.3 mm, contra 616.7 g y 55.2 mm) y en 771–772 g (unos 27 mm, contra
      753 g y 22.8 mm). Entre 776 y 1374 g el frente acoplado no tiene puntos.
    - Esas pérdidas indican una convergencia incompleta con pop = 12 / gen = 5, no un efecto físico.
    - Cifras en `comparacion_v1_vs_acoplada.json` (frente acoplado y re-escalado).
  - **Beams:** el frente acoplado gana entre 560 y 800 g (unos 90–67 mm, contra 200–360 mm) y pierde
    entre 250 y 500 g. Parte de la desventaja viene del sesgo de la masa analítica descrito arriba.
- **Desplazamientos > 1e3 mm en beams:** 6 de los 16 puntos del frente acoplado (5 en v1.0.0). Son
  lattices ortogonales ligeras, dominadas por flexión. Con el umbral del gyroide quedarían fuera.

## Finalistas (masa oficial = volumen de la malla STL × 1.21 g/cm³)

| ruta | finalista | masa del frente (g) | **masa STL (g)** | desp. (mm) | F_eq (N) | carpeta |
|---|---|---|---|---|---|---|
| gyroide | más ligero | 578.4 | **605.9** | 184.46 | 5822 | `gyroide/stl_01_mas_ligero_578g_184.462mm/` |
| gyroide | **rodilla** | 703.5 | **777.2** | 34.25 | 6294 | `gyroide/stl_02_rodilla_703g_34.246mm/` |
| gyroide | más rígido | 1466.3 | **1423.1** | 7.07 | 7076 | `gyroide/stl_03_mas_rigido_1466g_7.069mm/` |
| beams | más ligero | 160.9 | **158.6** | 48 322 | 3131 | `beams/stl_01_mas_ligero_161g_48321.563mm/` |
| beams | **rodilla** | 206.5 | **203.9** | 2966 | 3349 | `beams/stl_02_rodilla_207g_2965.741mm/` |
| beams | más rígido | 1173.8 | **1162.0** | 54.75 | 9282 | `beams/stl_03_mas_rigido_1174g_54.754mm/` |

- **Rodilla gyroide** (utopía normalizada lineal, sin log10):
  - Parámetros: espExt 2.1534, espInt 7.8496, celda 10.1285, grosor 8.9269 mm. Volumen STL
    642 283 mm³ (STL de 77 MB; el más ligero pesa 133 MB y el más rígido 127 MB).
  - **Cambió respecto a la corrida anterior:** antes era 953 g de bucle / 934 g de malla, 16.6 mm y
    7016 N, con espExt 2.0949, espInt 5.0156, celda 7.6276 y grosor 10.0985 mm.
  - La segunda más cercana a la utopía es `g003_i002`: 775.2 g, 13.8 mm y 5894 N (distancia
    normalizada 0.225, contra 0.208 de la rodilla).
  - **Comparación con `g003_i002` (2026-12-21, a petición del autor),** en
    `gyroide/stl_alt_g003_i002_775g_13.809mm/` (espExt 2.5144, espInt 7.2632, celda 12.7978,
    grosor 10.2159 mm; voxel de exportación 0.83 mm):

    | | rodilla `g000_i007` | `g003_i002` |
    |---|---|---|
    | masa de malla STL | **777.2 g** (642 283 mm³) | **808.1 g** (667 840 mm³) |
    | masa del bucle / de geometry_report | 703.5 / 739.0 g | 775.2 / 824.1 g |
    | desplazamiento, malla del bucle (voxel 0.60) | 34.25 mm (1 componente) | 13.81 mm (13 componentes por caras, 99.7 %) |
    | desplazamiento, malla de exportación | 34.35 mm (voxel 0.71, 1 componente) | **mecanismo, 1.96e13 mm** (voxel 0.83, 5 componentes) |
    | F_eq | 6294 N | 5894 N |
    | islas sueltas en el STL (además del sólido) | 209 | 421 |

    `g003_i002` es 31 g más pesado y, en la malla del bucle, 2.5 veces más rígido; pero su rigidez
    depende del voxel: con la malla de exportación SfePy no lo resuelve. La rodilla da el mismo
    resultado con las dos mallas. Las islas son motas de 8 a 20 vértices que el slicer imprimiría
    como restos sueltos; las dos piezas las tienen.
- Rodilla beams: rExt 1.8185, rInt 2.4467, paso 11.0294, grosor 10.0808 mm. Volumen STL 168 482 mm³.
- **Rodilla beams con desplazamiento en log10 (decisión del autor, 2026-12-20):** el punto 8 del
  frente, 561 g de bucle / **550 g de malla STL** y 90.6 mm (F_eq = 3986 N), en
  `beams/stl_02_rodilla_log_561g_90.604mm/`. Es la que pasa a `finalistas_ensayo/`.
  `optim/run_beams_1U.py` ya usa `log_f2=True` en `seleccion_frente.py`. La carpeta
  `stl_02_rodilla_207g_2965.741mm/` es la rodilla con normalización lineal y queda como registro.
- **Advertencia (histórica) sobre la rodilla beams lineal:** su desplazamiento proxy (2966 mm) supera el umbral de
  1e3 mm. El rango de desplazamiento del frente beams abarca tres órdenes de magnitud, y la
  normalización lineal lleva la «rodilla» al tramo ligero y flexible. Ese diseño es casi tan blando
  como el más ligero. Antes de imprimirlo para una prueba de caída, conviene que el autor confirme el
  criterio para beams.
- La masa STL de gyroide difiere de la masa `bIsInside` (rejilla de 2 mm) entre −3 % y +10.5 %. En
  la corrida actual: +4.8 % (más ligero), +10.5 % (rodilla) y −2.9 % (más rígido). La de
  beams difiere en menos del 2 % de la de PicoGK.
- Cada carpeta contiene `params_*.json`, `geometry_report_*.json`, `volume_grid_*.json` y el STL. Los
  STL están en `.gitignore` y se regeneran con los params.

## Verificación con el flag apagado (`verificacion_flag_apagado/`)

- **Carga:** `F_eq_desde_grosor_mm(g, D_p=1.10)` y la misma llamada con `masa_protector_kg=0.0` son
  bit-idénticas en 2001 grosores de 8 a 16 mm.
- **Beams:** una corrida corta (pop 4, gen 2, seed 1) con el código original y con el nuevo dio X, F
  y el frente bit-idénticos en las 8 evaluaciones (`prueba_corta/`).
- **Gyroide:** en la misma prueba, los individuos válidos dan F bit-idéntica. Solo difieren los dos
  que marca el filtro.
- **Frente gyroide completo con el filtro solo por desplazamiento** (repetido el 2026-12-21; flag
  apagado, pop 12, gen 5, seed 1, material de referencia E = 45 MPa y 1210 kg/m³ para comparar con
  v1.0.0; `gyroide_filtro_desp/`): **tampoco es igual al de v1.0.0.**
  - Da 12 soluciones de 587 a 1489 g (1.59–128 mm), contra 12 de 598 a 1500 g (1.58–30.8 mm).
  - Solo comparten un punto (1361.99 g, 3.376 mm). v1.0.0 domina 4 de los 12 puntos nuevos (600,
    768, 897 y 1108 g); ningún punto nuevo domina a v1.0.0.
  - 4 de 60 individuos no válidos, todos por desplazamiento (1.8e13 a 7.2e13 mm); entre ellos
    `g000_i002`, el mismo que en la corrida anterior, que cambia la trayectoria desde la generación 0.
  - La corrida empezó antes de subir el umbral y usó 1e3 mm; con 1e6 se clasifica igual.
  - El campo `material_fuente` del `meta_gyroide_1U.json` cita la ficha Bambu (E = 9.8) porque es el
    texto del módulo; los valores usados fueron los de referencia, como confirma el punto común con
    v1.0.0, idéntico hasta el último decimal.
  - Conclusión: la diferencia con v1.0.0 viene del filtro de validez, no del acoplamiento.
- **Frente gyroide completo con el filtro anterior** (desplazamiento o conectividad < 95 %; flag
  apagado, pop 12, gen 5, seed 1, `gyroide_filtro/`): **NO es igual al de v1.0.0.** Da 10 soluciones de 551 a 1493 g, contra 12 de
  598 a 1500 g.
  - Causa: según `conectividad_individuos_v1.0.0.txt`, en la generación 0 de v1.0.0 había dos
    individuos que el filtro marca: `g000_i001` (94.8 %) y `g000_i002` (4.1 %, 2.5e13 mm). Al
    excluirlos cambia la trayectoria del NSGA-II.
  - Hubo un cierre nativo de dotnet (0xC0000374) en `g004_i005`. Se re-evaluó aparte (1506 g,
    1.61 mm): queda dominado por el frente, así que no cambia el resultado.
  - La reproducibilidad interna de beams (2 corridas de pop 4 y gen 1) da SKIP por frente vacío,
    igual que en v1.0.0.
  - Conclusión: el CSV de beams es byte-idéntico con el flag apagado. El CSV de gyroide cambia por el
    filtro de validez, no por el acoplamiento.

## Incidencias

- **Dos procesos PicoGK a la vez se interfieren.** Ambos escriben en `%HOMEDRIVE%%HOMEPATH%\PicoGK.log`.
  El primer intento de la corrida gyroide acoplada, lanzado en paralelo con otro gyroide, tuvo 6
  cierres de dotnet; se descartó y se repitió sola (0 fallos). La verificación se corrió con
  `HOMEPATH` propio para no chocar.
- **Cierres nativos de dotnet (0xC0000374, corrupción del heap) en la corrida gyroide actual.** El
  primer intento tuvo uno en `g001_i000`, sin otro proceso PicoGK en marcha. Se descartó y se
  relanzó con `run_con_reintento.py`, un envoltorio fuera del repositorio que repite la llamada a
  dotnet solo con ese código de salida (el generador C# es determinista). En la corrida final hubo
  un reintento (`g001_i011`) y 0 individuos perdidos.
- La sonda gyroide (individuo fijo de referencia) no es válida (malla al 91.9 %, 3e13 mm). Solo se
  usa para medir el costo.
- Puentes intermedios: `optim/bridge_beams_1U_acoplada*`, `optim/bridge_gyroide_1U_acoplada`,
  `optim/bridge_gyroide_1U_verif_off` (están en `.gitignore`).

## Limitación

El FEM es lineal y cuasi-estático. F_eq ordena los diseños, pero no predice los g del impacto.
Además, los desplazamientos de beams (PyNite, modelo de marcos) y de gyroide (SfePy, malla
hexaédrica) no son comparables entre sí. La única comparación robusta entre rutas es la masa.
