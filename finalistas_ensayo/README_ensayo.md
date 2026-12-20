# Paquete de impresión y ensayo — finalistas 1U (una por ruta)

Dos piezas para **imprimir y ensayar físicamente** (Nivel 2). Cada una es la **rodilla**
(mejor balance masa-rigidez) de su frente de Pareto 1U. El objetivo del ensayo es medir lo
que los proxies lineales **no pueden** predecir: la desaceleración real (g) del CubeSat y
si la zona colapsa de forma controlada.

> **Nota — finalista gyroide regenerado (2026-12-19).** La versión anterior de `gyroide_rodilla/`
> (2691 g, 4.81 mm) venía del frente gyroide calculado antes de corregir los dos bugs del
> gyroide (ver `comparacion/CONCLUSIONES.md` §1). Se reemplazó por la rodilla del frente
> **corregido** (`optim/resultados_gyroide_1U/stl_02_rodilla_821g_5.819mm/`), regenerada con
> el código actual. La pieza `beams_rodilla/` no está afectada.

## Contenido

| Carpeta | Pieza | STL |
|---|---|---|
| `beams_rodilla/` | Lattice de beams, rodilla | `beams_rodilla_487g.stl` (84.8 MB) |
| `gyroide_rodilla/` | Gyroide TPMS, rodilla | `gyroide_rodilla_789g.stl` (110.7 MB) |

Cada carpeta incluye `params.json` (genotipo exacto, reproducible con el generador) y
`geometry_report.json` (volumen exacto PicoGK).

## Especificaciones de las piezas

| | Beams rodilla | Gyroide rodilla |
|---|---|---|
| Masa (volumen × densidad TPU 1210 kg/m³) | **487 g** | **789 g** (volumen de la malla del STL; ver nota abajo) |
| Cavidad (CubeSat + 2.5 mm/cara) | 105×105×118.5 mm | 105×105×118.5 mm |
| Espesor de banda (GrosorProtector) | 12.27 mm | 10.10 mm |
| Geometría | viga Ø ext **3.95 mm** → int 5.23 mm; celda 10.96 mm; ortogonal | pared ext **2.13 mm** → int 5.56 mm; celda gyroide 10.41 mm |
| Resolución voxel del STL | 0.658 mm | 0.71 mm |
| Desplazamiento proxy (peor caso) | 266 mm (PyNite frame) | 5.82 mm (SfePy hex, frente corregido) |

> **Nota de masa del gyroide.** La masa oficial es la del volumen de la malla del STL
> (651 712 mm³ × 1210 kg/m³ = **789 g**, voxel 0.71 mm). Las otras cifras del mismo genotipo:
> 821 g es la estimación del bucle de optimización (voxel 0.60 mm) y 755 g la del
> `geometry_report.json` (ocupación `bIsInside` a 2 mm). Para el ensayo, pesa además la pieza
> impresa.
>
> Nota: el generador nombró el STL `final_02_rodilla.stl`; se renombró a
> `gyroide_rodilla_789g.stl` y las rutas de `gyroide_rodilla/geometry_report.json` se
> pasaron a rutas relativas al repositorio.

> Recordatorio: los desplazamientos proxy **NO son comparables entre rutas** ni predicen
> el impacto real (ver `comparacion/CONCLUSIONES.md`). La masa **sí** es comparable: con
> la rodilla gyroide corregida (789 g), el beams (487 g) pesa ~1.6× menos. (La cifra
> "~5.5× menos" de la primera versión era un artefacto del bug del gyroide.)

## Imprimibilidad

Ambas piezas **pasan la verificación** de extrusión (rasgo más fino ≫ boquilla 0.4 mm):
viga Ø3.95 mm y pared 2.13 mm. Notas prácticas:

- **STL pesados (85 y 111 MB):** el slicer puede tardar en cargar/seccionar. Usa una
  máquina con RAM suficiente; considera "simplify/repair" solo si el slicer lo pide (la
  malla ya es manifold por construcción OpenVDB, no requiere reparación).
- **Material:** TPU ~95A (las propiedades del evaluador son de referencia "a calibrar";
  para el ensayo usa la ficha del filamento real que imprimas).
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
> `resultados_beams_1U/` y `optim/resultados_gyroide_1U/` por si se quiere ensayar el
> extremo rígido en vez de la rodilla.
