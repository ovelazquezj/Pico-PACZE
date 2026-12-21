# Paquete de impresión y ensayo — finalistas 1U (una por ruta)

Dos piezas para **imprimir y ensayar físicamente** (Nivel 2). Cada una es la **rodilla**
(mejor balance masa-rigidez) de su frente de Pareto 1U. El objetivo del ensayo es medir lo
que los proxies lineales **no pueden** predecir: la desaceleración real (g) del CubeSat y
si la zona colapsa de forma controlada.

> **Nota — finalistas del frente con masa acoplada (2026-12-20).** Las dos piezas son la
> **rodilla de su frente con masa acoplada** (`resultados_1U_masa_acoplada/`): la carga de
> impacto usa CubeSat + carcasa, la rodilla es el punto más cercano a la **utopía**
> normalizada y la masa oficial es la del **volumen de la malla del STL**. En beams, el
> desplazamiento se normaliza en **log10** porque abarca tres órdenes de magnitud; con la
> escala lineal la rodilla caía en un diseño de 204 g y 2966 mm, casi tan blando como el más
> ligero. Historia: gyroide 2691 g (pre-fix, inválido) → 789 g (v1.0.0 corregido) → 934 g →
> 777 g (re-corrida con el filtro de validez solo por desplazamiento, 2026-12-20) → 784 g
> (densidad del TPU elegido, 2026-12-21); beams 487 g (v1.0.0, sin acoplar) → 550 g → 555 g.
>
> **Material elegido (decisión del autor, 2026-12-21): Bambu Lab TPU 95A HF**, impreso en una
> **Bambu Lab A1 mini**. Ficha V1.0: densidad 1.22 g/cm³ (ISO 1183); E = 9.8 MPa en X-Y y 7.4 MPa
> en Z (ISO 527). El evaluador usa E = 9.8 MPa (antes 45 MPa de referencia bibliográfica) y
> 1220 kg/m³ (antes 1210). Lista de compra en `BOM_impresion.md`.

## Contenido

| Carpeta | Pieza | STL |
|---|---|---|
| `beams_rodilla/` | Lattice de beams, rodilla | `beams_rodilla_555g.stl` (124.8 MB) |
| `gyroide_rodilla/` | Gyroide TPMS, rodilla | `gyroide_rodilla_784g.stl` (73.5 MB) |

Cada carpeta incluye `params.json` (genotipo exacto, reproducible con el generador) y
`geometry_report.json` (volumen exacto PicoGK).

## Especificaciones de las piezas

| | Beams rodilla | Gyroide rodilla |
|---|---|---|
| Masa (volumen × densidad TPU 1220 kg/m³) | **555 g** (volumen de la malla del STL) | **784 g** (volumen de la malla del STL; ver nota abajo) |
| Cavidad (CubeSat + 2.5 mm/cara) | 105×105×118.5 mm | 105×105×118.5 mm |
| Espesor de banda (GrosorProtector) | 14.09 mm | 8.93 mm |
| Geometría | viga Ø ext **3.68 mm** → int 4.89 mm; celda 11.06 mm; ortogonal | pared ext **2.15 mm** → int 7.85 mm; celda gyroide 10.13 mm |
| Resolución voxel del STL | 0.612 mm | 0.71 mm |
| Desplazamiento proxy (peor caso) | 418 mm (PyNite frame, carga acoplada F_eq = 4009 N; con E de referencia: 90.6 mm) | 159 mm (SfePy hex, carga acoplada F_eq = 6330 N; con E de referencia: 34.2 mm) |

> **Nota de masa del gyroide.** La masa oficial es la del volumen de la malla del STL
> (642 283 mm³ × 1220 kg/m³ = **784 g**, voxel 0.71 mm). Las otras cifras del mismo genotipo:
> 703 g es la estimación del bucle de optimización y 739 g la del `geometry_report.json`
> (ocupación `bIsInside` a 2 mm, 610 704 mm³). Para el ensayo, pesa además la pieza
> impresa. El generador nombró el STL `final_02_rodilla.stl`; se renombró y las rutas del
> `geometry_report.json` son relativas al repositorio.
>
> **Masa del beams:** 454 655 mm³ de malla × 1220 kg/m³ = **555 g**; el bucle y el
> `geometry_report.json` dan 561 g (volumen exacto PicoGK, 463 647 mm³).

> **Con el E real, el desplazamiento proxy supera el espesor de la banda** (159 mm contra 8.9 mm en
> el gyroide; 418 mm contra 14.1 mm en el beams). El modelo lineal no tiene contacto ni colapso:
> en la realidad la banda se aplasta por completo antes. Estas cifras solo sirven para ordenar
> diseños; si la pieza llega a tope o no, lo dice el ensayo de caída.

> Recordatorio: los desplazamientos proxy **NO son comparables entre rutas** ni predicen
> el impacto real (ver `comparacion/CONCLUSIONES.md`). La masa **sí** es comparable: con
> las rodillas acopladas, el beams (555 g) pesa ~1.4× menos que el gyroide (784 g). (La cifra
> "~5.5× menos" de la primera versión era un artefacto del bug del gyroide.)

## Imprimibilidad

- **STL gyroide limpiado (2026-12-21):** se le quitaron 209 islas con
  `python optim/limpiar_stl.py entrada.stl salida.stl` (208 burbujas cerradas de un vóxel dentro del
  material y un cubito suelto de 0.7 mm en una esquina). Quedan 2 componentes, la piel exterior y la
  de la cavidad; el volumen no cambia (642 284 mm³). Si se regenera el STL con `params.json`, hay que
  volver a limpiarlo. La piel exterior conserva 166 aristas no-manifold en las esquinas del recorte
  contra la caja: revisar en Bambu Studio si avisa o las repara. El STL de beams no tiene islas.

Ambas piezas **pasan la verificación** de extrusión (rasgo más fino ≫ boquilla 0.4 mm):
viga Ø3.68 mm y pared 2.15 mm. Notas prácticas:

- **STL pesados (125 y 74 MB):** el slicer puede tardar en cargar/seccionar. Usa una
  máquina con RAM suficiente; considera "simplify/repair" solo si el slicer lo pide (la
  malla ya es manifold por construcción OpenVDB, no requiere reparación).
- **Material:** Bambu Lab TPU 95A HF (secar a 70 °C 8 h antes de imprimir; ficha V1.0;
  el evaluador usa su densidad y su módulo).
- **Ajustes de partida (afinar en el slicer; ver `documents/Runbook_entorno_Windows11_PicoGK.md`):**
  extrusor directo preferible, velocidad baja (~15–25 mm/s), retracción mínima, cama
  ~50–60 °C, boquilla según filamento (~220–235 °C), **sin relleno extra** (la lattice/
  gyroide ES la estructura: imprime el STL como sólido, no añadas infill del slicer).
- **Orientación y soportes:** orienta para minimizar voladizos; el gyroide es
  auto-soportante en buena medida; la lattice ortogonal puede necesitar soporte mínimo en
  vigas horizontales. Adherencia de cama cuidada (TPU).

## Protocolo de ensayo Nivel 2 (lo que cierra el proyecto)

El proxy ORDENA; el ensayo MIDE. Plan mínimo reproducible:

1. **Montaje:** dentro de cada protector, una maqueta de CubeSat 1U de **1.33 kg** con un
   **acelerómetro / datalogger** (registro de g a alta tasa). Respeta la holgura de 2.5 mm
   con una interfaz de amortiguación (espuma/elastómero) si se va a usar en vuelo.
2. **Velocidad objetivo de impacto: ~6.0 m/s** (el caso de diseño). En caída libre eso es
   una **altura de suelta h = v²/2g ≈ 1.84 m** sobre **concreto** (peor caso). Alternativa
   fiel: descenso real con el paracaídas D_p≈1.10 m.
   **Con masa acoplada** (lo que cae es CubeSat + carcasa), la velocidad terminal con el mismo
   paracaídas sube: v = 6.01·√(m_total/1.33). Gyroide de 784 g → m_total 2.11 kg, **v ≈ 7.6 m/s,
   h ≈ 2.9 m**; beams de 555 g → 1.89 kg, **v ≈ 7.2 m/s, h ≈ 2.6 m**. **Se hacen dos series** (decisión del autor, 2026-12-20):
   - **Serie A, misma altura:** las dos piezas desde **1.84 m** (6.0 m/s, caso de diseño), para
     comparar las rutas en igualdad de condiciones.
   - **Serie B, velocidad propia:** gyroide desde **~2.9 m** y beams desde **~2.6 m**, para
     probar cada pieza en su escenario real de descenso con masa acoplada.
3. **Mediciones:** g pico del CubeSat, en **varias orientaciones** (las 6 caras + una
   esquina) y **varias repeticiones** por orientación (dispersión).
4. **Observa lo que el proxy no ve:** ¿colapsa la zona externa de forma controlada?
   ¿se daña el CubeSat? ¿la pieza es reutilizable o de un solo impacto? ¿absorbe energía
   (histéresis del TPU) o rebota?
5. **Compara rutas:** g pico beams vs gyroide a igualdad de altura/orientación, y **g por
   gramo de protector** (la masa extra del gyroide debe justificarse con menos g).
6. **Contrasta con el proxy:** ¿el ranking lineal coincide con el orden de g reales? Es
   esperable que **diverja** (el proxy no modela colapso dinámico) — documentar la
   divergencia es un resultado válido del proyecto.

**Seguridad/repetibilidad:** superficie y altura fijas, suelta sin rotación inicial,
mismo lote de filamento y perfil de impresión para ambas piezas.

> Las otras posiciones del frente (más ligero / más rígido) están exportadas en
> `resultados_1U_masa_acoplada/` (frentes acoplados) y, para v1.0.0, en
> `resultados_beams_1U/` y `optim/resultados_gyroide_1U/` por si se quiere ensayar el
> extremo rígido en vez de la rodilla.
