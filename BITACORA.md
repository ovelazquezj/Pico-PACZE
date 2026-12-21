# Bitácora — Pico-PACZE

## 2026-12-19 y 20 — Revisión de pendientes técnicos

Cambios hechos con aprobación del autor, con commit y push a main. No hay release: v1.0.0 y su DOI no cambian.

### Hecho
- **RFC-001 rev2 §3.1:** se agregó una nota de errata y se conservó el texto original. Con D_p = 0.97 m la fórmula da v = 6.82 m/s y Ec = 30.9 J; los casos 1U usan D_p = 1.10 m (6.01 m/s, 24.0 J).
- **Finalista gyroide** (`finalistas_ensayo/gyroide_rodilla/`): regenerado con el código corregido. **Masa oficial = volumen de la malla del STL** (decisión del autor): 789 g. Las otras mediciones de la misma pieza son 821 g (bucle, voxel 0.6) y 755 g (geometry_report, ocupación a 2 mm).
- **824 g contra 821 g:** las dos cifras eran correctas. Eran puntos vecinos del frente: los scripts tomaban el punto central y `comparacion/` el más cercano a la utopía. **Criterio adoptado: distancia a la utopía** (decisión del autor).
- **Carpeta gyroide de 599 g con desplazamiento de 5.4e13 mm:** era un mecanismo (malla de volumen unida solo por aristas o vértices) y SfePy no falla en ese caso. Documentada en `optim/resultados_gyroide_1U/NOTA_resultados.md`, junto con las carpetas anteriores a la corrección (2515 g y 3050 g).
- **`comparacion/rigidez_limpia`:** se volvió a correr y dio cifras idénticas (ya eran posteriores a la corrección). Se corrigió la nota de CONCLUSIONES que decía lo contrario. Se borraron las carpetas viejas de `comparacion/rigidez_work/` (gyroide de antes de la corrección y beams55).
- Se quitó la mención a SatLink de la fase 3: no tiene relación con este proyecto.

### Acoplamiento masa→carga (terminado el 2026-12-20)
- **Código** (`optim/`): parámetro `masa_protector_kg` en `impact_load.py` (default 0); flag `--acoplar-masa` en `run_beams_1U.py` y `run_gyroide_1U.py`, con m_total = CubeSat + carcasa en v y en Ec (F_eq ∝ m_total²). Se agregaron:
  - el **filtro de validez** del gyroide (`evaluator_gyroide.py`): al principio, desplazamiento mayor a 1e3 mm o malla conexa por caras por debajo del 95 % ⇒ inválido, con una restricción de penalización (después quedó solo el desplazamiento, ver abajo);
  - la **rodilla por distancia a la utopía** (`optim/seleccion_frente.py`).
- **Verificación con el flag apagado:** F_eq y el frente beams son bit-idénticos a v1.0.0. El frente gyroide **no** lo es (10 soluciones de 551 a 1493 g, contra 12 de 598 a 1500 g): el filtro descarta 2 individuos de la generación 0 de v1.0.0 y la trayectoria cambia. Uno tenía 94.8 % de conectividad y un desplazamiento razonable (27 mm), así que el umbral del 95 % es estricto.
- **Resultados** en `resultados_1U_masa_acoplada/`, con mismos pop/gen/seed/dominio/voxel y D_p = 1.10 m:

  | | beams v1.0.0 → acoplada | gyroide v1.0.0 → acoplada |
  |---|---|---|
  | masa (g) | 160–836 → 161–1174 | 598–1500 → 513–1419 (7 soluciones; 11 de 60 inválidos) |
  | F_eq (N) | 1504–2644 → 2950–9282 | 1515–2817 → 5744–7016 |

  La carga sube de 1.3 a 5.4 veces y el orden del frente casi no cambia: re-escalando v1.0.0, solo quedan dominados 1 punto de beams y 2 de gyroide. En beams, la carga usa la masa analítica (de 1.2 a 1.5 veces la exacta), un sesgo conservador.
- **Finalistas de ensayo:** el gyroide pasa a ser la rodilla acoplada, **934 g** (después 777 g, ver la re-corrida abajo) (masa de malla del STL), con 16.6 mm de desplazamiento proxy y F_eq = 7016 N. En beams, la rodilla por utopía lineal (204 g, 2966 mm) era casi tan flexible como el más ligero. **Decisión del autor: normalizar el desplazamiento en log10** (`log_f2=True` en `seleccion_frente.py`, solo en beams). El beams pasa a ser el punto de **550 g** de malla (561 g de bucle), con 90.6 mm y F_eq = 3986 N.
- **Con la masa acoplada cambia la velocidad de impacto:** v = 6.01·√(m_total/1.33). Da unos 7.8 m/s (h ≈ 3.1 m) para el gyroide y unos 7.2 m/s (h ≈ 2.6 m) para el beams de 550 g. Se anotó en el protocolo de `finalistas_ensayo/`. **Decisión del autor: dos series de caídas**, una a la misma altura para las dos piezas (1.84 m, 6.0 m/s) y otra a la velocidad propia de cada una (gyroide ~3.1 m, beams ~2.6 m).
- **Gotcha:** dos procesos PicoGK en paralelo se interfieren (escriben el mismo `PicoGK.log`) y provocan cierres de dotnet. Las corridas con PicoGK van de una en una.
- **Re-corrida del gyroide acoplado con el filtro solo por desplazamiento** (decisión del autor: la conectividad por caras queda como diagnóstico). Pop 12, gen 5, seed 1, de 21:08 a 22:54 del 2026-12-20. Frente de 11 soluciones (10 geometrías distintas), 578–1466 g, 7.07–184.5 mm, F_eq 5320–7076 N; 8 de 60 inválidos, todos por desplazamiento (1e13 a 1e14 mm), cinco de ellos con más del 95 % de conectividad. Ahora entran al frente los dos diseños de 94.8 % de conectividad (27 mm).
  - **La rodilla cambió:** 934 g → **777 g de malla** (703 g de bucle, 739 g de geometry_report), 34.2 mm y F_eq = 6294 N; pared 2.15 → 7.85 mm, celda 10.13 mm, banda 8.93 mm, voxel 0.71 mm. Se actualizó `finalistas_ensayo/` (STL `gyroide_rodilla_777g.stl`). Con 2.11 kg de masa total, la serie B del gyroide pasa a **~7.6 m/s, h ≈ 2.9 m**. El beams (550 g) pesa ahora ~1.4× menos que el gyroide.
  - Candidato muy cercano a la rodilla: `g003_i002`, 775 g de bucle, 13.8 mm, F_eq = 5894 N (distancia a la utopía 0.225 contra 0.208).
  - **Comparación (2026-12-21):** el STL de `g003_i002` pesa 808 g de malla; su rigidez depende del voxel (13.8 mm con 0.60 mm, mecanismo de 1.96e13 mm con el voxel de exportación de 0.83 mm). La rodilla da 34.25 y 34.35 mm con las dos mallas. **Decisión del autor: la pieza gyroide de ensayo es la rodilla de 777 g.** Detalle en `resultados_1U_masa_acoplada/README.md`.
  - **Gotcha:** dotnet tuvo cierres nativos intermitentes (0xC0000374) aun con un solo proceso PicoGK. La corrida usó un envoltorio de reintento (solo en el scratchpad, fuera del repo); el generador es determinista, así que repetir la llamada no cambia el resultado.
  - Quedan con el frente gyroide anterior: el análisis de forma y `comparacion_v1_vs_acoplada.png/.json`, y la verificación del frente gyroide con el flag apagado (marcados en `resultados_1U_masa_acoplada/README.md`).

### Material e impresora (2026-12-21)
- **Decisión del autor:** filamento **Bambu Lab TPU 95A HF** (se consigue en México) e impresora **Bambu Lab A1 mini** sin AMS (el AMS no admite TPU). Lista de compra con precios en `finalistas_ensayo/BOM_impresion.md`: unos $8,700 MXN para un juego de piezas, con secador SUNLU S2 (70 °C).
- **Ficha V1.0 del TPU 95A HF:** densidad 1.22 g/cm³ (ISO 1183); E = 9.8 MPa en X-Y y 7.4 MPa en Z (ISO 527). `optim/tpu_material.py` pasa a E = 9.8 MPa (antes 45) y 1220 kg/m³ (antes 1210); ν = 0.48 se conserva porque la ficha no lo da. Con E(Z) los desplazamientos serían 1.32 veces mayores.
- **Recálculo de las piezas de ensayo:** gyroide 784 g, F_eq 6330 N, 159 mm; beams 555 g, F_eq 4009 N, 418 mm. Las alturas de la serie B no cambian (≈2.9 m y ≈2.6 m). Como el modelo es lineal, el desplazamiento escala con F/E; SfePy lo confirmó en el gyroide (158.63 mm evaluado y escalado).
- **Con el E real, los desplazamientos proxy superan con mucho el espesor de la banda** (159 mm contra 8.9 mm; 418 mm contra 14.1 mm): el modelo lineal no tiene contacto ni colapso, así que solo ordena. Si la pieza llega a tope o no, lo dice el ensayo de caída.
- **Frentes:** no se volvieron a correr. E es una escala global exacta; la densidad cambia F_eq menos de un 0.2 % entre puntos del frente, así que el orden no cambia. Las cifras de `resultados_*` quedan con los valores de referencia (E = 45 MPa, 1210 kg/m³).
- **Efecto en el filtro de validez del gyroide:** el umbral de 1e3 mm se fijó con E = 45 MPa. Con E = 9.8 MPa, el más ligero del frente acoplado (184 mm) pasaría a unos 850 mm, cerca del umbral. Los mecanismos siguen en 1e13 mm o más, así que el filtro los separa igual, pero conviene revisar el umbral si se vuelve a correr.

### Equipo de agentes (2026-12-21)
- **Reintento de dotnet en el repo:** `optim/cs_run.py:run_cs` repite hasta 3 veces la llamada a ProtectorApp solo si sale con 0xC0000374 (el generador es determinista). Cubre las 14 llamadas de `optim/` y `comparacion/`; autoprueba con procesos falsos.
- **Umbral del filtro de validez del gyroide: 1e3 → 1e6 mm (decisión del autor).** En 119 evaluaciones, el diseño físico más flexible da 184 mm con E = 45 (847 mm con E = 9.8, medido con SfePy; ~1121 mm con E(Z) = 7.4) y el mecanismo más pequeño 1.7e13 mm. Con 1e3, el más ligero del frente quedaba a 15 % del umbral y el filtro lo habría descartado con E(Z). Los 119 individuos se clasifican igual con 1e3 y con 1e6, así que las corridas publicadas no cambian. Alternativa anotada: el residuo de Newton de SfePy (7e-2 en mecanismos, 1e-12 en físicos), que exigiría cambiar `fea_sfepy.py`.
- **Islas en los STL:** el STL de beams es una sola pieza cerrada. En el gyroide, 208 de las 209 islas son burbujas cerradas de un vóxel dentro del material (−2 mg en total); solo hay un cubito suelto de 0.7 mm en una esquina. La piel exterior tiene 166 aristas no-manifold en las esquinas del recorte contra la caja (`ProtectorGyroide.cs:240`). **Decisión del autor:** limpiar en Python; `optim/limpiar_stl.py` conserva las componentes con |volumen| ≥ 1 % de la mayor. Aplicado a `finalistas_ensayo/gyroide_rodilla/gyroide_rodilla_784g.stl`: 211 → 2 componentes, volumen sin cambio. Falta revisar las aristas no-manifold en Bambu Studio.

### Versión v1.1.0 (2026-12-21, autorizada por el autor)
- Publicada el 2026-12-21 a las 14:22, hora de México (20:22 UTC): <https://github.com/ovelazquezj/Pico-PACZE/releases/tag/v1.1.0>. Tag `v1.1.0` sobre `742d8b1`.
- DOI de esta versión en Zenodo: **10.5281/zenodo.25504077**. El DOI de todas las versiones sigue siendo 10.5281/zenodo.25403772.
- El webhook de GitHub a Zenodo marcó tiempo agotado, pero Zenodo creó el registro 1.1.0 de todos modos.
- Los textos públicos dicen "a commercial TPU 95A data sheet", sin la marca.

### Pendiente
- Fase 3 (abajo), sin cambios.
- Revisar en Bambu Studio las aristas no-manifold del STL gyroide de ensayo.

## 2026-12-19 — Publicación: estado y fase 3 pendiente

### Lo que ya está hecho (fases 1 y 2)

- Repositorio público: <https://github.com/ovelazquezj/Pico-PACZE>, con código bajo Apache 2.0 y documentación bajo CC BY 4.0. Sin patente ni registro en INDAUTOR, por decisión del autor.
- Versión **v1.0.0** publicada el 2026-12-18 a las 21:10, hora de México (03:10 UTC del 19 de diciembre).
  - Zenodo registra la fecha en UTC (2026-12-19); el CHANGELOG usa la fecha local (2026-12-18).
  - **Las dos fechas son correctas y no se cambia nada.**
- DOI de Zenodo, para todas las versiones: **10.5281/zenodo.25403772**. Está en el README y en `CITATION.cff`, y llega solo a ORCID.
- Software Heritage: `swh:1:rev:94b06897d27d7e74d0d8b005dd04ee10c499e6f3`.
- Declaración de uso de IA: `AI_DISCLOSURE.md`.

### Para continuar desde aquí: fase 3 (productos académicos y difusión)

El plan acordado al publicar, aún sin ejecutar. Cada paso necesita la aprobación del autor.

1. **Preprint**, y después el **artículo de método**. Las pruebas de caída físicas lo harían mucho más fuerte: el README reconoce que el colapso no se valida sin un análisis dinámico no lineal o pruebas de caída (RFC-001 rev2 §3.3).
2. **JOSS**, cuando el repositorio cumpla 6 meses de desarrollo público (a partir de junio de 2027) y haya un artículo que use el software.
3. **Artículo de divulgación** y difusión en la comunidad de PicoGK y LEAP 71.
4. **Depósito** del artículo aceptado en el repositorio institucional del TecNM.

### Lecciones del análisis de revistas para PiCARO (2026-12-19), aplicables aquí

Ver la entrada D-68 en `C:\dev\PiCARO\pruebas_terreno\BITACORA.md`.

- **Originalidad primero.** Antes de redactar, definir qué aporta el artículo que no sea conocido. Si no hay un aporte defendible, conviene esperar a tener más datos; en Pico-PACZE, las pruebas de caída.
- **El repositorio ya es público.** Las revistas piden trabajo no publicado ni disponible en línea. El artículo debe ser un texto nuevo que cite el repositorio y el DOI, y declararlo en la carta al editor. Conviene consultar al editor antes de redactar.
- **El orden importa con arXiv.** Hay revistas que solo permiten el preprint después de la aceptación (JART, por ejemplo), y arXiv no retira artículos. Además, la primera vez arXiv exige el aval (*endorsement*) de un autor que ya publique en la categoría, y una versión completa en inglés.
- **Revistas sin costo revisadas:**
  - JART (UNAM, ICAT): solo inglés; Scopus, no JCR. Su temática incluye la instrumentación y los materiales.
  - *Computación y Sistemas* (IPN, CIC): español o inglés; JCR. Rechaza los envíos con similitud mayor al 35 %.
- Las revistas de acceso abierto de Elsevier cobran: *Data in Brief* 1,600 USD y *HardwareX* 980 USD (lista de precios de Elsevier, 2026). Las híbridas, como *Measurement*, no cobran si se publica por la vía de suscripción.
