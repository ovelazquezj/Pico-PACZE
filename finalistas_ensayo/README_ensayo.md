# Paquete de impresión y ensayo — finalistas 1U (una por ruta)

Dos piezas para **imprimir y ensayar físicamente** (Nivel 2). Cada una es la **rodilla**
(mejor balance masa-rigidez) de su frente de Pareto 1U. El objetivo del ensayo es medir lo
que los proxies lineales **no pueden** predecir: la desaceleración real (g) del CubeSat y
si la zona colapsa de forma controlada.

> **Nota — finalistas en transición (2026-12-20).** El gyroide ya es la **rodilla del frente
> con masa acoplada** (`resultados_1U_masa_acoplada/gyroide/`): la carga de impacto usa
> CubeSat + carcasa, la rodilla se elige por **distancia a la utopía** normalizada y la masa
> oficial es la del **volumen de la malla del STL**. El beams **sigue siendo la rodilla de
> v1.0.0** (487 g, sin acoplamiento): la rodilla por utopía del frente acoplado de beams
> (204 g, 2966 mm de desplazamiento proxy) es casi tan flexible como el diseño más ligero y
> queda pendiente de que el autor confirme el criterio para beams. Historia del gyroide:
> 2691 g (pre-fix, inválido) → 789 g (frente corregido de v1.0.0) → 934 g (frente acoplado).

## Contenido

| Carpeta | Pieza | STL |
|---|---|---|
| `beams_rodilla/` | Lattice de beams, rodilla | `beams_rodilla_487g.stl` (84.8 MB) |
| `gyroide_rodilla/` | Gyroide TPMS, rodilla | `gyroide_rodilla_934g.stl` (104.3 MB) |

Cada carpeta incluye `params.json` (genotipo exacto, reproducible con el generador) y
`geometry_report.json` (volumen exacto PicoGK).

## Especificaciones de las piezas

| | Beams rodilla | Gyroide rodilla |
|---|---|---|
| Masa (volumen × densidad TPU 1210 kg/m³) | **487 g** | **934 g** (volumen de la malla del STL; ver nota abajo) |
| Cavidad (CubeSat + 2.5 mm/cara) | 105×105×118.5 mm | 105×105×118.5 mm |
| Espesor de banda (GrosorProtector) | 12.27 mm | 10.10 mm |
| Geometría | viga Ø ext **3.95 mm** → int 5.23 mm; celda 10.96 mm; ortogonal | pared ext **2.09 mm** → int 5.02 mm; celda gyroide 7.63 mm |
| Resolución voxel del STL | 0.658 mm | 0.69 mm |
| Desplazamiento proxy (peor caso) | 266 mm (PyNite frame, carga sin acoplar) | 16.6 mm (SfePy hex, carga acoplada F_eq = 7016 N) |

> **Nota de masa del gyroide.** La masa oficial es la del volumen de la malla del STL
> (771 913 mm³ × 1210 kg/m³ = **934 g**, voxel 0.69 mm). Las otras cifras del mismo genotipo:
> 953 g es la estimación del bucle de optimización (voxel 0.60 mm) y 975 g la del
> `geometry_report.json` (ocupación `bIsInside` a 2 mm). Para el ensayo, pesa además la pieza
> impresa. El generador nombró el STL `final_02_rodilla.stl`; se renombró y las rutas del
> `geometry_report.json` son relativas al repositorio.

> Recordatorio: los desplazamientos proxy **NO son comparables entre rutas** ni predicen
> el impacto real (ver `comparacion/CONCLUSIONES.md`). La masa **sí** es comparable: con
> la rodilla gyroide acoplada (934 g), el beams de v1.0.0 (487 g) pesa ~1.9× menos. (La cifra
> "~5.5× menos" de la primera versión era un artefacto del bug del gyroide.)

## Imprimibilidad

Ambas piezas **pasan la verificación** de extrusión (rasgo más fino ≫ boquilla 0.4 mm):
viga Ø3.95 mm y pared 2.09 mm. Notas prácticas:

- **STL pesados (85 y 104 MB):** el slicer puede tardar en cargar/seccionar. Usa una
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
   **Con masa acoplada** (lo que cae es CubeSat + carcasa), la velocidad terminal con el mismo
   paracaídas sube: v = 6.01·√(m_total/1.33). Gyroide de 934 g → m_total 2.26 kg, **v ≈ 7.8 m/s,
   h ≈ 3.1 m**; beams de 487 g → 1.82 kg, **v ≈ 7.0 m/s, h ≈ 2.5 m**. Definir antes del ensayo si
   se compara a la misma altura (misma v) o a la v propia de cada pieza.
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
