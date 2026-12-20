# Conclusiones — comparación beams vs gyroide (protector CubeSat 1U)

Síntesis de la comparación apples-to-apples (mismo dominio 105×105×118.5 mm, misma carga
F_eq de impacto con v=6.0 m/s, mismo volumen exacto PicoGK, misma seed) entre las dos
rutas geométricas. Detalle y gráficos en `README_comparacion.md` y los `comparacion_*`.

## 1. La masa — rutas COMPARABLES (corregido)
> ⚠️ Una primera versión reportó "beams 3–15× más ligero (gyroide 2386–3214 g)". Era un
> **ARTEFACTO de dos bugs** en el gyroide: (1) el nivel-set comparaba un campo
> adimensional contra un espesor en mm → gyroide casi-macizo; (2) `CalculateProperties`
> inflaba el volumen de la cáscara hueca por ≈ el volumen de la cavidad. Juntos inflaban
> la masa ~4.7×. Corregidos ambos (volumen ahora por ocupación `bIsInside`), los números
> reales son los de abajo. El **beams nunca tuvo bug** y no cambió.

Con el volumen del gyroide ya **correcto** (≤ banda en todas las soluciones):
- **beams 1U: 160–836 g** (16 sol.) · **gyroide 1U: 598–1500 g** (12 sol.)
- **Los rangos SE SOLAPAN** (~598–836 g) → las dos rutas son **comparables en masa**. La
  conclusión independiente del solver ya no es "beams gana", sino "**empate de territorio**".
- **beams alcanza un mínimo más ligero** (160 g vs el mínimo gyroide de 598 g → ~3.7× solo
  en el extremo); **gyroide abarca diseños más pesados/rígidos** (hasta 1500 g).
- El protector gyroide ya **NO supera** al CubeSat: ~0.6–1.5 kg vs CubeSat 1.33 kg
  (≈0.45–1.1×). El **acoplamiento masa→carga** (la masa descendente = CubeSat + protector)
  sigue siendo una consideración válida, pero mucho menos dramática que con el dato erróneo.

## 2. La rigidez — NO hay veredicto robusto (el hallazgo más valioso)
No se puede declarar qué ruta es más rígida-por-gramo con proxies lineales:
- **Solvers distintos:** PyNite (frame) para beams, SfePy (continuo) para gyroide →
  desplazamientos absolutos no comparables.
- **Forzar el mismo solver NO lo arregla:** voxelizar los beams como continuo
  **sobreestima su rigidez ~6×** (beam de 832 g: 3.09 mm continuo vs **19.45 mm** frame).
- **Cifras del demostrador (mismo SfePy hex, 5.5 mm, +X; gyroide del frente corregido,
  re-corrido el 19 dic 2026):** beams 235/488/661/832 g → 29.8/12.6/10.4/3.09 mm; gyroide
  598/684/824/1500 g → 30.8/14.8/4.96/1.49 mm. A masa comparable (~830 g) el continuo da
  beams 3.09 mm vs gyroide 4.96 mm.
- **El ganador se invierte según el modelo:** continuo → beams gana; frame → gyroide gana.
  Ninguno es inequívocamente correcto (un lattice impreso con nodos gruesos está entre
  frame y continuo).

→ Rigidez-por-gramo **indecidida** a nivel de proxy lineal.

## 3. Conclusiones metodológicas
- **Valida la arquitectura del evaluador dual del RFC:** cada ruta debe evaluarse con el
  solver propio de su geometría *precisamente porque no son intercambiables*. El
  demostrador de rigidez (`comparacion_rigidez_limpia.png`) lo probó empíricamente.
- **Todo es Nivel 1 (proxy):** ORDENA diseños, **no predice los g reales del impacto**.
  Justo lo que un protector debe hacer —absorber energía de impacto— es lo que un FEM
  lineal-cuasi-estático no modela.
- **Asimetría de costo:** el gyroide es intrínsecamente más caro (render PicoGK + FEM
  continuo); mallar los beams como continuo a resolución fina es prohibitivo
  (~24 min/eval a 2 mm).

## 4. Qué significa para la decisión
- **Ninguna ruta domina en masa:** los rangos se solapan. beams puede ser más ligero en su
  extremo (160 g); el gyroide ofrece rigidez a masa moderada (rodilla 824 g). La elección
  por masa **ya no es obvia** (a diferencia de lo que sugería el dato con bug).
- **La ventaja que motivó el gyroide** (mayor absorción de energía/rigidez de los TPMS)
  **no se puede ni confirmar ni descartar** con estos proxies.
- Los proxies **acotan** el problema (masa comparable; rigidez indecidida), no lo cierran.
  El veredicto real es de Nivel 2.

## 5. El siguiente paso real — Nivel 2
Para un veredicto de *protección* (no de proxy) hay que salir de la optimización lineal:
- **FEA dinámico explícito no-lineal** con material hiperelástico/viscoelástico del TPU
  (Ogden/Mooney-Rivlin + tasa de deformación), o
- **Ensayo físico de caída** de un finalista por ruta (paquete listo en
  `finalistas_ensayo/`).

Ahí se mide lo que importa: los **g que sufre el CubeSat** y si la zona colapsa de forma
controlada.

---

**En una frase:** con los proxies lineales ya corregidos, *las dos rutas son comparables
en masa y la rigidez queda indecidida* — ninguna domina; decidir cuál protege mejor exige
Nivel 2, no más simulación lineal.

> Nota sobre el demostrador de rigidez (§2/§3): una versión anterior de esta nota decía
> que sus cifras de masa del gyroide eran PRE-fix. Se re-corrió `rigidez_limpia.py` el
> 19 dic 2026 con el código actual (volumen por ocupación `bIsInside`, nivel-set corregido)
> y los 4 gyroide del frente corregido (598/684/824/1500 g): masas y desplazamientos salen
> **idénticos** a los ya publicados en `rigidez_limpia.csv` (solo cambian los tiempos), es
> decir, el CSV ya era post-fix y la advertencia estaba desactualizada. La conclusión —el
> desplazamiento NO es cross-comparable porque el continuo sobreestima la rigidez de los
> beams ~6× (3.09 mm continuo vs 19.45 mm frame, hecho beams-vs-beams)— **sigue en pie**.
