# Bitácora — Pico-PACZE

## 2026-12-19 (noche) — Revisión de pendientes técnicos (sin commit)

Cambios hechos con aprobación del autor. Nada tiene commit; v1.0.0 y su DOI no cambian.

### Hecho
- **RFC-001 rev2 §3.1:** se agregó una nota de errata y se conservó el texto original. Con D_p = 0.97 m la fórmula da v = 6.82 m/s y Ec = 30.9 J; los casos 1U usan D_p = 1.10 m (6.01 m/s, 24.0 J).
- **Finalista gyroide** (`finalistas_ensayo/gyroide_rodilla/`): regenerado con el código corregido. **Masa oficial = volumen de la malla del STL** (decisión del autor): 789 g. Las otras mediciones de la misma pieza son 821 g (bucle, voxel 0.6) y 755 g (geometry_report, ocupación a 2 mm).
- **824 g contra 821 g:** las dos cifras eran correctas. Eran puntos vecinos del frente: los scripts tomaban el punto central y `comparacion/` el más cercano a la utopía. **Criterio adoptado: distancia a la utopía** (decisión del autor).
- **Carpeta gyroide de 599 g con desplazamiento de 5.4e13 mm:** era un mecanismo (malla de volumen unida solo por aristas o vértices) y SfePy no falla en ese caso. Documentada en `optim/resultados_gyroide_1U/NOTA_resultados.md`, junto con las carpetas anteriores a la corrección (2515 g y 3050 g).
- **`comparacion/rigidez_limpia`:** se volvió a correr y dio cifras idénticas (ya eran posteriores a la corrección). Se corrigió la nota de CONCLUSIONES que decía lo contrario. Se borraron las carpetas viejas de `comparacion/rigidez_work/` (gyroide de antes de la corrección y beams55).
- Se quitó la mención a SatLink de la fase 3: no tiene relación con este proyecto.

### En curso (agente)
- **Acoplamiento masa→carga** (decisión del autor: implementarlo y volver a correr): la carga usa CubeSat + carcasa, como opción apagada por defecto. Incluye:
  - **filtro de validez** para los mecanismos (desplazamiento mayor a 1e3 mm o malla no conexa ⇒ diseño inválido);
  - **rodilla por distancia a la utopía** (`optim/seleccion_frente.py`).

  Las dos optimizaciones 1U se vuelven a correr con salida en `resultados_1U_masa_acoplada/`.
- **Finalistas para las pruebas de caída:** salen de los frentes con masa acoplada (rodilla por utopía, masa por malla del STL) y reemplazarán a los de `finalistas_ensayo/`.

### Pendiente
- **TPU:** se mantienen los valores de referencia hasta elegir el filamento; entonces se toman E y ρ de su ficha y se recalculan las masas y los desplazamientos (decisión del autor).
- Commit de todos estos cambios y decidir si salen como nueva versión (v1.1.0).
- Fase 3 (abajo), sin cambios.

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
