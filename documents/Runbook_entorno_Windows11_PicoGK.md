# Runbook de Entorno — Desarrollo PicoGK en Windows 11

> Documento de operación humana. NO es consumible por el Agente Codegen.
> Cubre: instalación, ejecución, visualización y validación de imprimibilidad.
> Todas las afirmaciones de soporte/instalación están verificadas contra fuentes oficiales de LEAP 71 (junio 2026). Verificar versiones exactas en la doc al momento de instalar, pueden cambiar.

---

## 0. Soporte de plataforma (verificado)

- PicoGK está soportado oficialmente solo en **Windows 64 bit** y **macOS sobre Apple Silicon**, al usar el paquete NuGet/installer oficial.
- **Linux / WSL NO es plataforma soportada.** Existen builds de terceros desde forks (un usuario reportó Ubuntu funcional salvo el ejemplo time-lapse), pero requieren runtime compilado fuera del canal oficial y el viewer GLFW depende de stack gráfico (WSLg/X server). **No recomendado.**
- Decisión para este proyecto: **Windows 11 nativo.**

---

## 1. Instalación (orden estricto)

### Paso 1 — .NET SDK
- Instalar el último **.NET SDK** de Microsoft. La documentación oficial de LEAP 71 referencia **.NET 9.0**.
- Nota histórica: versiones previas usaron .NET 7 y luego .NET 8. Usar la versión que indique la doc oficial vigente al instalar. Si el proyecto de ejemplo falla por target framework, alinear a la versión que declare su `.csproj`.
- Verificación post-instalación:
  ```
  dotnet --version
  ```

### Paso 2 — Visual Studio Code + C# Dev Kit
- Instalar **Visual Studio Code**.
- Abrir panel de extensiones, buscar **C#**, instalar **C# Dev Kit** (instala también el soporte base de lenguaje C#).
- Reiniciar VS Code al terminar.

### Paso 3 — Runtime de PicoGK (vía paquete NuGet)
- **El installer fue retirado.** El último release con `.exe` fue **v1.7.5** (oct 2024); en **v1.7.7.5** LEAP 71 movió la distribución a NuGet y retiró el installer. Las releases actuales (**v2.x**) **no traen assets**: no hay nada que "instalar" aparte del paquete.
- El **runtime nativo** (C++ / OpenVDB / GLFW) viaja **dentro del paquete NuGet `PicoGK`** — su `.csproj` empaqueta `native/win-x64/*.dll` en `runtimes/win-x64/native`. Por eso `dotnet restore` / `dotnet build` lo descarga y lo copia a la salida automáticamente.
- En el proyecto basta una referencia de paquete:
  ```
  dotnet add package PicoGK
  ```
  Usar una versión **>= 1.7.7.5** (idealmente la última, p. ej. **2.2.0**). ⚠️ El repo `PicoGK_Examples` (rama main) todavía fija `PicoGK 1.7.7.4`, **anterior** al cambio: esa versión esperaba el runtime del installer (ya inexistente) y daría `DllNotFound`. Subir esa referencia a `2.2.0`.
- Requisito de plataforma: **Windows 64-bit** (o macOS Apple Silicon). No requiere permisos de administrador ni InnoSetup.

### Paso 4 — Proyecto base (PicoGK_Examples)
- Descargar el proyecto **PicoGK_Examples** desde el GitHub de LEAP 71.
- Trae integradas, como submódulos, las librerías de alto nivel **ShapeKernel** y **Lattice Library** (de Josefine Lissner). Para este SRS, que usa solo `Lattice`/`Voxels`/`Mesh` del core, ShapeKernel no es obligatorio, pero el proyecto de ejemplo es el arranque más rápido y ya resuelve referencias y target framework.
- Abrir la carpeta del proyecto en VS Code.

---

## 2. Integrar el script generado por el Codegen

1. El Codegen produce una clase con método `static void Run()` (o `Task()`) conforme al SRS.
2. Colocar esa clase dentro del proyecto de ejemplo (un archivo `.cs` nuevo en el namespace del proyecto).
3. En el punto de entrada (`Program.cs` / `Main`), invocar:
   ```csharp
   PicoGK.Library.Go(0.5f, TuClase.Run);   // primer argumento = ResolucionVoxel en mm
   ```
   El `fVoxelSizeMM` aquí DEBE coincidir con `ResolucionVoxel` del esquema de entrada del SRS.

---

## 3. Ejecución

```
dotnet run
```
o botón Run de VS Code (con C# Dev Kit).

- Modo con viewer (default): se abre la ventana GLFW. PicoGK usa modelo dual-hilo (hilo principal = GUI/render; hilo worker = tu modelo). No crear hilos manualmente.
- Modo headless: disponible en versiones recientes del runtime (sin ventana). Usar solo si no se requiere inspección visual; en ese caso `MostrarEnViewer` del SRS debe ser `false`.

---

## 4. Visualización del resultado

Dos vías:

**A) Viewer nativo (en vivo, durante ejecución)**
- Requiere que el script emita `Library.oViewer().Add(vox)` (guardrail A.1 del SRS, controlado por flag `MostrarEnViewer`).
- Material/transparencia configurables con `SetGroupMaterial(nGroup, hexRGBA, metallic, roughness)`.
- Interacción: rotar/zoom con mouse en la ventana GLFW.

**B) Archivo STL exportado (offline)**
- El script escribe el `.stl` vía `SaveToStlFile(ruta)`. Por defecto en `Library.strLogFolder` salvo que se pase ruta absoluta (`RutaSalidaStl`).
- Abrir el `.stl` en cualquier visor de malla: el propio slicer (ver sección 5), Windows 3D Viewer, MeshLab, etc.

---

## 5. Validación de imprimibilidad (TPU) — fuera de PicoGK

El STL de PicoGK es manifold/watertight por construcción (booleanas OpenVDB level-set). Eso garantiza validez topológica, NO imprimibilidad. Validar en slicer:

Checklist en slicer (Cura / PrusaSlicer / Bambu Studio):
```
[ ] Importar el .stl. El slicer no debe reportar errores de malla / non-manifold.
[ ] Diametro de viga mas delgada >= diametro de boquilla (ya asegurado por guardrail A.2,
    reconfirmar visualmente que las vigas exteriores se extruyen, no desaparecen).
[ ] Voladizos: la rejilla de beams diagonales puede requerir soporte. TPU tolera mal
    voladizos sin soporte. Revisar vista de capas / generacion de soporte.
[ ] Adherencia de cama: piezas TPU con base estrecha -> brim/raft segun necesidad.
[ ] Perfil de material TPU seleccionado (temperatura, retraccion, velocidad reducida).
[ ] Revisar que la zona interior rigida solidifica como masa densa de vigas gruesas
    (verificar en vista de capas que el gradiente se traduce en densidad creciente).
```

3MF: si tu slicer prefiere 3MF, convertir el STL exportado a 3MF dentro del propio slicer o con un conversor externo. **PicoGK no exporta 3MF de forma nativa verificada**; no esperar un archivo 3MF directo del script.

---

## 5b. Ruta gyroide (TPMS) y capa de optimización dual

Esta sección cubre la ruta B (gyroide, SRS-2) y el evaluador dual (RFC-001 rev2).
El generador C# es el mismo `ProtectorApp/`; la capa Python vive en `optim/` (ver
`optim/README.md` para el detalle).

### 5b.1 Entorno Python (conda, NUNCA en base)

El evaluador dual usa **SfePy** (FEA de volumen para el gyroide) y **meshio**
(construcción de la malla hexaédrica). En Windows ambos se instalan por
**conda-forge** (binarios robustos; `sfepy` por pip a veces falla al compilar):

```powershell
conda env create -f optim/environment.yml   # trae sfepy + meshio (conda-forge)
conda activate protector-opt                 # pymoo / PyNiteFEA / matplotlib por pip (en el yml)
# Verificar que NO es base e importa todo:
conda run -n protector-opt python -c "import sys,sfepy,meshio,pymoo; from Pynite import FEModel3D; print(sys.prefix)"
```

### 5b.2 Generar un gyroide (ruta B)

El modo CLI `gyroide` renderiza el gyroide graduado y escribe STL +
`geometry_report` + `volume_grid` (rejilla hex de ocupación para SfePy). Desde
`ProtectorApp/`:

```powershell
dotnet run -c Release -- gyroide <params.json> <carpeta_salida>
# -> <salida>/geometry_report_<id>.json + volume_grid_<id>.json (+ STL si ExportarStl)
```

`params.json` debe incluir `"TipoGeometria": "tpms_gyroid"`,
`EspesorParedExterior < EspesorParedInterior`, `TamanoCeldaGyroid`,
`PasoMallaVolumen` (paso de la rejilla hex para SfePy; NO es `ResolucionVoxel`) y la
boquilla. Guardrails de la ruta B: `EspesorParedExterior ≥ DiametroBoquilla` y
`ResolucionVoxel ≤ EspesorParedExterior/3`. **Aviso de costo:** renderizar TPMS
muestrea todo el espacio 3D; es mucho más caro que beams (~11.5 s/ciclo medido).

### 5b.3 Evaluador dual y calibración

```powershell
# Evaluar un diseño (enruta por TipoGeometria: beams->PyNite, gyroide->SfePy):
conda run -n protector-opt python optim/evaluator_dual.py <geometry_report.json> [grosor_mm]

# Calibración previa a optimizar (RFC §5):
conda run -n protector-opt python optim/calib_validacion.py     # viga voladizo vs analítico
conda run -n protector-opt python optim/calib_sonda.py <geometry_report.json> [grosor_mm]
conda run -n protector-opt python optim/calib_barrido.py        # sensibilidad del ranking

# Optimizar la ruta gyroide (headless, NSGA-II):
$env:POP=4; $env:GEN=2; $env:SEED=1; conda run -n protector-opt python optim/run_gyroide.py
# -> optim/resultados_gyroide/frente_pareto_gyroide.{csv,png} + meta_gyroide.json
```

> **Limitación central (no ocultar):** el proxy lineal cuasi-estático **ORDENA**
> diseños por rigidez; **NO** predice los *g* reales del impacto (eso es Nivel 2:
> FEA dinámico / ensayo de caída). Además, el hex Q1 de SfePy sufre *locking*
> volumétrico para TPU casi-incompresible (ν≈0.48): subestima ~15 % el
> desplazamiento con malla gruesa, pero es **sistemático** y no altera el ranking.

## 6. Problemas conocidos / troubleshooting

- **`picogk.x.dll` no carga / DllNotFound**: target framework del proyecto no coincide con .NET instalado, o runtime no instalado vía installer oficial. Reinstalar runtime y alinear `.csproj`.
- **Ventana del viewer no aparece**: ejecutando en modo headless, o entorno sin GUI (p.ej. WSL sin WSLg). En Windows 11 nativo no debería ocurrir.
- **Malla vacía / excepción al exportar**: la lattice no generó geometría (radios < ~3 voxeles, o `BoolIntersect` dejó el campo vacío). Revisar `ResolucionVoxel <= RadioVigaExterior/3` (guardrail G3 del SRS).
- **Vigas exteriores ausentes en el STL**: radio exterior demasiado pequeño frente a la resolución de voxel. Subir radio o bajar `ResolucionVoxel` (a costa de tiempo de render).
- **`import sfepy` / `import meshio` falla**: el entorno no se creó por conda-forge. Recrear con `conda env create -f optim/environment.yml` (NO instalar `sfepy` por pip en Windows).
- **Ruta gyroide muy lenta / parece colgada**: es esperado (render TPMS + SfePy multi-orientación, ~11.5 s/ciclo). Para demostradores usar caja pequeña y malla gruesa (`PasoMallaVolumen` grande), como en los defaults de `run_gyroide.py`.
- **SfePy: error de shapes al resolver el gyroide**: la rejilla `volume_grid` está vacía o `PasoMallaVolumen` es demasiado grande para el dominio (no quedan celdas ocupadas). Bajar `PasoMallaVolumen` o subir el grosor.
```
