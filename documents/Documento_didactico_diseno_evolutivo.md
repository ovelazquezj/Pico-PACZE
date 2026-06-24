# Diseño Evolutivo de Metamateriales: del Concepto Biológico al Frente de Pareto

**Documento didáctico — Proyecto de aula / ciencia ciudadana**
**Audiencia:** Ingeniería Mecatrónica, 9.º semestre
**Prerrequisitos asumidos:** mecánica de materiales, estática, nociones de
elementos finitos, programación. Este documento NO reexplica esos temas; los usa
como punto de partida y desarrolla lo que probablemente sea nuevo: optimización
evolutiva multi-objetivo y el acoplamiento generación-geométrica ↔ FEM ↔ optimizador.

---

## 1. El problema de diseño

Queremos una estructura que proteja una caja: que **absorba impactos por fuera**
(colapsando localmente, baja rigidez) y **mantenga rígido el interior** (alta
rigidez). Es un **metamaterial mecánico**: sus propiedades no vienen del material
en bruto (TPU), sino de su **arquitectura interna** —una rejilla de vigas (lattice)
cuyo grosor varía con la posición—. La misma resina, ordenada distinto, da
comportamientos opuestos en el mismo objeto.

Ustedes ya saben calcular *una* estructura dada: fijan geometría y cargas, y
obtienen esfuerzos y desplazamientos. El problema aquí es distinto y más difícil:
**no sabemos cuál es la mejor geometría.** Hay infinitas combinaciones de radios,
paso de celda y grosor. Calcular una es rutina; **buscar la mejor entre millones**
es el problema real, y es de optimización.

## 2. De "calcular una estructura" a "buscar la mejor estructura"

Definamos el **espacio de diseño**: el conjunto de todas las configuraciones
posibles. Cada eje es una variable (radio exterior, radio interior, paso de celda,
grosor). Un punto en ese espacio es *un* diseño concreto. Buscar el mejor diseño
es explorar ese espacio guiados por una medida de calidad.

El método ingenuo —probar todas las combinaciones (búsqueda exhaustiva)— es
inviable: con cuatro variables continuas, las combinaciones son infinitas, y cada
evaluación cuesta tiempo de cómputo. Necesitamos una búsqueda **inteligente** que
gaste evaluaciones donde valen la pena.

## 3. Aprender de la naturaleza, en serio

La frase "diseñar como la naturaleza" suele quedarse en metáfora. Aquí es un
método formal. La naturaleza optimiza el hueso trabecular, el bambú o la madera
mediante un proceso bien estudiado: **variación + selección a lo largo de
generaciones**. Los individuos mejor adaptados se reproducen; sus rasgos, con
pequeñas variaciones, pasan a la siguiente generación; el promedio de la población
mejora.

Ese proceso está matematizado en los **algoritmos evolutivos**. No es analogía
decorativa: es el mismo esquema, convertido en algoritmo:

- **Población:** un conjunto de diseños candidatos (no uno solo).
- **Aptitud (fitness):** qué tan bueno es cada diseño según nuestros objetivos.
- **Selección:** los mejores tienen más probabilidad de "reproducirse".
- **Cruce (recombinación):** dos diseños padres combinan sus parámetros.
- **Mutación:** pequeñas variaciones aleatorias en los parámetros de los hijos.
- **Iteración:** se repite por generaciones; la población converge hacia buenos diseños.

La diferencia clave con la biología: nosotros definimos la aptitud y la calculamos
con física, no esperamos millones de años. Es búsqueda **dirigida**, no azar puro.

## 4. El problema tiene DOS objetivos en conflicto

Aquí está el concepto que probablemente reordene su intuición de "diseño óptimo".

Queremos a la vez:
- **Más rigidez** (interior firme).
- **Menos material** (más barato, más ligero, más rápido de imprimir).

Estos objetivos **se oponen**: más material casi siempre da más rigidez. No existe
"el mejor diseño" único, porque mejorar uno empeora el otro. Lo que existe es un
**conjunto de compromisos óptimos**.

### El frente de Pareto

Un diseño es **dominado** si existe otro que es mejor o igual en *todos* los
objetivos y estrictamente mejor en al menos uno. Si nadie lo domina, es
**no-dominado**. El conjunto de todos los diseños no-dominados es el **frente de
Pareto**.

Intuición: imaginen una gráfica con "material" en el eje horizontal y
"flexibilidad" (inverso de rigidez) en el vertical. Los mejores diseños forman una
curva: para cada cantidad de material, el diseño menos flexible posible; para cada
nivel de rigidez, el de menos material. Nadie sobre esa curva es "el ganador";
cada punto es un trato distinto entre los dos objetivos. **El ingeniero —ustedes—
elige sobre el frente según el contexto** (¿prioriza ligereza o rigidez?). El
algoritmo no decide eso; entrega el menú de opciones óptimas.

El algoritmo que usaremos, **NSGA-II**, está diseñado exactamente para esto:
ordena la población por "frentes" de no-dominancia y preserva la diversidad a lo
largo del frente para que el menú de opciones sea amplio, no un solo punto.

## 5. ¿Cómo se mide cada diseño? (y por qué nuestra medida miente un poco)

Cada candidato que el algoritmo propone hay que evaluarlo en los dos objetivos:

- **Material:** trivial. El motor de geometría (PicoGK) nos da el volumen exacto
  de la estructura; volumen × densidad del TPU = masa. Sin física, exacto, barato.

- **Rigidez:** aquí entra el FEM que ya conocen, pero en su versión más ligera.
  Modelamos la lattice como una **armazón de vigas (frame/truss)**: cada barra es
  un elemento, los cruces son nodos. Fijamos el interior, aplicamos una carga de
  prueba y medimos cuánto se desplaza. Menos desplazamiento = más rígido.

### La honestidad metodológica (esto es lo importante)

El FEM ligero que usamos en el bucle es **lineal-elástico y cuasi-estático**.
Pero el propósito real del protector es **absorber impacto colapsando** —y el
colapso es un fenómeno **no-lineal y dinámico**: deformaciones grandes, pandeo,
contacto entre superficies. Un modelo lineal **no ve ese colapso.**

Entonces, ¿por qué lo usamos? Porque es barato y sirve para **comparar y ordenar**
diseños entre sí (rigidez relativa) en miles de iteraciones. Lo que **no** podemos
hacer es afirmar "este diseño absorbe tantos joules de impacto": eso exige una
simulación dinámica no-lineal o un ensayo físico, fuera del bucle, solo sobre los
finalistas.

Esta distinción —entre **lo que el modelo mide** y **lo que el modelo NO puede
medir**— es el corazón del método científico aplicado a ingeniería. Un modelo es
útil *y* limitado a la vez. Reconocer el límite no debilita el trabajo: lo hace
honesto y reproducible. Si alguien les vende un proxy lineal como predicción de
impacto, está sobrevendiendo. Aprendan a detectarlo.

## 6. El acoplamiento: tres piezas, dos lenguajes

El sistema completo encadena tres componentes, y cruza dos mundos de software:

1. **Generador (C# / PicoGK):** recibe parámetros, construye la geometría, exporta
   la malla y reporta el volumen.
2. **Evaluador (Python / PyNite):** reconstruye la lattice como armazón de vigas,
   corre el FEM, devuelve el desplazamiento.
3. **Optimizador (Python / pymoo):** propone nuevos parámetros con NSGA-II según
   los resultados, generación tras generación.

PicoGK vive en **.NET (C#)**; el optimizador y el FEM en **Python**. Un proyecto
real de ingeniería rara vez vive en un solo lenguaje. Aquí los comunicamos por
**archivos** (JSON en disco): el optimizador escribe los parámetros, el generador
los lee y responde, el evaluador procesa. Es la solución más simple y robusta para
acoplar dos runtimes distintos. Para mecatrónicos esto es familiar: es integración
de subsistemas heterogéneos, el mismo principio que conectar un microcontrolador
con un servidor por un protocolo acordado.

## 7. ¿Por qué esto es ciencia ciudadana en el aula?

No es solo programar un optimizador. Es practicar el método:

- **Reproducibilidad:** misma semilla aleatoria → mismo resultado. Cualquier
  compañero puede repetir su corrida y obtener lo mismo. Sin esto, no es ciencia.
- **Registro de evidencia:** se documenta qué se midió, con qué supuestos, y qué
  *no* se midió (la limitación del proxy). Las decisiones se justifican con datos,
  no con intuición.
- **No inventar resultados:** un diseño solo es "mejor" si la métrica lo demuestra,
  no porque "se ve bien". Si un parámetro no se conoce (p. ej. el módulo elástico
  del TPU), se busca en la ficha técnica del material; no se inventa.
- **Crítica antes que complacencia:** el objetivo es encontrar errores y lagunas
  en el propio diseño *antes* que un revisor externo.

Estos hábitos valen más que el código. El código es la excusa para practicarlos.

## 8. El papel de la IA (Claude Code) en el proyecto

Usaremos un asistente de IA para **construir las herramientas** del bucle (el
puente entre lenguajes, el traductor de geometría a FEM, el script del optimizador).
Pero hay que ser precisos sobre su rol:

- La IA **no diseña** el protector. Construye el arnés que permite que el algoritmo
  evolutivo —no la IA— busque diseños.
- La IA **no decide** cuál es el mejor diseño. Eso lo entrega el frente de Pareto, y
  la elección final es de ustedes, con criterio de ingeniería.
- La IA **puede equivocarse**: inventar una función que no existe, asumir un valor.
  Por eso todo lo que produce se verifica contra documentación oficial y se prueba.

Alfabetización crítica de IA: una herramienta poderosa para construir, no un oráculo
en el que delegar el juicio. Esta distinción será central en su práctica profesional.

## 8b. ¿Por qué pasamos de "cuadros" a geometría tipo coral? (TPMS)

Si generan la estructura con una rejilla de vigas rectas sobre una cuadrícula,
verán siempre lo mismo: barras y nodos esféricos, un patrón cúbico repetido. No es
un defecto del software; es consecuencia directa de esa representación. El gradiente
solo cambia el GROSOR de las barras, no su disposición, así que toda variante se
parece.

Las formas orgánicas —tipo coral o hueso— tienen nombre formal: **TPMS**
(superficies mínimas triplemente periódicas; el *gyroide* es la más conocida). No es
estética: hay ventaja mecánica medida. Frente a la lattice de barras, las TPMS
presentan mayor rigidez y absorción de energía a igualdad de densidad, porque sus
conexiones trabajan a cortante y torsión en lugar de concentrar esfuerzo en nodos
rígidos que fallan de golpe. La conexión con el hueso es literal: las lattices
gyroide imitan la morfología del hueso trabecular, y los diseños gyroide
funcionalmente graduados mejoran la vida a fatiga frente a los uniformes.

El precio honesto de esta mejora: evaluar una TPMS cuesta más. Una barra se modela
con dos nodos; una superficie gyroide hay que muestrearla en todo el espacio 3D. Y
el proxy de barras-y-nodos (frame-FEM) ya no sirve para el gyroide: se necesita un
FEM de volumen, más caro por iteración. En ingeniería, "mejor" casi siempre viene
con un costo que hay que reconocer, no esconder.

Esto obliga a una decisión de arquitectura que vale la pena ver: el sistema ya no
tiene UN evaluador, sino DOS, y un **selector** que elige según el tipo de
geometría. Si el diseño es de barras, lo evalúa el frame-FEM (PyNite), barato, que
lee la lista de nodos y vigas. Si es gyroide, lo evalúa un FEM de volumen (SfePy),
que necesita una malla **de volumen** (hexaedros), no la superficie del STL —porque
una cáscara hueca no es lo mismo que un sólido para el solver—. Misma pregunta
("¿cuánto se desplaza bajo carga?"), dos herramientas distintas según la
representación. Aprender a enrutar al método correcto, en vez de forzar una sola
herramienta a todo, es parte del oficio. Y se midió el costo: el bucle gyroide
ronda los diez segundos por diseño, frente a milisegundos del de barras; ese número
decide cuántas generaciones son viables, así que se mide, no se asume.

Un detalle de método que surgió aquí: el solver de volumen, con la malla gruesa que
usamos y un material casi incompresible como el TPU (su coeficiente de Poisson ≈
0.48 está cerca del límite 0.5), **subestima** el desplazamiento alrededor de un
15 % —un artefacto numérico conocido llamado *locking*—. ¿Lo invalida? No, porque
el error es **sistemático**: afecta a todos los diseños igual, así que el *orden*
relativo (quién es más rígido que quién) se conserva, que es justo lo que el bucle
necesita. Reconocer un sesgo, cuantificarlo y argumentar por qué no contamina la
conclusión es exactamente el tipo de razonamiento que distingue a un ingeniero de
alguien que solo ejecuta software.

## 8c. El caso real: proteger un CubeSat que cae con paracaídas

El objeto a proteger es un **CubeSat 1U** (10×10×11.35 cm, ~1.33 kg), un nanosatélite
estandarizado. Viaja en un globo a 18 km y desciende con paracaídas. El protector
debe disipar la energía del impacto contra el suelo.

Aquí practican ingeniería real, con una cadena de cálculo que ustedes pueden seguir
y auditar:

1. **Velocidad terminal bajo paracaídas:** se obtiene igualando peso y arrastre,
   v = √(2mg/(ρ·Cd·A)). Depende del tamaño del paracaídas, el coeficiente de
   arrastre, y la densidad del aire (que en Aguascalientes, a ~1880 m, NO es la de
   nivel del mar: es ~1.013 kg/m³, dato verificable en la atmósfera estándar).
2. **Energía a disipar:** Ec = ½mv². El borrador inicial citaba "v ≈ 6 m/s →
   ~23.9 J", pero al implementar la fórmula con los insumos dados (m=1.33 kg,
   D_p=0.97 m, Cd=0.75, ρ=1.013 kg/m³) **el cálculo no cuadra**: da v = 6.82 m/s y
   Ec = 30.9 J. Para que saliera v ≈ 6 m/s haría falta un aire más denso (ρ ≈ 1.31),
   que no es el de Aguascalientes. El código aplica la fórmula correcta; los valores
   del borrador quedan como "a calibrar" con la misión real.
3. **El protector convierte esa energía** en deformación de su estructura colapsable.

Una lección de método que surgió al construir esto, y que vale tanto como el
resultado: los primeros números tenían una inconsistencia (una masa, una velocidad
y una energía que no satisfacían ½mv² a la vez). Detectarla al transcribir la
fórmula al código —en vez de copiar el número "bonito" del borrador— evitó
subdimensionar el protector. Esto es exactamente lo que significa "no inventar datos
y exigir consistencia": un error aritmético no detectado se propaga hasta el diseño
físico. Y cuando el dato vive en un documento que es *contrato*, no se edita el
contrato a la ligera: se deja una nota, se marca "a calibrar" y se programa lo
correcto. Trazabilidad antes que comodidad.

Dos decisiones de ingeniería que definen la geometría:
- **Impacto en cualquier orientación:** con paracaídas la caída no garantiza qué
  cara toca el suelo. Por eso el gradiente no es unidireccional (blando-arriba,
  rígido-abajo) sino **radial envolvente**: blando en toda la superficie exterior,
  rígido hacia la cavidad central donde va el CubeSat. El protector rodea las seis
  caras.
- **Superficie de calibración = concreto:** el peor caso (frenado más corto, mayor
  desaceleración). Diseñar para el peor caso es la decisión conservadora correcta.

Y la honestidad metodológica, ahora central: el modelo barato compara diseños por
rigidez, pero NO dice cuántos *g* sufre el CubeSat en el golpe real. Ese número —el
que de verdad decide si la electrónica sobrevive— sale solo de simulación dinámica
o de un ensayo de caída físico. El bucle ordena candidatos; la prueba final es
física. No confundan "el mejor del frente de Pareto" con "garantizado que protege".

## 9. Glosario

- **Metamaterial mecánico:** material cuyas propiedades provienen de su arquitectura
  interna, no solo de su composición.
- **Lattice:** rejilla de vigas que forma la microestructura.
- **Espacio de diseño:** conjunto de todas las configuraciones de parámetros posibles.
- **Algoritmo evolutivo:** método de búsqueda basado en variación + selección sobre
  una población, iterado por generaciones.
- **Fitness / aptitud:** medida de calidad de un candidato según los objetivos.
- **Optimización multi-objetivo:** optimización con dos o más objetivos en conflicto.
- **Dominancia (Pareto):** un diseño domina a otro si es mejor o igual en todos los
  objetivos y estrictamente mejor en al menos uno.
- **Frente de Pareto:** conjunto de diseños no dominados; el "menú" de compromisos óptimos.
- **NSGA-II:** algoritmo genético de ordenamiento no-dominado, estándar para multi-objetivo.
- **Frame-FEM / análisis de armazón:** FEM que modela la estructura como vigas y nodos.
- **Lineal-elástico / cuasi-estático:** supuestos del modelo barato; válidos para
  comparar rigidez, NO para predecir colapso por impacto.
- **Proxy:** medida sustituta, barata, que aproxima algo más caro de medir.
- **Reproducibilidad:** propiedad de que un experimento repetido dé el mismo resultado.
- **TPMS (superficie mínima triplemente periódica):** familia de geometrías curvas y
  continuas (gyroide, Schwarz, Lidinoid) con buen desempeño mecánico; alternativa a
  la lattice de barras.
- **Gyroide:** la TPMS más usada; superficie curva continua sin nodos rígidos.
- **Gradiente radial envolvente:** variación de rigidez medida como distancia a la
  cavidad central, que envuelve todas las caras (vs. unidireccional, contra un plano).
- **CubeSat 1U:** nanosatélite estandarizado de 10×10×11.35 cm, ~1.33 kg.
- **Velocidad terminal:** velocidad de descenso constante cuando el arrastre del
  paracaídas iguala el peso.
- **Carga cuasi-estática equivalente:** fuerza estática que aproxima el efecto de un
  impacto, para poder usar un FEM barato; no captura la dinámica real.

## 10. Para seguir: preguntas abiertas y extensiones

Una vez funcione el bucle base, hay caminos para explorar (en orden de dificultad):

1. **Carga de prueba realista:** ¿qué carga representa mejor el caso de uso? Definirla
   con criterio físico cambia qué diseños ganan.
2. **Más objetivos:** añadir, p. ej., tiempo de impresión o número de voladizos
   (manufacturabilidad). El frente de Pareto pasa a más dimensiones.
3. **Validación física:** imprimir dos o tres diseños del frente y ensayarlos.
   ¿Coincide el orden de rigidez del proxy con la realidad? (Probablemente sí en
   rigidez, no en colapso. ¿Por qué?)
4. **Nivel 2 — FEA dinámico no-lineal:** simular el impacto real sobre los finalistas.
   Aquí sí se mide absorción de energía. Es un proyecto en sí mismo.
5. **Horizonte avanzado — IA como operador evolutivo:** existe investigación reciente
   donde un modelo de lenguaje propone las mutaciones razonando sobre el historial,
   en lugar de mutar al azar. Es un tema de frontera, con ventajas y costos discutidos
   en la literatura 2024–2026. Útil como lectura crítica, no como primera implementación.

---

*Este documento acompaña al RFC-001 (especificación técnica). El RFC dice* cómo *se
construye; este documento explica* por qué *y* qué significa*. Para implementar,
partir del RFC; para entender, partir de aquí.*
