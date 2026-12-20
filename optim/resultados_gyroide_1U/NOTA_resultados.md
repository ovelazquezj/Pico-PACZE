# Nota sobre las carpetas de resultados (gyroide 1U)

Fecha: 2026-12-19. Nota agregada; no se renombró, movió ni borró ningún archivo.

## Qué carpetas son válidas

El frente vigente es el de `frente_pareto_gyroide_1U.csv` y `meta_gyroide_1U.json`
(corrida con las dos correcciones: nivel-set y volumen por ocupación `bIsInside`;
12 soluciones, 598–1500 g). Sus finalistas son:

| Carpeta | Estado |
|---|---|
| `stl_01_mas_ligero_598g_30.771mm/` | **Válida** (frente corregido) |
| `stl_02_rodilla_821g_5.819mm/` | **Válida** (frente corregido) |
| `stl_03_mas_rigido_1500g_1.582mm/` | **Válida** (frente corregido) |
| `stl_01_mas_ligero_599g_53580618302434.086mm/` | **No válida**: corrida anterior y desplazamiento sin sentido físico |
| `stl_02_rodilla_2515g_5.224mm/` | **No válida**: corrida anterior (masa inflada) |
| `stl_03_mas_rigido_3050g_1.571mm/` | **No válida**: corrida anterior (masa inflada) |

Los tres finalistas válidos tienen `"volumen_metodo": "bIsInside_ocupacion_2mm"` en su
`geometry_report`; los tres no válidos no tienen ese campo.

## De qué corrida vienen las tres carpetas no válidas

Las tres salieron de la corrida intermedia del 2026-06-23. Esa corrida ya tenía corregido
el nivel-set (fix 1), pero todavía medía el volumen con `CalculateProperties` (antes del
fix 2). Evidencia:

- `meta_gyroide_1U.json` → `fix2_aplicado.frente_fix1_reemplazado`: 9 soluciones,
  rango de masa **[599, 3050] g**, rodilla de 2515 g y 5.224 mm. Las tres carpetas
  coinciden con ese frente: 599 g (la más ligera), 2515 g (rodilla) y 3050 g (la más rígida).
- No tienen el campo `volumen_metodo`, así que se generaron con el método anterior.
- El STL de la 599 g data de 2026-06-23 17:58; el de la 598 g, de 19:47 (después del fix 2).
- En git, las seis carpetas entraron juntas en el commit `bc72a69` (2026-06-24); el
  commit `bf41a1f` solo cambió las rutas a relativas. Git no separa las corridas; la
  separación la dan los puntos anteriores.

## Causa del desplazamiento absurdo de la carpeta de 599 g (confirmada)

El valor de 5.36e13 mm no es una deformación: es la solución de un sistema de rigidez
casi singular. La malla hexaédrica que recibe SfePy forma un **mecanismo**.

1. **Malla fragmentada.** `volume_grid` marca una celda de 5.5 mm como ocupada si su
   **centro** cae dentro del sólido (`MuestrearVolumeGrid`, `src/ProtectorGenerador.cs`).
   Con paredes delgadas (espInt = 3.03 mm) y celda gyroide de 12.4 mm, el muestreo deja
   celdas que solo se tocan por una arista o un vértice. Análisis de conectividad del
   `volume_grid` de cada carpeta:

   | Carpeta | Celdas | Componentes unidas por cara | Celdas en el componente mayor | Celdas sin vecino de cara |
   |---|---|---|---|---|
   | 599 g (no válida) | 2607 | **397** | **13.7 %** | 61 |
   | 598 g | 3186 | 28 | 99.0 % | 25 |
   | 821 g | 4217 | 23 | 98.9 % | 2 |
   | 1500 g | 7637 | 8 | 99.8 % | 4 |

   Por nodo, todas las mallas forman un solo componente, y en todas las orientaciones el
   apoyo toca todos los componentes. No hay cuerpos libres sueltos: el problema son
   bloques unidos solo por nodos o aristas, que actúan como **articulaciones**. Eso
   produce modos casi rígidos y una matriz casi singular. `ScipyDirect` no falla: devuelve
   desplazamientos de 1e12–1e13 mm.

2. **Reproducción.** Con el evaluador actual (`optim/evaluator_gyroide.py`, entorno
   `protector-opt`, F_eq con D_p = 1.10 m) sobre los `volume_grid` guardados:
   - 599 g: las **seis** orientaciones dan entre 3.9e11 y 2.9e13 mm (la peor es −Y,
     2.9e13 mm).
   - 598 g: entre 7.2 y 42.8 mm (la peor es +X).

   El valor no coincide exactamente con 5.36e13 porque la malla del STL final se generó
   con voxel 0.82 mm, y la de la evaluación en el NSGA-II con voxel 0.6 mm. El orden de
   magnitud y el mecanismo sí se reproducen.

3. **Por qué entró al frente.** El NSGA-II minimiza masa y desplazamiento. El diseño más
   ligero no lo domina ningún otro, por grande que sea su desplazamiento. No hay filtro de
   validez, así que quedó como extremo «más ligero» del frente, y
   `exportar_finalistas` (`optim/run_gyroide_1U.py`) puso ese valor en el nombre de la
   carpeta.

## Advertencia sobre el código actual (no corregido)

El fix 2 no resolvió el problema de raíz; fue suerte que el frente vigente no tenga un
diseño así. La sonda de la corrida vigente (`meta_gyroide_1U.json` → `sonda_data`) también
dio `desp_peor_mm` = 1.18e13 mm, y la corrida siguió sin avisar. Faltan:

- en `fea_sfepy.resolver_hex` o `evaluator_gyroide`, comprobar que la malla esté conectada
  por caras, o descartar resultados con un desplazamiento mayor a un umbral físico
  (p. ej. > 1e3 mm), como ya hace `comparacion/rigidez_limpia.py` con 1e4 mm;
- en `run_gyroide_1U._evaluate`, penalizar esos casos con `_BIG` o como restricción violada,
  en vez de aceptarlos como objetivo.
