# Ejemplos — galería de formas del protector

Cada archivo `*.json` de esta carpeta es una **receta reproducible**: el `params.json`
exacto que genera un protector. **No se versionan los STL** (son de 15–26 MB y
regenerables); con un solo comando reconstruyes la malla a partir de la receta.

Todos comparten la misma "envolvente" (caja 60×60×40 mm, grosor 10 mm, vigas
1.5→3.0 mm, paso 8 mm, voxel 0.5 mm, topología `ortogonal`) para que las formas
sean **directamente comparables**: solo cambia `FormaMacro` (y `LadosPrisma` en el prisma).

## Cómo generar cualquiera

Una sola vez, compila el generador (ver `../documents/QUICKSTART_nuevo_objeto.md`):

```powershell
cd ProtectorApp
dotnet build -c Release
```

Desde la raíz del repo, genera el STL de un ejemplo (abre/cierra el viewer una vez):

```powershell
$APP = "ProtectorApp\bin\Release\net9.0\ProtectorApp.dll"
dotnet $APP generate examples\caja.json              salidas_prismas
dotnet $APP generate examples\prisma_6_hexagono.json salidas_prismas
# -> salidas_prismas\<id>.stl  (+ geometry_report_<id>.json + lattice_graph_<id>.json)
```

Genera **todos** de una sola pasada (una ventana en lugar de siete):

```powershell
# PowerShell: junta las 7 recetas en un batch y voxeliza en una corrida
$batch = Get-ChildItem examples\*.json | ForEach-Object { Get-Content $_ -Raw | ConvertFrom-Json }
$batch | ForEach-Object { $_.ExportarStl = $true }
$batch | ConvertTo-Json -Depth 5 | Set-Content salidas_prismas\galeria_batch.json -Encoding utf8
dotnet $APP generate-batch salidas_prismas\galeria_batch.json salidas_prismas
```

Abre los `.stl` resultantes (en `salidas_prismas\`, carpeta git-ignorada) con el
Visualizador 3D de Windows o MeshLab.

## Las recetas

| Archivo | `FormaMacro` | `LadosPrisma` | Volumen* | Nodos / Vigas |
|---|---|---|---|---|
| `caja.json` | `caja` | — | 131 104 mm³ | 723 / 1753 |
| `cilindro.json` | `cilindro` | — | 73 998 mm³ | 423 / 897 |
| `esfera.json` | `esfera` | — | 25 176 mm³ | 155 / 269 |
| `prisma_3_triangulo.json` | `prisma` | 3 | 35 279 mm³ | 214 / 426 |
| `prisma_5_pentagono.json` | `prisma` | 5 | 63 204 mm³ | 356 / 761 |
| `prisma_6_hexagono.json` | `prisma` | 6 | 66 408 mm³ | 371 / 783 |
| `prisma_8_octagono.json` | `prisma` | 8 | 68 386 mm³ | 367 / 781 |

\* Volumen de material exacto (PicoGK `CalculateProperties`) con los parámetros del
ejemplo. Medido el 2026-06-09 (PicoGK 2.2.0, voxel 0.5 mm).

**Lectura de los números:** la caja llena las esquinas de toda la huella → más
material. Al aumentar los lados del prisma (3→8) el volumen crece y **tiende al del
cilindro** (el cilindro es el prisma de infinitos lados). La esfera es la más ligera
porque solo ocupa un casquete dentro de la dimensión menor.

## Hacer tu propia forma

Copia cualquier receta, cambia `FormaMacro` a `caja` | `cilindro` | `esfera` |
`prisma` (y `LadosPrisma` a 3, 5, 6, 7, 8, 10… si es prisma) y vuelve a generar.
Reglas duras que el generador valida y aborta si se violan: `RadioVigaExterior <
RadioVigaInterior` (G2), `ResolucionVoxel <= RadioVigaExterior/3` (G3),
`2*RadioVigaExterior >= DiametroBoquilla` (G12).

## Ejemplos derivados de optimización (cajas)

Las cajas "óptimas" que dejó NSGA-II (RFC-001) viven, ya versionadas, en
`../optim/resultados/finalistas/finalista_*_params.json`. Tienen el mismo esquema y
se generan igual:

```powershell
dotnet $APP generate optim\resultados\finalistas\finalista_7_params.json salidas_prismas
```

Para envolver **tu propio objeto** (malla STL arbitraria) o lanzar una optimización
completa, ver `../documents/QUICKSTART_nuevo_objeto.md` (recetas 2 y 3).
