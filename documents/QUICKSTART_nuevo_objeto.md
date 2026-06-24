# Quickstart — Crear un protector para un objeto nuevo

Recetas rápidas para generar la geometría de un protector con tus propias
dimensiones o para tu propio objeto. Todo produce un **STL**. Para el contexto
completo ver el `requirements/SRS_protector_picogk.md` (contrato), `INTEGRACION.md` (build) y
`../optim/README.md` (optimización).

> ¿Solo quieres ver formas ya listas? La carpeta `../examples/` trae recetas
> reproducibles (caja, cilindro, esfera y prismas de 3/5/6/8 lados) con el comando
> exacto para regenerar cada STL — ver `../examples/README.md`.

## 0. Prerrequisitos (una sola vez)

- **.NET SDK** (cualquier 8/9/10) — el runtime nativo de PicoGK llega por NuGet
  (`PicoGK 2.2.0`), **sin installer** (ver runbook §3).
- Compilar el generador desde `ProtectorApp/`:
  ```powershell
  cd ProtectorApp
  dotnet build -c Release
  ```
- El ejecutable queda en `ProtectorApp/bin/Release/net9.0/ProtectorApp.dll`.
  En los comandos de abajo, `APP` = esa ruta.

> Regla dura (G3): `ResolucionVoxel <= RadioVigaExterior / 3`. Y `RadioVigaExterior <
> RadioVigaInterior` (G2) y `2*RadioVigaExterior >= DiametroBoquilla` (G12). Si las
> violas, el generador aborta con un mensaje.

---

## Receta 1 — Protector de forma analítica (caja, cilindro, esfera o prisma)

La más rápida. Edita un `params.json` con tus dimensiones y `FormaMacro` =
`caja` | `cilindro` | `esfera` | `prisma`:

```json
{
  "id": "mi_protector",
  "RadioVigaExterior": 1.0,
  "RadioVigaInterior": 2.5,
  "PasoCelda": 6.0,
  "GrosorProtector": 10.0,
  "ResolucionVoxel": 0.33,
  "DimensionesCaja": [50, 40, 30],
  "DiametroBoquilla": 0.4,
  "ExportarStl": true,
  "Topologia": "ortogonal",
  "FormaMacro": "caja",
  "LadosPrisma": 6,
  "FactorNodo": 0
}
```
Genera el STL (abre/cierra el viewer una vez):
```powershell
dotnet "$APP" generate mi_params.json carpeta_salida
# -> carpeta_salida/mi_protector.stl  (+ geometry_report + lattice_graph)
```
- `Topologia`: `ortogonal` | `diag_cara` | `diag_cuerpo` | `octet` (más densa = más rígida y pesada).
- Para `cilindro`/`esfera`, el objeto se centra en `DimensionesCaja` (radio = min(X,Y)/2 ó min(X,Y,Z)/2).
- **`prisma`** = sección poligonal regular de **N lados** extruida en Z (generaliza el cilindro,
  con cara plana abajo). Pon `FormaMacro: "prisma"` y `LadosPrisma`: `3`=triángulo, `5`=pentágono,
  `6`=hexágono, `8`=octágono… El polígono se inscribe en `min(X,Y)` y la banda completa se ajusta
  al dominio sin recortar esquinas (`LadosPrisma` se ignora con las demás formas).
- **`FactorNodo`** = forma de la junta del nodo. `0` deja la junta "cuadrada" (solape de cilindros,
  comportamiento por defecto); `~1.3–1.6` coloca una **esfera** en cada nodo (radio = factor × radio
  de viga incidente) → junta redonda/orgánica. Aplica a todas las formas y topologías; no cambia la
  topología, solo la junta. Ver ejemplos `../examples/nodo_*.json`.

---

## Receta 1b — Protector gyroide TPMS (gradiente radial envolvente)

En vez de vigas, una **superficie gyroide** continua cuyo espesor de pared crece
hacia la cavidad (blando afuera, rígido adentro), envolviendo las seis caras. Caso
de uso: cáscara para CubeSat 1U (ver `requirements/SRS-2_generador_unificado.md`).
Pon `TipoGeometria: "tpms_gyroid"`:

```json
{
  "id": "mi_gyroide",
  "TipoGeometria": "tpms_gyroid",
  "DimensionesCaja": [120, 120, 135],
  "GrosorProtector": 12.0,
  "TamanoCeldaGyroid": 8.0,
  "EspesorParedExterior": 1.5,
  "EspesorParedInterior": 3.0,
  "ResolucionVoxel": 0.5,
  "PasoMallaVolumen": 4.0,
  "DiametroBoquilla": 0.4,
  "FamiliaTPMS": "gyroid",
  "ExportarStl": true
}
```
Genera (modo CLI propio `gyroide`):
```powershell
dotnet "$APP" gyroide mi_gyroide.json carpeta_salida
# -> carpeta_salida/geometry_report_mi_gyroide.json
#  + volume_grid_mi_gyroide.json  (rejilla hex para el FEA SfePy)
#  + STL (si ExportarStl)
```
- Reglas duras ruta B: `EspesorParedExterior < EspesorParedInterior`,
  `EspesorParedExterior >= DiametroBoquilla` y `ResolucionVoxel <= EspesorParedExterior/3`.
- `PasoMallaVolumen` es el paso de la rejilla hexaédrica para el evaluador SfePy
  (NO es `ResolucionVoxel`).
- **Costo:** renderizar TPMS es mucho más caro que beams (muestrea todo el espacio 3D).
- Para optimizar esta ruta (frente de Pareto), ver `../optim/README.md`
  (`run_gyroide.py`, evaluador dual).

---

## Receta 2 — Protector de TU objeto (malla STL arbitraria)

Envuelve cualquier objeto dado como STL. Usa un **array** y el modo `graph-malla-batch`
(este SÍ usa PicoGK y es más lento ~decenas de s/individuo):

```json
[{
  "id": "mi_objeto_protegido",
  "RadioVigaExterior": 0.8,
  "RadioVigaInterior": 2.2,
  "PasoCelda": 4.0,
  "GrosorProtector": 7.0,
  "ResolucionVoxel": 0.26,
  "DimensionesCaja": [10, 10, 10],
  "DiametroBoquilla": 0.4,
  "ExportarStl": true,
  "Topologia": "ortogonal",
  "FormaMacro": "malla",
  "RutaMallaMacro": "C:/ruta/a/tu_objeto.stl"
}]
```
```powershell
dotnet "$APP" graph-malla-batch mi_batch.json carpeta_salida
# -> carpeta_salida/mi_objeto_protegido.stl
```
- `DimensionesCaja` es ignorado por la geometría de malla (el dominio sale del objeto),
  pero debe ser > 0 por las validaciones.
- ¿No tienes un STL de objeto? Genera uno de prueba (cápsula):
  `dotnet "$APP" objeto-prueba mi_objeto.stl`

---

## Receta 3 — Optimizar para tu caso (frente de Pareto)

En vez de elegir parámetros a mano, deja que NSGA-II busque el mejor compromiso
material-vs-rigidez (entorno conda `protector-opt`, ver `optim/README.md`):

```powershell
# Caja, una corrida (config por variables de entorno):
POP=24 GEN=15 SEED=1 CAJA=50,40,30 conda run -n protector-opt python optim/run_optimization.py
# -> optim/resultados/frente_pareto.csv / .png

# Matriz de formas y topologias (RFC-002) + comparacion:
POP=16 GEN=8 conda run -n protector-opt python optim/run_rfc002.py

# Filtrar a candidatos imprimibles y exportar STL de finalistas:
conda run -n protector-opt python optim/filtrar_imprimibles.py
conda run -n protector-opt python optim/finalize.py
```

---

## Ver el resultado

- **STL**: ábrelo en el Visualizador 3D de Windows o MeshLab.
- **En vivo** (PicoGK, perfil por defecto): desde `ProtectorApp/` → `dotnet run -c Release -- view`.
- **Frentes de Pareto** (`.png`): cualquier visor de imágenes.

> Tamaño del STL: crece de forma cuadrática al reducir `ResolucionVoxel`. Para archivos
> manejables usa el voxel más grueso que respete G3 (≈ `RadioVigaExterior/3`).
