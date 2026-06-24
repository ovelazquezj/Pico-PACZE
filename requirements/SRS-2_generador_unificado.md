# SRS-2 — Generador Unificado: Lattice de Beams + Gyroide TPMS con Gradiente Radial Envolvente

| Campo | Valor |
|---|---|
| Título | Generador geométrico unificado para protector de CubeSat 1U (beams \| gyroide) |
| Autor | Omar Francisco Velázquez Juárez |
| Estado | Propuesta (borrador para revisión) |
| Relación | **Extiende aditivamente** al SRS-1. NO lo reemplaza ni lo modifica. |
| Ámbito | Proyecto de aula / ciencia ciudadana. NO doctoral. |
| Caso de uso | Carcasa protectora para CubeSat 1U en descenso con paracaídas desde globo. |
| Fecha | 2026 |

---

## 1. Contexto y relación con el SRS-1

El SRS-1 especifica un generador de lattice de beams con gradiente de radio
**unidireccional**, ya implementado y validado. Este SRS-2 añade:

1. Una **segunda familia geométrica**: gyroide TPMS (superficie implícita), motivada
   por evidencia de mayor absorción de energía y rigidez frente a lattices de struts.
2. Un **gradiente radial envolvente** (no unidireccional), porque el impacto puede
   llegar por cualquier cara o esquina del CubeSat.
3. Un **selector unificado** que permite generar ambos tipos bajo el mismo contrato
   de entrada/salida.

**Requisito de compatibilidad (duro):** cualquier entrada válida para el SRS-1
debe seguir produciendo exactamente el mismo resultado a través de la ruta de
beams. El SRS-2 no toca el código del SRS-1; lo invoca.

---

## 2. Caso físico (parámetros de dimensionamiento)

El protector envuelve un CubeSat 1U y debe disipar la energía de impacto del
descenso. Todos los valores son **configurables**; los defaults provienen de la
cadena de cálculo verificada (masa → velocidad terminal del paracaídas → energía).

| Parámetro | Símbolo | Default | Origen |
|---|---|---|---|
| Dimensiones CubeSat 1U | — | 100 × 100 × 113.5 mm | CubeSat Design Spec Rev 14.1 |
| Masa CubeSat | m | 1.33 kg | Masa típica 1U |
| Diámetro paracaídas | D_p | 0.97 m | Selección de diseño |
| Coef. arrastre paracaídas | Cd | 0.75 | Cúpula redonda típica |
| Densidad aire (Aguascalientes ~1880 m) | ρ | 1.013 kg/m³ | Atmósfera estándar US 1976, interpolada |
| Velocidad de impacto | v | 6.0 m/s | v = √(2mg/(ρ·Cd·A)) |
| Energía a disipar | Ec | 23.9 J | ½mv² |
| Superficie de impacto (calibración) | — | concreto (peor caso) | Selección de diseño |
| Orientación de impacto | — | cualquiera | Sin orientación garantizada |

**Nota de trazabilidad:** la energía es la entrada del dimensionamiento. Si se
cambia cualquier insumo (masa, paracaídas, altitud), el agente DEBE recalcular la
cadena completa, no editar Ec de forma aislada.

---

## 3. Arquitectura de selección unificada

```
                    parámetro: TipoGeometria
                              │
              ┌───────────────┴───────────────┐
              ▼                                 ▼
      "lattice_beams"                      "tpms_gyroid"
   ┌──────────────────┐              ┌──────────────────────┐
   │ RUTA A (SRS-1)    │              │ RUTA B (nueva, SRS-2) │
   │ invoca generador  │              │ gyroide implícito     │
   │ de beams tal cual │              │ gradiente radial      │
   └────────┬─────────┘              └──────────┬───────────┘
            │                                    │
            └────────────┬───────────────────────┘
                         ▼
              CONSOLIDACIÓN COMÚN
        Voxels → mshAsMesh() → SaveToStlFile
        + reporte de volumen + (ruta B) export malla de volumen
```

Ambas rutas convergen en el mismo contrato de salida: STL, reporte de volumen, y
—para la ruta B— los datos que el evaluador FEM necesita (ver §7).

---

## 4. Esquema de variables de entrada (unificado)

### Compartidas (ambas rutas)
| Variable | Tipo | Unidad | Desc |
|---|---|---|---|
| `TipoGeometria` | enum | — | `lattice_beams` \| `tpms_gyroid` |
| `DimensionesCubeSat` | Vector3 | mm | Cavidad interior a proteger (100,100,113.5) |
| `GrosorProtector` | float | mm | Espesor de la cáscara protectora envolvente |
| `ResolucionVoxel` | float | mm | Tamaño de voxel para render PicoGK |
| `DiametroBoquilla` | float | mm | Imprimibilidad (default 0.4) |
| `RutaSalidaStl` | string | — | Ruta del STL de salida |

### Exclusivas RUTA A (beams) — heredadas del SRS-1
| Variable | Tipo | Unidad |
|---|---|---|
| `RadioVigaExterior` / `RadioVigaInterior` | float | mm |
| `PasoCelda` | float | mm |

### Exclusivas RUTA B (gyroide)
| Variable | Tipo | Unidad | Desc |
|---|---|---|---|
| `TamanoCeldaGyroid` | float | mm | Unit size del gyroide (fijo, no graduado) |
| `EspesorParedExterior` | float | mm | Espesor de pared mínimo (cara externa, colapsable) |
| `EspesorParedInterior` | float | mm | Espesor de pared máximo (junto a la cavidad, rígido) |
| `FamiliaTPMS` | enum | — | `gyroid` (default) \| `lidinoid` \| `schwarz_p` \| `schwarz_d` (variable futura) |

**Invariante:** `EspesorParedExterior < EspesorParedInterior` (gradiente de rigidez
creciente hacia el interior).

---

## 5. RUTA A — Lattice de beams (referencia al SRS-1)

Se invoca el generador del SRS-1 sin modificación. El único añadido es que, para el
caso CubeSat, el gradiente debe interpretarse en modo **radial envolvente** si se
configura así (ver §6.1), no solo unidireccional. Si se usa en modo unidireccional
clásico, el comportamiento es idéntico al SRS-1 (compatibilidad).

No se reescribe aquí la lógica del SRS-1. Ver `SRS_protector_picogk.md`.

---

## 6. RUTA B — Gyroide TPMS con gradiente radial (lo nuevo)

### 6.1 Función de gradiente radial envolvente

A diferencia del SRS-1 (profundidad perpendicular a UN plano), aquí la profundidad
se mide como **distancia a la cavidad interior del CubeSat**, normalizada al grosor
del protector:

```
d(p) = distancia_a_cavidad(p) / GrosorProtector,  recortada a [0,1]
       d=0 -> superficie externa de la cáscara (colapsable)
       d=1 -> pared de la cavidad del CubeSat (rígida)

espesor_pared(p) = EspesorParedExterior
                 + (EspesorParedInterior - EspesorParedExterior) * d(p)
```

Esto da un gradiente que envuelve las seis caras y las esquinas: blando en toda la
superficie exterior, rígido hacia el núcleo. `distancia_a_cavidad` se computa como
la distancia al paralelepípedo de la cavidad (SDF de caja), no a un plano.

### 6.2 Clase IImplicit con gradiente (firma verificada)

PicoGK provee la interfaz `IImplicit` con `fSignedDistance(in Vector3 vec)`. Los
presets de la LEAP71 LatticeLibrary (`ImplicitGyroid`, `ImplicitLidinoid`,
`ImplicitSchwarzPrimitive`, `ImplicitSchwarzDiamond`) usan espesor de pared
CONSTANTE. Para el gradiente se implementa una clase propia:

```csharp
public class ImplicitGyroidGraded : IImplicit
{
    // Parámetros: tamaño de celda, espesores ext/int, geometría de la cavidad,
    // grosor del protector (para normalizar la profundidad).
    public float fSignedDistance(in Vector3 vec)
    {
        // 1. Calcular d(vec) = distancia a la cavidad / grosor, recortada [0,1]
        // 2. espesor = lerp(EspesorParedExterior, EspesorParedInterior, d)
        // 3. Evaluar la ecuación del gyroide en 'vec' con ese espesor local.
        //    Gyroide: sin(x)cos(y)+sin(y)cos(z)+sin(z)cos(x) = 0, escalado por
        //    tamaño de celda; el espesor controla el grosor de pared del nivel-set.
        // 4. Devolver la distancia con signo resultante.
    }
}
```

> NOTA: la ecuación exacta del gyroide y la conversión espesor→nivel-set se toman
> de la implementación de referencia de la LatticeLibrary (`ImplicitGyroid`); el
> agente DEBE basarse en esa fuente, no inventar la fórmula. Solo se añade la
> modulación de espesor por profundidad.

### 6.3 Render y confinamiento (firmas verificadas)

```csharp
// 1. Crear la cáscara protectora sólida (caja exterior menos cavidad CubeSat)
Voxels voxCascara = <caja exterior solida>;
voxCascara.BoolSubtract(voxCavidadCubeSat);

// 2. Renderizar el gyroide graduado dentro de un bounding box
Voxels voxGyroid = new Voxels();
voxGyroid.RenderImplicit(new ImplicitGyroidGraded(...), oBBox);

// 3. Confinar el gyroide a la cáscara (patrón verificado del blog oficial)
voxGyroid.BoolIntersect(voxCascara);
```

`RenderImplicit(in IImplicit, in BBox3)` e `IntersectImplicit(in IImplicit)` están
verificados en `PicoGK_Voxels.cs`.

### 6.4 Patrón cáscara rígida + relleno (opcional, verificado)

Para una cáscara externa sólida con relleno gyroide interior (mejor manufactura),
el blog oficial de PicoGK documenta: `Offset` hacia adentro, `BoolSubtract` para
crear hueco, `BoolIntersect` con el gyroide para el relleno, `BoolAdd` para unir.

---

## 7. Consolidación y export (común a ambas rutas)

```csharp
Voxels voxFinal = <resultado de ruta A o B>;
Mesh msh = voxFinal.mshAsMesh();
msh.SaveToStlFile(RutaSalidaStl);
```

### Reporte para el evaluador
Ambas rutas escriben `geometry_report.json` con `volumen_mm3` (de `Voxels`).

- **Ruta A** exporta además `lattice_graph.json` (nodos + beams + radios) para el
  frame-FEM (PyNite). Heredado del RFC-001.
- **Ruta B** exporta además una **malla de volumen** apta para FEA voxel-based
  (SfePy), porque el gyroide NO es barras-y-nodos. Ver RFC-001 revisado §contrato.
  La malla de superficie STL no basta para SfePy; se requiere malla hexaédrica o
  tetraédrica de volumen. El generador de la ruta B debe producir, o bien la rejilla
  de voxels ocupados (para mallado hexaédrico directo), o un export que el evaluador
  pueda tetraedralizar.

---

## 8. Guardrails de código

### Comunes
```
- Todo dentro de Library.Go(ResolucionVoxel, Run).
- Voxelizar/renderizar una sola vez por geometría; no dentro de bucles.
- Booleanas OpenVDB garantizan manifold; no requieren reparación de malla.
- Export solo STL nativo. 3MF = conversión externa (no inventar SaveTo3mfFile).
```

### Ruta A (beams) — heredados del SRS-1
```
- RadioVigaExterior < RadioVigaInterior.
- 2*RadioVigaExterior >= DiametroBoquilla (imprimibilidad).
- ResolucionVoxel <= RadioVigaExterior/3.
```

### Ruta B (gyroide)
```
- EspesorParedExterior < EspesorParedInterior.
- EspesorParedExterior >= DiametroBoquilla (la pared mas delgada debe imprimirse).
- ResolucionVoxel <= EspesorParedExterior/3 (pared delgada necesita >=3 voxeles).
- ADVERTENCIA DE COSTO: renderizar TPMS muestrea TODO el espacio 3D a resolucion de
  voxel; el gradiente consulta la distancia a la cavidad en cada punto. Esto es
  mucho mas caro que beams. Documentar el tiempo de render; no asumir paridad con A.
```

---

## 9. Criterios de aceptación

```
[ ] REGRESIÓN: una entrada válida del SRS-1 por la ruta A produce el MISMO STL que
    el SRS-1 original (byte-compatible o geométricamente idéntico).
[ ] El selector TipoGeometria enruta correctamente a A o B.
[ ] Ruta B: el gyroide graduado se renderiza manifold, con gradiente de espesor
    CONTINUO (sin saltos) desde la superficie externa hacia la cavidad.
[ ] Ruta B: el gradiente es RADIAL (envuelve las 6 caras), no unidireccional.
[ ] La cavidad interior queda libre (el CubeSat cabe: 100×100×113.5 mm).
[ ] Ambas rutas exportan STL + geometry_report.json con volumen.
[ ] Ruta A exporta lattice_graph.json; ruta B exporta malla de volumen para FEA.
[ ] Imprimibilidad validada por ruta (radio o espesor vs boquilla).
[ ] Tiempo de render reportado para ambas rutas (evidencia del costo de B).
```

---

## 10. Pendientes / decisiones abiertas
- Propiedades del TPU (E, G, nu, densidad) de ficha técnica del material real, no
  asumidas. Necesarias para el evaluador FEM y para masa = volumen × densidad.
- La fórmula exacta del gyroide y la conversión espesor→nivel-set: tomar de la
  implementación de referencia de la LatticeLibrary, no reinventar.
- Confirmar que la cavidad incluya holgura para montaje/amortiguación del CubeSat
  (no encajarlo a ras de pared rígida).
