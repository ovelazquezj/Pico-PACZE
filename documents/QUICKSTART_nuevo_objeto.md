# Quickstart — Crear un protector para un objeto nuevo

Recetas rápidas para generar la geometría de un protector con tus propias
dimensiones o para tu propio objeto. Todo produce un **STL**. Para el contexto
completo ver el `requirements/SRS_protector_picogk.md` (contrato), `INTEGRACION.md` (build) y
`../optim/README.md` (optimización).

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

## Receta 1 — Protector de forma analítica (caja, cilindro o esfera)

La más rápida. Edita un `params.json` con tus dimensiones y `FormaMacro` =
`caja` | `cilindro` | `esfera`:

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
  "FormaMacro": "caja"
}
```
Genera el STL (abre/cierra el viewer una vez):
```powershell
dotnet "$APP" generate mi_params.json carpeta_salida
# -> carpeta_salida/mi_protector.stl  (+ geometry_report + lattice_graph)
```
- `Topologia`: `ortogonal` | `diag_cara` | `diag_cuerpo` | `octet` (más densa = más rígida y pesada).
- Para `cilindro`/`esfera`, el objeto se centra en `DimensionesCaja` (radio = min(X,Y)/2 ó min(X,Y,Z)/2).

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
