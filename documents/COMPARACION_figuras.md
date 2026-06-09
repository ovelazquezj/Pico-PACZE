# Comparación de figuras del protector

Documento para **visualizar y evaluar** las distintas formas del contenedor entre sí.
Hay **dos niveles** de comparación, según qué valor te interese:

| Nivel | Qué compara | Valores | Dónde |
|---|---|---|---|
| **Ingeniería (Pareto)** | compromiso material ↔ rigidez tras optimizar cada forma | masa (g) vs desplazamiento (mm), hipervolumen, dominancia | **este documento** + `../optim/comparacion/<stamp>/` |
| **Geométrico** | cuánta materia usa cada forma a parámetros fijos | volumen exacto (mm³), nodos/vigas | `../examples/README.md` |

---

## 1. Comparación de ingeniería — frente de Pareto (RFC-002)

Para cada forma/topología se corre una optimización NSGA-II que busca el mejor
compromiso entre **masa** (menos material, eje X →izquierda mejor) y **desplazamiento
máximo bajo carga** (∝ 1/rigidez, eje Y →abajo mejor). El resultado de cada una es su
**frente de Pareto**; superponerlos permite ver qué forma domina cada región.

![Frentes de Pareto por configuración](../optim/comparacion/20260609-165903/frentes_superpuestos.png)

*Curva en "L" clásica: las formas ligeras (prismas, esfera, cilindro) se agrupan a baja
masa (0–50 g); las cajas con topología densa se extienden hasta ~205 g con desplazamiento
casi nulo (máxima rigidez absoluta). La línea punteada es el **frente combinado** (lo mejor
de todas las formas juntas).*

### 1.1 Hipervolumen — calidad global del frente (mayor = mejor)

El hipervolumen resume cada frente en un solo número (área dominada en el plano
normalizado): cuanto mayor, mejor el compromiso masa-rigidez de esa forma.

| # | Configuración | Hipervolumen | n frente |
|---|---|---|---|
| 1 | **prisma3** (triángulo) / ortogonal | **1.20532** | 15 |
| 2 | prisma6 (hexágono) / ortogonal | 1.20267 | 16 |
| 3 | esfera / ortogonal | 1.20251 | 16 |
| 4 | prisma8 (octágono) / ortogonal | 1.19867 | 16 |
| 5 | cilindro / ortogonal | 1.19792 | 16 |
| 6 | prisma5 (pentágono) / ortogonal | 1.19727 | 16 |
| 7 | malla / ortogonal | 1.18567 | 6 |
| 8 | caja / ortogonal | 1.18432 | 16 |
| 9 | caja / diag_cara | 1.14776 | 16 |
| 10 | caja / octet | 1.12157 | 16 |
| 11 | caja / diag_cuerpo | 1.10168 | 16 |

### 1.2 Dominancia — quién gana cada tramo de masa

El **frente combinado no-dominado** (la línea punteada de la figura) se reparte así:

| Configuración | Puntos que aporta | Tramo donde domina |
|---|---|---|
| **prisma3** (triángulo) | 12 | masa baja (≈2–27 g): máxima eficiencia material |
| **prisma6** (hexágono) | 8 | masa media-baja (≈14–32 g) |
| **caja / diag_cuerpo** | 6 | extremo rígido (≈78–145 g): rigidez casi máxima |
| cilindro | 3 | transición (≈46–53 g) |
| esfera | 2 | mínima masa absoluta (≈1.9 g) |
| caja / octet | 2 | rigidez máxima (84 g y 205 g) |
| malla | 1 | un punto en ≈61 g |

**Lectura de ingeniería:**
- Si priorizas **poco material con rigidez razonable**, los prismas de **pocos lados
  (triángulo, hexágono)** ganan: menor huella → menos viga por unidad de rigidez.
- Si priorizas **rigidez máxima sin importar el peso**, la **caja con topología densa**
  (`diag_cuerpo`/`octet`) domina el extremo derecho.
- La **esfera** marca el punto de **mínima masa absoluta** pero con desplazamiento alto.
- El número de lados del prisma desplaza la forma a lo largo del frente: más lados → más
  material → más rígido, **acercándose al cilindro** (prisma de ∞ lados).

> **Limitación (RFC-001/002 §5):** el proxy de rigidez es un **FEM lineal-estático** sobre
> el frame de vigas. **Ordena** rigidez relativa, **no** predice el colapso por impacto
> (no-lineal/dinámico), que es el modo de fallo real del protector. Úsalo para *comparar*
> formas, no como predicción absoluta de absorción de impacto.

---

## 2. Comparación geométrica — volumen exacto (a parámetros fijos)

Cuando solo quieres saber **cuánta materia** usa cada forma con la misma "envolvente"
(sin optimizar), la tabla está en [`../examples/README.md`](../examples/README.md):
volumen exacto de PicoGK (`CalculateProperties`) y nodos/vigas por forma — incluye los
prismas **y** los nodos esféricos (`FactorNodo`).

> **Por qué los nodos esféricos no aparecen en el Pareto (sección 1):** la optimización
> corre en modo `graph-batch` (C# puro, sin voxelizar) y la masa proxy se calcula sobre
> las **vigas** del grafo. Las esferas de `FactorNodo` se añaden recién al voxelizar
> (`ConstruirVoxels`), que la optimización no llama; tampoco las ve el FEM. Por eso el
> efecto de los nodos esféricos se mide con el **volumen exacto** de `examples/README.md`
> (+16 % hexágono, +10 % caja a `FactorNodo=1.5`), no con este frente de Pareto.

---

## Cómo regenerar este documento

La matriz completa (caja×topologías + cilindro + esfera + prismas 3/5/6/8) y la
comparación se regeneran con (entorno conda `protector-opt`, ver `../optim/README.md`):

```powershell
POP=16 GEN=8 SEED=1 CAJA=22,18,14 conda run -n protector-opt python optim/run_rfc002.py
# -> optim/comparacion/<stamp>/ : frentes_superpuestos.png, hipervolumen.csv, dominancia.csv
```

Para re-generar solo el análisis comparativo sobre los experimentos ya existentes:

```powershell
conda run -n protector-opt python optim/comparar.py
```

Los CSV crudos (para tus propias gráficas) están junto al PNG en
`../optim/comparacion/<stamp>/` y el registro tabular por experimento en
`../optim/experimentos/INDEX.md`.

---

## Procedencia

- **Corrida:** `optim/comparacion/20260609-165903/` (11 configuraciones).
- **Config NSGA-II:** pop 16, gen 8, n_offsprings 8, seed 1; caja 22×18×14 mm;
  rangos radioExt [0.4, 1.5], radioInt [1.0, 3.0], paso [5, 8], grosor [8, 12]; voxel
  de impresión 0.13 mm.
- **Material:** TPU placeholder (E≈26 MPa, ν≈0.48, ρ≈1.2 g/cm³; E/ρ son escalas globales,
  no alteran el orden del frente). Reemplazar con la ficha técnica real.
- Las 4 corridas de prismas se midieron el 2026-06-09; las 7 restantes el 2026-06-08
  (mismo esquema y semilla → comparables). Cada experimento deja evidencia inmutable en
  `../optim/experimentos/<id>/` (manifest con versiones + git commit).
