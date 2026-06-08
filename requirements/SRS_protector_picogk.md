# SRS — Protector Perimetral con Gradiente de Rigidez Unidireccional (PicoGK / C#)

> Especificación consumible por Agente Codegen. Toda firma API listada está verificada contra el repositorio oficial `leap71/PicoGK` (rama main). Las firmas no verificadas están marcadas explícitamente como PROHIBIDAS.

---

## 0. NOTAS DE VERACIDAD API (LEER PRIMERO)

| Hecho | Estado | Fuente |
|---|---|---|
| `Lattice.AddBeam(Vector3 vecStart, Vector3 vecEnd, float fRadStart, float fRadEnd, bool bRoundCap)` | VERIFICADO — ORDEN: ambos vectores PRIMERO, luego ambos radios | doc oficial picogk.org cap. 8 |
| `Lattice.AddSphere(in Vector3 vecCenter, float fRadius)` | VERIFICADO | `PicoGK_Lattice.cs` |
| `new Voxels(in Lattice lat)` voxeliza la lattice | VERIFICADO | `PicoGK_Voxels.cs` |
| `Voxels.BoolAdd / BoolSubtract / BoolIntersect(in Voxels)` | VERIFICADO | `PicoGK_Voxels.cs` |
| `Voxels.mshAsMesh()` -> `Mesh` | VERIFICADO | `PicoGK_Voxels.cs` |
| `new Mesh(in Voxels)` | VERIFICADO | `PicoGK_Voxels.cs` |
| `Mesh.SaveToStlFile(string strPath)` | VERIFICADO | `Ex_BooleanShowCase.cs`, Discussion #3 |
| `Library.Go(float fVoxelSizeMM, Action fnTask)` | VERIFICADO | `LatticeLibrary` README |
| `Library.oViewer().Add(Voxels vox)` | VERIFICADO | `Ex_BooleanShowCase.cs`, doc cap. 8 |
| `Library.oViewer().SetGroupMaterial(int nGroup, string strHexRGBA, float fMetallic, float fRoughness)` | VERIFICADO | `Ex_BooleanShowCase.cs` |
| `Voxels.Offset(float fDistMM)` | VERIFICADO | `PicoGK_Voxels.cs` |
| `IImplicit.fSignedDistance(in Vector3 vec)` | VERIFICADO | `PicoGK_Voxels.cs` |
| **`Mesh.SaveTo3mfFile(...)` o equivalente 3MF nativo** | **NO VERIFICADO — PROHIBIDO INVENTAR.** Export nativo es STL. 3MF se obtiene por conversión externa post-proceso. | — |
| **Cualquier API que ate `ScalarField` al radio de un beam automáticamente** | **NO EXISTE.** El gradiente se computa en bucle C# del usuario antes de cada `AddBeam`. | `PicoGK_Voxels.cs` |

**Mecanismo primario confirmado por el solicitante:** Lattice de beams con radio variable. NO gyroid implícito.

---

## 1. CONTEXTO TECNOLÓGICO Y DEPENDENCIAS (Tech Stack Schema)

```yaml
runtime: PicoGK >= v1.2 (requiere runtime nativo C++ instalado)
language: C# (.NET, strongly-typed)
entry_point: PicoGK.Library.Go(fVoxelSizeMM, TaskFunction)

namespaces_requeridos:
  - using PicoGK;            # Lattice, Voxels, Mesh, BBox3, Library
  - using System.Numerics;   # Vector3 (PicoGK reutiliza el Vector3 de System.Numerics)
  - using System.IO;         # Path.Combine para ruta de salida

objetos_base:
  Vector3:    "System.Numerics.Vector3. Coordenadas reales en mm."
  Lattice:    "Contenedor de beams/spheres. Se llena con AddBeam antes de voxelizar."
  Voxels:     "Hub de operaciones booleanas. Manifold garantizado por level-set OpenVDB."
  Mesh:       "Resultado mallado. Único objeto con capacidad de export a archivo (STL)."
  BBox3:      "Bounding box real para dominio. Solo requerido si se usa RenderImplicit."

no_usar:
  - ScalarField   # No requerido en la vía Lattice-beams. No aporta al gradiente de radio.
  - IImplicit     # Reservado para gyroid; fuera del alcance confirmado.
```

---

## 2. ESQUEMA DE VARIABLES DE ENTRADA (Input Data Schema)

```json
{
  "DimensionesCaja":      { "tipo": "Vector3", "unidad": "mm", "desc": "Dimensiones interiores X,Y,Z de la caja a proteger" },
  "GrosorProtector":      { "tipo": "float",   "unidad": "mm", "desc": "Espesor radial de la capa de protección perimetral (banda lattice)" },
  "RadioVigaExterior":    { "tipo": "float",   "unidad": "mm", "desc": "Radio MÍNIMO de viga en la cara externa (baja rigidez, colapsable)" },
  "RadioVigaInterior":    { "tipo": "float",   "unidad": "mm", "desc": "Radio MÁXIMO de viga en la cara interna (alta rigidez)" },
  "PasoCelda":            { "tipo": "float",   "unidad": "mm", "desc": "Distancia entre nodos de la rejilla de beams (tamaño de celda unitaria)" },
  "ResolucionVoxel":      { "tipo": "float",   "unidad": "mm", "desc": "fVoxelSizeMM pasado a Library.Go. Precisión de render. Más pequeño = más lento" },
  "RutaSalidaStl":        { "tipo": "string",  "unidad": "-",  "desc": "Ruta absoluta del archivo .stl de salida" }
}
```

**RESTRICCIÓN DE INVARIANTE:** `RadioVigaExterior < RadioVigaInterior`. El radio crece monótonamente desde la cara externa hacia la interna (gradiente de rigidez unidireccional).

**RESTRICCIÓN DE RESOLUCIÓN:** `ResolucionVoxel <= RadioVigaExterior / 3`. Si el radio mínimo de viga es menor que ~3 voxeles, la viga delgada se renderiza con error o desaparece. Codegen DEBE validar esto y abortar con mensaje si falla.

---

## 3. ARQUITECTURA ALGORÍTMICA (Pseudocode & Logic Flow)

### FUNCIÓN 1 — Inicialización del dominio y caja base
```
ENTRADA: DimensionesCaja, GrosorProtector
SALIDA:  voxNucleoRigido (Voxels) -> región interior a proteger (zona sólida de referencia)

1. Definir el sólido exterior total = caja + banda protectora:
   ext_min = (0,0,0)
   ext_max = DimensionesCaja + 2*GrosorProtector en cada eje
2. (La caja interior NO se modela como sólido; sirve como frontera lógica
    para clasificar beams. El núcleo rígido emerge del gradiente de radios,
    no de un bloque sólido, salvo que se requiera tapa sólida — fuera de alcance.)
3. Crear Lattice vacía:  Lattice lat = new();
```

### FUNCIÓN 2 — Función de atenuación del gradiente de rigidez
```
PROPÓSITO: mapear posición espacial -> radio de viga.
"Unidireccional" = el gradiente depende de la DISTANCIA PERPENDICULAR de un punto
a la superficie externa del protector (profundidad dentro de la banda).

DEFINICIÓN:
  d(p) = distancia desde el punto p hasta la cara externa más cercana del protector,
         normalizada al rango [0,1] dentro del GrosorProtector.
         d=0 -> cara externa (colapsable);  d=1 -> cara interna (rígida).

INTERPOLACIÓN LINEAL (sin saltos discretos — requisito de continuidad):
  fRadio(p) = RadioVigaExterior + (RadioVigaInterior - RadioVigaExterior) * d(p)

NOTA CRÍTICA: esta función es código C# puro evaluado por el agente en el bucle
de la FUNCIÓN 3. NO existe API de PicoGK que la aplique automáticamente.
El radio resultante se pasa a AddBeam por nodo.
```

### FUNCIÓN 3 — Instanciación de la microestructura (Lattice de beams)
```
ENTRADA: lat, PasoCelda, dominio de la banda protectora, fRadio() de FUNCIÓN 2
SALIDA:  lat poblada con beams de radio variable

1. Generar rejilla 3D de nodos espaciados PasoCelda dentro de la banda protectora
   (volumen = sólido exterior MENOS volumen de la caja interior).
2. PARA cada par de nodos vecinos (conectividad ortogonal X,Y,Z; opcional diagonal):
     a. nodoA, nodoB  (Vector3)
     b. rA = fRadio(nodoA)   // radio en extremo A segun gradiente
     c. rB = fRadio(nodoB)   // radio en extremo B segun gradiente
     d. lat.AddBeam(nodoA, nodoB, rA, rB, true);   // vectores primero, radios despues; bRoundCap=true evita huecos
3. Resultado: una sola Lattice cuyos beams se engrosan hacia el interior.

ADVERTENCIA DE COSTO (doc oficial LEAP71): el tiempo de render escala con número
de beams y radio. No sobredimensionar radios ni reducir PasoCelda sin necesidad.
```

### FUNCIÓN 4 — Voxelización y consolidación booleana
```
ENTRADA: lat
SALIDA:  voxFinal (Voxels) manifold

1. Voxelizar la lattice:
   Voxels voxProtector = new Voxels(lat);
2. (Opcional) recortar la lattice al volumen exacto de la banda perimetral para
   eliminar beams que invaden el hueco interior de la caja:
   Voxels voxBandaPermitida = <caja exterior solida>;  // construible por beams o mesh
   voxBandaPermitida.BoolSubtract(voxCajaInterior);     // hueco interior
   voxProtector.BoolIntersect(voxBandaPermitida);       // confina la lattice a la banda
3. voxFinal = voxProtector;

NOTA: BoolAdd/BoolSubtract/BoolIntersect operan sobre level-sets OpenVDB ->
el resultado es manifold por construcción. No requiere reparación de malla.
```

### FUNCIÓN 5 — Rasterización a malla y guardado
```
ENTRADA: voxFinal, RutaSalidaStl
SALIDA:  archivo .stl en disco

1. Mesh msh = voxFinal.mshAsMesh();      // o:  Mesh msh = new Mesh(voxFinal);
2. msh.SaveToStlFile(RutaSalidaStl);

3MF: NO hay export 3MF nativo verificado en PicoGK. Si se requiere 3MF,
     documentar como paso de post-proceso externo (slicer / conversor). NO inventar
     una llamada SaveTo3mfFile.
```

---

## 4. REGLAS DE SINTAXIS Y RESTRICCIONES DE CÓDIGO (Code Guardrails)

```
ENTRY POINT OBLIGATORIO:
  PicoGK.Library.Go(ResolucionVoxel, Run);   // Run = método static void sin parámetros
  Toda la geometría debe construirse DENTRO del contexto de Library.Go;
  fuera de él, el runtime nativo no está inicializado y las llamadas fallan.

CICLO DE VIDA / MEMORIA:
  - Voxels y Mesh envuelven handles nativos. No retener referencias innecesarias
    a Voxels intermedios en bucles largos; dejar que salgan de scope para liberación.
  - Construir la Lattice COMPLETA antes de voxelizar una sola vez (FUNCIÓN 4).
    NO voxelizar dentro del bucle de beams (anti-patrón: N voxelizaciones).
  - Las operaciones booleanas mutan el Voxels receptor in-place (void de retorno).
    Si se necesita preservar un operando, copiar: new Voxels(in voxOrigen).

FIRMAS NATIVAS INDISPENSABLES (copiar exactas):
  lat.AddBeam(nodoA, nodoB, rA, rB, true);   // ORDEN CORRECTO: vecStart, vecEnd, fRadStart, fRadEnd, bRoundCap
  Voxels vox = new Voxels(lat);
  vox.BoolSubtract(voxOtro);
  vox.BoolIntersect(voxOtro);
  Mesh msh = vox.mshAsMesh();
  msh.SaveToStlFile(RutaSalidaStl);

PROHIBICIONES DURAS:
  - PROHIBIDO llamar SaveTo3mfFile o cualquier export no listado en sección 0.
  - PROHIBIDO inventar acoplamiento ScalarField->radio.
  - PROHIBIDO voxelizar dentro del bucle de AddBeam.
  - PROHIBIDO bRoundCap=false en uniones internas (genera huecos / NaN en centro
    de beams flat-cap segun changelog v1.2).
```

---

## 5. CRITERIOS DE VALIDACIÓN DE SALIDA (Checklist de Autoevaluación Codegen)

```
[ ] G1. Todo el código geométrico vive dentro del método pasado a Library.Go.
[ ] G2. Invariante RadioVigaExterior < RadioVigaInterior validada antes de construir.
[ ] G3. ResolucionVoxel <= RadioVigaExterior/3 validada; aborta con mensaje si falla.
[ ] G4. fRadio() produce variación CONTINUA (interpolación lineal, sin escalones).
[ ] G5. AddBeam usa rA y rB independientes por extremo (gradiente real, no radio fijo).
[ ] G6. La Lattice se voxeliza UNA sola vez (no dentro del bucle).
[ ] G7. Watertight/manifold: garantizado por booleanas OpenVDB; no requiere reparación.
        Verificable indirectamente: mshAsMesh() no lanza excepción de malla vacía.
[ ] G8. bRoundCap=true en todos los AddBeam.
[ ] G9. Salida escrita SOLO como .stl vía SaveToStlFile. Sin llamadas 3MF nativas.
[ ] G10. Sin uso de ScalarField/IImplicit (fuera de alcance confirmado).
```

---

## ADENDA A — GUARDRAILS DE CÓDIGO ADICIONALES (viewer + imprimibilidad)

> Estas dos reglas SÍ pertenecen al SRS porque son lógica que el Codegen debe emitir.
> No incluyen instalación de software ni operación de slicer (eso vive en el runbook de entorno).

### A.1 — Visualización en viewer (opcional, controlable por flag)

```
NUEVA VARIABLE DE ENTRADA:
  "MostrarEnViewer": { "tipo": "bool", "desc": "Si true, añade el resultado al viewer GLFW antes de exportar. Si se ejecuta headless, debe ser false." }

REGLA DE CÓDIGO:
  Tras consolidar voxFinal (FUNCIÓN 4) y antes/después de exportar (FUNCIÓN 5):
    if (MostrarEnViewer) {
        Library.oViewer().SetGroupMaterial(0, "AABBCCFF", 0.3f, 0.6f);  // material visible
        Library.oViewer().Add(voxFinal);
    }

NOTAS:
  - Add() acepta el objeto Voxels directamente. No requiere convertir a Mesh para visualizar.
  - El viewer corre en el hilo principal; Library.Go gestiona el modelo dual-hilo. El Codegen
    NO debe crear hilos manualmente.
  - En modo headless (sin GUI) MostrarEnViewer DEBE ser false o Add() no tiene efecto util.
```

### A.2 — Aserción de imprimibilidad: radio mínimo vs. diámetro de boquilla

```
NUEVA VARIABLE DE ENTRADA:
  "DiametroBoquilla": { "tipo": "float", "unidad": "mm", "desc": "Diametro de boquilla de la impresora (p.ej. 0.4)" }

REGLA DE CÓDIGO (validacion previa, antes de construir la Lattice):
  // El diametro de viga es 2*radio. Para extrusion fiable en TPU, el diametro
  // de la viga mas delgada debe ser >= diametro de boquilla. Margen recomendado: 1.5x.
  float fDiametroVigaMin = 2f * RadioVigaExterior;
  if (fDiametroVigaMin < DiametroBoquilla) {
      throw new ArgumentException(
        $"Viga exterior no imprimible: diametro {fDiametroVigaMin}mm < boquilla {DiametroBoquilla}mm. " +
        $"Aumentar RadioVigaExterior a >= {DiametroBoquilla/2f}mm.");
  }
  // ADVERTENCIA (no abortante) si esta por debajo del margen 1.5x:
  if (fDiametroVigaMin < 1.5f * DiametroBoquilla) {
      // emitir Console.WriteLine de advertencia: viga imprimible pero fragil
  }

ALCANCE: esta asercion cubre solo el minimo de extrusion. NO valida voladizos,
adherencia, ni necesidad de soporte; eso se confirma en el slicer (runbook).
```

### Checklist adicional (anexar a sección 5)
```
[ ] G11. Si MostrarEnViewer=true, el codigo emite Add(voxFinal). Si headless, es false.
[ ] G12. Asercion 2*RadioVigaExterior >= DiametroBoquilla presente y abortante.
[ ] G13. El Codegen NO crea hilos manuales (Library.Go gestiona el modelo dual-hilo).
```

---

## ANEXO — Esqueleto mínimo de referencia (no normativo, para anclar firmas)

```csharp
using PicoGK;
using System.Numerics;
using System.IO;

class Program {
    static void Main() {
        PicoGK.Library.Go(0.5f, Run);   // 0.5f = ResolucionVoxel
    }

    static void Run() {
        float radioExt = 0.6f, radioInt = 2.0f, grosor = 12.0f, paso = 4.0f;
        float diamBoquilla = 0.4f;
        bool  bMostrarEnViewer = true;

        // Guardrail A.2: imprimibilidad minima
        if (2f * radioExt < diamBoquilla)
            throw new ArgumentException("Viga exterior no imprimible: aumentar radioExt.");

        Lattice lat = new();
        // ... bucle de nodos en la banda perimetral ...
        // foreach par (a,b):
        //   float rA = radioExt + (radioInt-radioExt)*Profundidad(a, grosor);
        //   float rB = radioExt + (radioInt-radioExt)*Profundidad(b, grosor);
        //   lat.AddBeam(a, b, rA, rB, true);   // vectores primero, radios despues

        Voxels vox = new Voxels(lat);
        // vox.BoolIntersect(voxBandaPermitida);  // confinar a la banda

        if (bMostrarEnViewer) {
            Library.oViewer().SetGroupMaterial(0, "AABBCCFF", 0.3f, 0.6f);
            Library.oViewer().Add(vox);
        }

        Mesh msh = vox.mshAsMesh();
        msh.SaveToStlFile(Path.Combine(Library.strLogFolder, "protector.stl"));
    }
}
```
