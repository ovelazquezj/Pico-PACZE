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

1. **Filtro de validez gyroide** (`optim/evaluator_gyroide.py`). Un individuo se marca NO válido y se
   penaliza como restricción violada (G3 = 1, F = 1e9) en cualquiera de estos casos:
   - el desplazamiento es mayor de 1e3 mm;
   - el componente principal conexo por caras de la malla de volumen tiene menos del 95 % de las celdas.

   En la corrida acoplada se descartaron 11 de 60 individuos. Nueve tenían desplazamientos de 1e13 a
   1e21 mm, y uno de ellos (1e21 mm) tenía la malla conexa por caras al 100 %: el umbral de
   desplazamiento atrapa casos que la conectividad no ve. Hay dos casos frontera: `g000_i001`
   (771 g, 27 mm) y `g001_i008` (1198 g, 7 mm) tienen desplazamientos plausibles, pero los descartó
   el 94.8 % de conectividad. El umbral del 95 % es estricto. En beams el umbral existe solo como
   opción (`--umbral-desp-mm`) y aquí **no** se activó, para no mezclar dos cambios contra v1.0.0.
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
| tiempo NSGA-II | 18 543 s (5.2 h) | 11 145 s (3.1 h) |

Los tiempos de ciclo fueron de 3 a 25 veces los de v1.0.0 (sonda beams: 322 s; v1.0.0: 13 s),
porque la máquina estaba cargada con otros trabajos. Los resultados no dependen del tiempo.

## Resultados frente a v1.0.0

| | beams v1.0.0 | beams acoplada | gyroide v1.0.0 | gyroide acoplada |
|---|---|---|---|---|
| soluciones | 16 | 16 | 12 | 7 |
| masa (g) | 160–836 | 161–1174 | 598–1500 | 513–1419 |
| desplazamiento (mm) | 19.5–33 895 | 54.8–48 322 | 1.58–30.8 | 6.79–42.2 |
| F_eq (N) | 1504–2644 | 2950–9282 | 1515–2817 | 5744–7016 |
| m_total (kg) | 1.33 | 1.52–3.10 (masa analítica) | 1.33 | 1.84–2.75 |

- **Carga:** para cada diseño, F_eq se multiplica por (m_total/1.33)²: de 1.3 a 5.4 en beams (con la
  masa analítica) y de 1.9 a 4.3 en gyroide. En consecuencia, los
  desplazamientos suben en todo el frente. El más rígido pasa de 19.5 a 54.8 mm (beams) y de 1.58 a
  6.79 mm (gyroide).
- **Forma del frente:** el acoplamiento penaliza más a los diseños pesados, porque F_eq ∝ m_total².
  Si se re-escala el frente de v1.0.0 a posteriori (desp × (m_total/1.33)²; es exacto en un FEM lineal
  para gyroide, y en beams es aproximado porque usa la masa exacta y no la analítica),
  cambia poco el orden: en beams un punto (582 g) pasa a estar dominado, y en gyroide dos
  (636 y 704 g). Ver `comparacion_v1_vs_acoplada.png` / `.json`.
- **Re-optimizado contra v1.0.0 re-escalado.** Ningún frente domina al otro en todo el rango.
  - **Gyroide:** el frente acoplado es mejor en los extremos: más ligero (513 g) y más rígido
    (1419 g, 6.8 mm, contra 1500 g y 7.2 mm). Entre 820 y 1360 g, en cambio, los diseños de v1.0.0
    re-escalados (unos 14 mm) superan al frente acoplado (16–11 mm). Eso indica una convergencia
    incompleta con pop = 12 / gen = 5 (además, el filtro cambia la trayectoria), no un efecto físico.
  - **Beams:** el frente acoplado gana entre 560 y 800 g (unos 90–67 mm, contra 200–360 mm) y pierde
    entre 250 y 500 g. Parte de la desventaja viene del sesgo de la masa analítica descrito arriba.
- **Desplazamientos > 1e3 mm en beams:** 6 de los 16 puntos del frente acoplado (5 en v1.0.0). Son
  lattices ortogonales ligeras, dominadas por flexión. Con el umbral del gyroide quedarían fuera.

## Finalistas (masa oficial = volumen de la malla STL × 1.21 g/cm³)

| ruta | finalista | masa del frente (g) | **masa STL (g)** | desp. (mm) | F_eq (N) | carpeta |
|---|---|---|---|---|---|---|
| gyroide | más ligero | 513.4 | **563.9** | 42.21 | 5744 | `gyroide/stl_01_mas_ligero_513g_42.206mm/` |
| gyroide | **rodilla** | 953.5 | **934.0** | 16.60 | 7016 | `gyroide/stl_02_rodilla_953g_16.603mm/` |
| gyroide | más rígido | 1419.0 | **1378.0** | 6.79 | 6744 | `gyroide/stl_03_mas_rigido_1419g_6.788mm/` |
| beams | más ligero | 160.9 | **158.6** | 48 322 | 3131 | `beams/stl_01_mas_ligero_161g_48321.563mm/` |
| beams | **rodilla** | 206.5 | **203.9** | 2966 | 3349 | `beams/stl_02_rodilla_207g_2965.741mm/` |
| beams | más rígido | 1173.8 | **1162.0** | 54.75 | 9282 | `beams/stl_03_mas_rigido_1174g_54.754mm/` |

- Rodilla gyroide: espExt 2.0949, espInt 5.0156, celda 7.6276, grosor 10.0985 mm. Volumen STL
  771 913 mm³.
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
- La masa STL de gyroide difiere de la masa `bIsInside` (rejilla de 2 mm) entre −3 % y +10 %. La de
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
- **Frente gyroide completo** con el flag apagado y el filtro activo (pop 12, gen 5, seed 1,
  `gyroide_filtro/`): **NO es igual al de v1.0.0.** Da 10 soluciones de 551 a 1493 g, contra 12 de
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
- La sonda gyroide (individuo fijo de referencia) no es válida (malla al 91.9 %, 3e13 mm). Solo se
  usa para medir el costo.
- Puentes intermedios: `optim/bridge_beams_1U_acoplada*`, `optim/bridge_gyroide_1U_acoplada`,
  `optim/bridge_gyroide_1U_verif_off` (están en `.gitignore`).

## Limitación

El FEM es lineal y cuasi-estático. F_eq ordena los diseños, pero no predice los g del impacto.
Además, los desplazamientos de beams (PyNite, modelo de marcos) y de gyroide (SfePy, malla
hexaédrica) no son comparables entre sí. La única comparación robusta entre rutas es la masa.
