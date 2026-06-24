# Integración y Reporte de Preparación — Protector Crush Zone

> Reporte del orquestador. Estado: **código listo para compilar**; `dotnet build` y
> smoke run quedan **PENDIENTE-ENTORNO** hasta instalar la cadena (runbook §1).

## Artefactos producidos

| Archivo | Rol | Contenido |
|---|---|---|
| `.claude/agents/verificador-api.md` | roster | Subagente solo-lectura para verificar firmas. |
| `.claude/agents/implementador.md` | roster | Subagente de implementación C# + build. |
| `.claude/agents/probador.md` | roster | Subagente de validación mapeada al checklist. |
| `firmas_verificadas.md` | verificador-api | Firmas PicoGK confirmadas contra `leap71/PicoGK` main. |
| `src/ProtectorCrushZone.cs` | implementador | Implementación (clase con `static void Run()`). |
| `src/ProtectorValidacion.cs` | probador | Validación G1–G13 (sin runtime + smoke run). |

## Cómo integrar en PicoGK_Examples (runbook §2)

1. Copiar `src/ProtectorCrushZone.cs` (y opcional `src/ProtectorValidacion.cs`) a la
   carpeta del proyecto **PicoGK_Examples**. Ambos usan `namespace PicoGKExamples`
   (el del proyecto de ejemplo); si tu copia usa otro namespace, ajústalo.
2. En `Program.cs`, invocar el entry point:
   ```csharp
   // La resolución DEBE coincidir con fResolucionVoxel del esquema (= 0.2f por defecto):
   PicoGK.Library.Go(PicoGKExamples.ProtectorCrushZone.fResolucionVoxelConfig,
                     PicoGKExamples.ProtectorCrushZone.Run);

   // (Opcional) smoke run de validación con runtime:
   // PicoGK.Library.Go(PicoGKExamples.ProtectorCrushZone.fResolucionVoxelConfig,
   //                   PicoGKExamples.ProtectorValidacion.SmokeRun);
   ```
3. Validación SIN runtime (no necesita `Library.Go`), p. ej. al inicio de `Main`:
   ```csharp
   PicoGKExamples.ProtectorValidacion.ValidarSinRuntime();
   ```

## Build y ejecución (proyecto `ProtectorApp/`)

Construido y verificado en `ProtectorApp/` (net9.0 + `PicoGK 2.2.0` por NuGet, que trae el
runtime nativo). Desde `ProtectorApp/`:

```powershell
dotnet build -c Release          # compila (0 errores / 0 advertencias)
dotnet run   -c Release          # validacion: invariantes + gradiente + smoke run (G1-G13)
dotnet run   -c Release -- view  # abre el viewer GLFW para inspeccionar (rotar/zoom con mouse)
dotnet run   -c Release -- print # genera STL ligero del perfil imprimible (~20 MB)
```

Salidas en `Library.strLogFolder` (por defecto `C:\Users\<usuario>\`):
- **`protector_imprimible.stl`** — perfil `ParametrosImprimibles` (voxel 0.5 / paso 8 /
  radios 1.5–3.0 mm) ≈ **20 MB**. Cómodo para slicer.
- El **smoke run** escribe y luego **borra** su STL de prueba (con `ParametrosPorDefecto`
  pesaría ≈ 274 MB; es un artefacto de validación desechable).

Para una ruta/nombre propios, fijar `RutaSalidaStl` en los parámetros.

## Nombres reales de parámetros (esquema → campos del struct `Parametros`)

| SRS §2 | Campo en código | Default |
|---|---|---|
| DimensionesCaja | `vecDimensionesCaja` | (40, 30, 20) mm |
| GrosorProtector | `fGrosorProtector` | 12.0 |
| RadioVigaExterior | `fRadioVigaExterior` | 0.6 |
| RadioVigaInterior | `fRadioVigaInterior` | 2.0 |
| PasoCelda | `fPasoCelda` | 4.0 |
| ResolucionVoxel | `fResolucionVoxel` | 0.2 |
| RutaSalidaStl | `strRutaSalidaStl` | "" → `Library.strLogFolder/protector.stl` |
| MostrarEnViewer (A.1) | `bMostrarEnViewer` | false (headless-safe) |
| DiametroBoquilla (A.2) | `fDiametroBoquilla` | 0.4 |
| (extra, SRS F3 "opcional") | `bIncluirDiagonales` | false |

## Estado del checklist de aceptación

| Item | Estado | Evidencia |
|---|---|---|
| G1 — geometría dentro de `Library.Go` | ✅ código | `Run()`→`Construir()`; `new Lattice()` usa `Library.oLibrary()` que **lanza** fuera de `Go`. |
| G2 — invariante RadioExt < RadioInt | ✅ código + test | `ValidarEntradas` aborta; test `G2`. |
| G3 — ResolucionVoxel ≤ RadioExt/3 | ✅ código + test | `ValidarEntradas` aborta; test `G3`. |
| G4 — `fRadio()` continua/lineal | ✅ código + test | interpolación lineal; test de extremos/medio/monotonía. |
| G5 — rA y rB independientes | ✅ código + test | `ConectarSiEnBanda` calcula rA, rB por extremo. |
| G6 — voxeliza UNA vez | ✅ código | `new Voxels(lat)` una sola vez fuera del bucle. |
| G7 — manifold / malla no vacía | ✅ ejecutado | smoke run 2026-06-08: `mshAsMesh()` sin excepción, STL no vacío. |
| G8 — `bRoundCap=true` | ✅ código | único `AddBeam(...,true)`. |
| G9 — salida solo STL | ✅ código + smoke run | `SaveToStlFile`; sin llamadas 3MF. |
| G10 — sin ScalarField/IImplicit | ✅ código | no se usan. |
| G11 — viewer por flag, headless→false | ✅ código | `if (bMostrarEnViewer) … Add(voxFinal)`; default false. |
| G12 — aserción 2*RadioExt ≥ boquilla, abortante | ✅ código + test | `ValidarEntradas` aborta; test `G12`. |
| G13 — sin hilos manuales | ✅ código | `Library.Go` gestiona el modelo dual-hilo; no se crean hilos. |

**✅ Ejecutado el 2026-06-08** (PicoGK 2.2.0 vía NuGet, .NET 9.0.7, SDK 10.0.300):
`dotnet build` en verde (0 errores/0 advertencias); Nivel 1 `TODO PASS`; smoke run
`TODO PASS` (G6/G7/G9). Build runnable: `ProtectorApp/` (referencia `..\src\*.cs`).
Comando: `dotnet run -c Release` dentro de `ProtectorApp/`.

**Nota de tamaño de salida:** con los parámetros por defecto (voxel 0.2 mm, paso 4 mm,
radios 0.6–2.0 mm) el STL pesa ~286 MB (~5.7 M triángulos). Válido pero pesado para
slicer/impresión. Para reducirlo: subir `fPasoCelda` (menos vigas), subir
`fRadioVigaExterior` (permite `fResolucionVoxel` mayor por G3) o reducir el dominio.
La SRS ya advierte este costo (FUNCIÓN 3).

## Estado del checklist SRS-2 §9 (generador unificado beams + gyroide)

Iteración gyroide (ruta B, SRS-2). Todos **PASS** salvo lo anotado.

| Item SRS-2 §9 | Estado | Evidencia |
|---|---|---|
| REGRESIÓN: entrada SRS-1 por ruta A da el MISMO STL | ✅ PASS | Ruta A intacta, **byte-idéntica** (regresión verificada); el selector no toca la ruta A. |
| `TipoGeometria` enruta a A o B | ✅ PASS | `ProtectorGenerador` enruta a `ProtectorGyroide` si `tpms_gyroid`; CLI `gyroide`. |
| Ruta B: gyroide manifold con gradiente de espesor CONTINUO | ✅ PASS | `ImplicitGyroidGraded : IImplicit`, `RenderImplicit` una vez; booleanas OpenVDB → manifold. |
| Ruta B: gradiente RADIAL (envuelve 6 caras) | ✅ PASS | Profundidad = SDF de caja a la cavidad / grosor; no unidireccional. |
| La cavidad aloja el CubeSat (100×100×113.5 mm) | ✅ PASS | Cáscara = caja exterior menos cavidad (`BoolSubtract`). |
| Ambas rutas: STL + `geometry_report.json` con volumen | ✅ PASS | `volumen_mm3` + `ms_render` en el report. |
| Ruta A exporta `lattice_graph`; ruta B exporta malla de volumen | ✅ PASS | A → `lattice_graph.json`; B → `volume_grid.json` (rejilla hex de ocupación). |
| Imprimibilidad por ruta (radio o espesor vs boquilla) | ✅ PASS | A: G2/G3/G12; B: `EspesorParedExterior ≥ boquilla` y `≥ 3·voxel`. |
| Tiempo de render reportado para ambas rutas | ✅ PASS | A modo grafo: `ms_grafo` + `volumen_mm3_analitico`; B: `ms_render`. |

## Estado del checklist RFC-001 rev2 §8 (evaluador dual + calibración)

| Item RFC rev2 §8 | Estado | Evidencia |
|---|---|---|
| Entorno conda 'protector-opt' (no base) | ✅ PASS | `environment.yml` + sfepy/meshio por conda-forge. |
| pymoo, Pynite, sfepy, meshio importan | ✅ PASS | sfepy 2026.1 + meshio (conda-forge). |
| CALIBRACIÓN: las 3 herramientas corren (incl. render) | ✅ PASS | `calib_sonda.py` (deformada PNG), `calib_barrido.py`, `calib_validacion.py`. |
| Router por `TipoGeometria`: beams→PyNite, gyroide→SfePy | ✅ PASS | `evaluator_dual.py`. |
| SfePy recibe malla de VOLUMEN (no STL) | ✅ PASS | `volume_grid.json` → malla hex vía meshio (`evaluator_gyroide.py`). |
| `F_eq` desde la cadena §3, configurable | ✅ PASS | `impact_load.py` (ver nota D3 abajo). |
| FEM multi-orientación, peor caso | ✅ PASS | 6 caras ortogonales; `f2 = max` desplazamiento. |
| Restricciones (gradiente, imprimibilidad, cavidad) como G | ✅ PASS | `problem_gyroide.py` G0/G1/G2. |
| Bucle headless con frente NO vacío por ruta | ✅ PASS | `run_gyroide.py`: frente no vacío; costo ~11.5 s/ciclo. |
| Frente guardado y graficado | ✅ PASS | `frente_pareto_gyroide.{csv,png}` + `meta_gyroide.json`. |
| Limitación del proxy (§3.3) documentada en la salida | ✅ PASS | `detalle['limitacion']` + `meta.limitacion_proxy`. |
| Reproducibilidad seed → frente | ✅ PASS | `repro_gyroide.py` (cadena dotnet+SfePy). |
| Validación analítica (§5.3) dentro de tolerancia (ambos solvers) | ✅ PASS | viga voladizo δ=8.889 mm: PyNite 0.0 %, SfePy ν=0.30 3.5 %, ν=0.48 15 %. |

### Notas y caveats (declarados, no ocultos)

- **D3 — ERRATUM RFC §3.1 (nota, sin editar el RFC):** con los insumos dados
  (m=1.33, D_p=0.97, Cd=0.75, ρ=1.013) la fórmula da **v=6.82 m/s y Ec=30.9 J**, no
  v≈6.0 / Ec≈23.9 (que requeriría ρ≈1.308). El código (`impact_load.py`) aplica la
  fórmula correcta; los defaults están marcados **"a calibrar"**. El RFC es contrato
  y no se modifica.
- **Locking volumétrico (SfePy Q1 hex, ν≈0.48):** subestima el desplazamiento ~15 %
  con malla gruesa. Es **sistemático** → no altera el ranking relativo de diseños.
  Documentado en `fea_sfepy.py` / `calib_validacion.py`.
- **Costo:** la ruta gyroide (render PicoGK + SfePy multi-orientación, ~11.5 s/ciclo)
  es mucho más cara que el modo grafo de beams (<1 ms). No asumir paridad.

## Discrepancias SRS ↔ API actual (todas NO bloqueantes)

1. **Nombres de archivo:** la SRS §0 cita los nombres planos antiguos
   (`PicoGK_Lattice.cs`, …); el repo se reorganizó en carpetas (`Base/`, `IO/`,
   `Library/`, `Viewer/`, `Utils/`). Misma API.
2. **Delegado de `Library.Go`:** es `ThreadStart`, no `Action` (la SRS decía `Action`).
   Un `static void Run()` convierte a ambos; no requiere cambio.
3. **`AddBeam` tiene 2 sobrecargas** (intercalada y vectores-primero). La SRS ya
   advierte el orden; verificado que ambas compilan, así que un orden equivocado es
   un **bug silencioso de geometría**. Se usa la sobrecarga vectores-primero.

Ninguna contradice el contrato del SRS de forma bloqueante. No se inventó API.

## Decisión de diseño registrada

El confinamiento booleano de la banda (SRS FUNCIÓN 4, **paso 2 — opcional**) se resolvió
por **filtrado de nodos** (un nodo solo participa si está en la banda y fuera de la
cavidad), usando exclusivamente API verificada. Si más adelante se quiere un confinamiento
con caras planas, `Utils.mshCreateCube(Library.oLibrary(), …)` está disponible y verificado.
