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

---

# ADDENDA — Firmas para SRS-2 (ruta gyroide) + RFC-001 rev2 (evaluador dual)

> Salida del verificador-api, 2026-06-22. Fuentes: `leap71/PicoGK` (main),
> `leap71/LEAP71_LatticeLibrary` (main), `sfepy.org/doc-devel`, `pymoo.org`,
> `nschloe/meshio`, `nuget.org/profiles/LEAP71`.

## A. PicoGK — implícitas / render

| Llamada | Firma verificada (verbatim) | Fuente |
|---|---|---|
| `IImplicit` | `public interface IImplicit { public abstract float fSignedDistance(in Vector3 vec); }` | `Base/Voxels.cs` |
| `IBoundedImplicit` | `public interface IBoundedImplicit : IImplicit { BBox3 oBounds {get;} }` | `Base/Voxels.cs` |
| `Voxels.RenderImplicit` | `public void RenderImplicit(in IImplicit xImp, in BBox3 oBounds)` — in-place, `void`. **No hay overload con voxelsize** (lo fija `Library.Go`). | `Base/Voxels.cs` |
| `Voxels.IntersectImplicit` | `public void IntersectImplicit(in IImplicit xImp)` — in-place `void` | `Base/Voxels.cs` |
| `Voxels.voxIntersectImplicit` | `public Voxels voxIntersectImplicit(in IImplicit xImp)` — devuelve nuevo | `Base/Voxels.cs` |
| ctor directo | `public Voxels(Library libSet, in IImplicit xImplicit, in BBox3 oBounds)` | `Base/Voxels.cs` |
| `BBox3(Vector3,Vector3)` | `public BBox3(in Vector3 vecSetMin, in Vector3 vecSetMax)` | `Types/BBox.cs` |
| `BBox3.vecMin/vecMax` | campos públicos `Vector3` | `Types/BBox.cs` |

Patrón ruta B (SRS-2 §6.3): `Voxels v = new Voxels(); v.RenderImplicit(new ImplicitGyroidGraded(...), new BBox3(min,max)); v.BoolIntersect(voxCascara);`

## B. Gyroide TPMS — LatticeLibrary (DISCREPANCIAS)

- **NO existe NuGet** de LatticeLibrary/ShapeKernel; solo `PicoGK 2.2.0`. Se incluye por fuente (`<Compile Include>` o submódulo).
- **NO existe** una clase `ImplicitGyroid` cartesiana. Reales: `ImplicitSplitWallGyroid(fUnitSize,fWallThickness,bSide)`, `ImplicitSplitVoidGyroid(...)` (cartesianas), `ImplicitRadialGyroid(nUnitsPerRound,fUnitSizeInZ,fWallThickness)` (cilíndrica). Lidinoid/SchwarzP/SchwarzD: `(fUnitSize,fWallThickness)`.
- **DECISIÓN:** implementar `ImplicitGyroidGraded : IImplicit` standalone (sin dependencia), con la fórmula verificada:

```csharp
// Fórmula gyroide cartesiana (RawTPMSPatterns.cs), s = 2π/fUnitSize:
float fRaw = MathF.Sin(s*vec.X)*MathF.Cos(s*vec.Y)
           + MathF.Sin(s*vec.Y)*MathF.Cos(s*vec.Z)
           + MathF.Sin(s*vec.Z)*MathF.Cos(s*vec.X);
// Conversión espesor→nivel-set (FullWallLogic / SplittingLogic.cs):
//   sólido <=> |fRaw| <= 0.5*espesor.  Para el graduado, espesor = lerp(ext,int,d):
float fD = Math.Clamp(1f - DistToCavity(vec)/GrosorProtector, 0f, 1f); // d=1 rígido junto a cavidad
float fEspesor = float.Lerp(EspesorParedExterior, EspesorParedInterior, fD);
return MathF.Abs(fRaw) - 0.5f*fEspesor;
```

> NOTA d(): SRS-2 §6.1 está internamente inconsistente (fórmula vs etiquetas). Se usa la
> semántica coherente con SRS-1 (`Profundidad`): espesor CRECE hacia la cavidad.

## C. SfePy (API imperativa) — confirmado contra `linear_elastic_interactive.py`

Imports del RFC §4.2 CONFIRMADOS. Términos clave:
- Elasticidad: `Term.new('dw_lin_elastic(m.D, v, u)', integral, omega, m=m, v=v, u=u)`
- Carga de superficie (impacto sobre cara): `'dw_surface_ltr'` sobre región `'facet'`.
- Rigidez: `stiffness_from_youngpoisson(3, E, nu)` (existe; usar esta, no `stiffness_from_lame`).
- Solver: `pb.set_solver(Newton({}, lin_solver=ScipyDirect({}), status=IndexedStruct()))`. **N4: Newton requiere `status=IndexedStruct()`** (el RFC lo omite).
- Desplazamiento: `vars = pb.solve(); desp = np.abs(vars()).max()` (el objeto `Variables` es callable). CONFIRMADO.

## D. meshio (malla de VOLUMEN para SfePy)

- `meshio.Mesh(points, cells)` con `cells=[('hexahedron', idx)]` o `[('tetra', idx)]`.
- `meshio.write('volumen.vtk', mesh)`; SfePy `Mesh.from_file('volumen.vtk')` lee celdas de volumen (`hexahedron→3_8`, `tetra→3_4`). CONFIRMADO.
- **N7: la STL (triángulos de superficie) NO sirve para SfePy.** Ruta hex desde voxels ocupados (RFC §4.3-a) es la directa: cada celda ocupada → 1 `hexahedron` (8 nodos). La ocupación se muestrea con `Voxels.bIsInside(Vector3)` sobre la rejilla (API ya usada en `CalcularGrafoMalla`).

## E. pymoo

`from pymoo.algorithms.moo.nsga2 import NSGA2`; `SBX`/`PM`/`FloatRandomSampling` desde sus módulos; `from pymoo.core.problem import Problem, ElementwiseProblem`; `from pymoo.optimize import minimize`. CONFIRMADO.

## NO existe / NO confirmado (ruta B)
- `SaveTo3mfFile` (sigue AUSENTE). `ImplicitGyroid` (clase, AUSENTE). NuGet LatticeLibrary (AUSENTE). `RenderImplicit` con voxelsize (AUSENTE).
