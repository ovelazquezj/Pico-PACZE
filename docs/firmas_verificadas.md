# Nota de Firmas Verificadas — PicoGK API

> Salida del rol **verificador-api**. Cada firma se confirmó contra el código fuente
> oficial `github.com/leap71/PicoGK` (rama `main`) y el repo de ejemplos
> `github.com/leap71/PicoGK_Examples` (rama `main`), junio 2026.
> La SRS §0 citaba los nombres planos antiguos (`PicoGK_Lattice.cs`, …); el repo se
> reorganizó en carpetas (`Base/`, `IO/`, `Library/`, `Viewer/`, `Utils/`). **Misma API.**

## Firmas confirmadas (las que usa la implementación)

| Llamada | Firma verificada (verbatim) | Fuente |
|---|---|---|
| Entry point | `public static void Go(float fVoxelSizeMM, ThreadStart fnTask, string strLogFilePath="", bool bEndAppWithTask=false, string strWindowTitle="PicoGK", string strLightsFile="")` | `Library/LibraryGlobal.cs`; `PicoGK_Examples/Program.cs` |
| Lattice (sin args) | `public Lattice() : this(Library.oLibrary())` | `Base/GlobalObjects.cs` |
| Lattice (con lib) | `public Lattice(Library libSet)` | `Base/Lattice.cs` |
| **AddBeam (ORDEN CORRECTO)** | `public void AddBeam(in Vector3 vecA, in Vector3 vecB, float fRadA, float fRadB, bool bRoundCap=true)` | `Base/Lattice.cs` |
| AddBeam (overload intercalada — NO usar) | `public void AddBeam(in Vector3 vecA, float fRadA, in Vector3 vecB, float fRadB, bool bRoundCap=true)` | `Base/Lattice.cs` |
| AddSphere | `public void AddSphere(in Vector3 vecCenter, float fRadius)` | `Base/Lattice.cs` |
| Voxels (de Lattice) | `public Voxels(in Lattice lat) : this(lat.lib)` | `Base/Voxels.cs` |
| Voxels (sin args) | `public Voxels() : this(Library.oLibrary())` | `Base/GlobalObjects.cs` |
| BoolAdd / BoolSubtract / BoolIntersect | `public void BoolXxx(in Voxels voxOperand)` (in-place, retorno `void`) | `Base/Voxels.cs` |
| Operadores booleanos | `vox + vox`, `vox - vox`, `vox & vox` (equivalentes a BoolAdd/Sub/Intersect) | `PicoGK_Examples/01_GettingStarted/BooleanShowCase.cs` |
| mshAsMesh | `public Mesh mshAsMesh()` | `Base/Voxels.cs` |
| Mesh (de Voxels) | `new Mesh(voxAll)` | `BooleanShowCase.cs` |
| Offset | `public void Offset(float fDistMM)` | `Base/Voxels.cs` |
| SaveToStlFile | `public void SaveToStlFile(string strFilePath, EStlUnit eUnit=AUTO, Vector3? vecOffsetMM=null, float fScale=1.0f)` | `IO/MeshIo.cs`; `BooleanShowCase.cs` |
| oViewer | `public static Viewer oViewer()` | `Library/LibraryGlobal.cs` |
| Viewer.Add(Voxels) | `public void Add(in Voxels vox, int nGroupID=0)` | `Viewer/Viewer.cs`; `BooleanShowCase.cs` |
| SetGroupMaterial | `public void SetGroupMaterial(int nGroupID, ColorFloat clr, float fMetallic, float fRoughness)` | `Viewer/Viewer.cs`; `BooleanShowCase.cs` |
| Hex string → color | `public static implicit operator ColorFloat(string hex)` (por eso `SetGroupMaterial(0,"AABBCCFF",…)` compila) | `Types/Color.cs` |
| strLogFolder | `public static string strLogFolder` | `Library/LibraryGlobal.cs` |
| oLibrary (librería global) | `public static Library oLibrary()` — **lanza excepción si se llama fuera de `Library.Go`** | `Library/LibraryGlobal.cs` |
| Cubo de núcleo (opcional) | `public static Mesh mshCreateCube(Library lib, BBox3 oBox)` y `mshCreateCube(Library lib, Vector3? vecScale=null, Vector3? vecOffsetMM=null)` | `Utils/Utils.cs` |

## NO existen (PROHIBIDO usar)

| Símbolo | Estado |
|---|---|
| `SaveTo3mfFile` / cualquier export 3MF nativo | **AUSENTE** en `Base/Voxels.cs`, `Base/Mesh.cs`, `IO/MeshIo.cs`. El export nativo es STL. 3MF = conversión externa post-proceso. |
| Acoplamiento `ScalarField` → radio de beam | No existe. El gradiente se computa en C# antes de cada `AddBeam`. |

## Notas para el implementador

1. **AddBeam:** usar SIEMPRE `lat.AddBeam(nodoA, nodoB, rA, rB, true)` (vectores primero).
   La sobrecarga intercalada existe y **compila igual** — un orden equivocado es un
   bug **silencioso de geometría**, no un error de compilación. Es el riesgo nº1.
2. **G1 explicado por la API:** `Library.oLibrary()` lanza
   `"Your code relies on being called using Library::Go"` fuera de `Go`. Por eso todo
   el código geométrico (incl. `new Lattice()`, que llama a `oLibrary()`) debe vivir
   dentro del método pasado a `Library.Go`.
3. **Delegado de Go:** es `ThreadStart` (no `Action`). Un grupo de método
   `static void Run()` convierte a ambos; `Library.Go(res, Run)` es válido.
4. **Confinamiento booleano (SRS FUNCIÓN 4, paso 2 — OPCIONAL):** si se requiere,
   `Utils.mshCreateCube(Library.oLibrary(), …)` está disponible. La implementación
   actual confina la banda por **filtrado de nodos** (solo API verificada), por lo que
   este paso no es necesario para un resultado correcto.
