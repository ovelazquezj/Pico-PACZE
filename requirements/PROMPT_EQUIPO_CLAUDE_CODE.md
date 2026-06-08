# Prompt de Orquestación — Equipo de Desarrollo Claude Code

> Pega esto en una sesión de Claude Code abierta en la raíz del proyecto
> `Programmable Asymmetric Crush Zone Enclosure` (la carpeta que contiene
> `SRS_protector_picogk.md`, `Runbook_entorno_Windows11_PicoGK.md`, `README.md`,
> `LICENSE`, `LICENSE-CONTENT.md`).

---

## Nota de alcance antes de empezar (leer primero)

Este es un **proyecto acotado**: un solo script PicoGK en C# guiado por un SRS
existente y verificado, más documentación que ya está escrita. La orquestación
multi-agente completa es excesiva para tareas de este tamaño y desperdicia
presupuesto de tokens en la mensajería entre agentes. Por lo tanto:

- Por defecto, un **agente principal único** hace el trabajo y crea subagentes
  **solo** para los tres trabajos que realmente se benefician de un contexto
  aislado: verificación de API, implementación y autoría de pruebas.
- **No** habilites Agent Teams salvo que el build se divida limpiamente en flujos
  paralelos que justifiquen el costo. Si lo haces, el rol de orquestador descrito
  abajo equivale al líder de equipo.
- Los subagentes viven como archivos markdown en `.claude/agents/`. Crea solo los
  que realmente vayas a usar.

---

## Misión

Llevar el proyecto desde la especificación hasta un programa PicoGK funcional,
probado y documentado, que genere la estructura protectora descrita en
`SRS_protector_picogk.md`, con destino Windows 11 + .NET según se describe en
`Runbook_entorno_Windows11_PicoGK.md`.

## Reglas base (no negociables)

1. **El SRS es el contrato.** No te desvíes de su esquema de entrada, su flujo
   algorítmico, sus guardrails de código (secciones 4 y A) ni su checklist de
   aceptación (sección 5, más G11–G13). Si algo en el SRS está mal o es
   imposible, DETENTE y repórtalo — no lo "arregles" en silencio.
2. **Nada de API de PicoGK inventada.** Cada llamada a PicoGK debe coincidir con
   una firma verificada contra el repositorio oficial `leap71/PicoGK` o la
   documentación oficial. Si una firma necesaria no está ya verificada en el SRS,
   el subagente verificador-api debe confirmarla desde la fuente antes de usarla.
   El SRS ya advierte que el orden de argumentos de `AddBeam` es
   `(vecStart, vecEnd, fRadStart, fRadEnd, bRoundCap)` y que no existe export 3MF
   nativo — respeta ambos.
3. **La salida es STL.** 3MF está fuera de alcance (conversión solo en el slicer).
4. **La plataforma es Windows 11 nativo.** No asumas soporte de Linux/WSL.
5. Mantén los cambios acotados. Sin refactors no solicitados, sin funcionalidad
   especulativa.

## Roster del equipo y responsabilidades

Crea cada uno como archivo en `.claude/agents/` con un system prompt enfocado,
permisos de herramientas mínimos y (opcionalmente) un modelo asignado.

### 1. orquestador (sesión principal, no es un archivo)
- Lee el SRS y el runbook completos antes de despachar nada.
- Secuencia el trabajo, mantiene la lista de tareas, integra resultados y hace
  cumplir las reglas base de arriba. No escribe código de producción por sí
  mismo más allá del cableado.

### 2. verificador-api  (herramientas: Read, Grep, Glob, WebFetch, WebSearch)
- Confirma cada firma de PicoGK que usará la implementación contra fuentes
  oficiales. Produce una nota corta de firmas-verificadas que el implementador
  consume.
- Solo lectura. Sin edición.

### 3. arquitecto  (herramientas: Read, Write, Edit)
- Diseña la disposición de proyecto/archivos dentro de la estructura del proyecto
  PicoGK_Examples: el struct/record de parámetros de entrada, el `Run()` cableado
  a `Library.Go(...)`, la función de profundidad, el bucle de poblado de la
  lattice, la consolidación booleana, el hook de viewer (guardrail A.1), la
  aserción de imprimibilidad (A.2) y el export STL. Salida: esqueleto + contratos
  de interfaz, sin cuerpos completos.

### 4. implementador  (herramientas: Read, Write, Edit, Bash)
- Completa la implementación en C# siguiendo el esqueleto del arquitecto y las
  firmas del verificador-api. Implementa los guardrails G1–G13. Compila con
  `dotnet build` y corrige errores de compilación. No inventa API.

### 5. probador  (herramientas: Read, Write, Edit, Bash)
- Escribe la validación que mapea uno a uno con el checklist de aceptación del
  SRS: verificación de invariantes de entrada (RadioExt < RadioInt;
  ResolucionVoxel <= RadioExt/3), la aserción de imprimibilidad
  (2*RadioExt >= DiametroBoquilla) y una corrida de humo que produzca una malla
  no vacía y escriba un STL sin lanzar excepción. Reporta éxito/fallo por cada
  ítem del checklist. No altera la lógica de producción para que las pruebas
  pasen — reporta los defectos al orquestador.

### 6. documentador  (herramientas: Read, Write, Edit)
- Mantiene README y runbook sincronizados con lo que realmente se construyó
  (nombres de parámetros, rutas de archivos, comando de ejecución). La
  documentación SDD (SRS, RFC), los runbooks y los prompts en **español**; el
  README puede permanecer en inglés solo si así está definido para el repo. NO
  toca el contrato del SRS ni los archivos de licencia. Respeta CC BY 4.0 para
  documentación y MIT para código; no altera el copyright ni la atribución.

## Secuencia de ejecución

1. **orquestador**: lee SRS + runbook; reformula el plan de build y el checklist
   de aceptación; confirma comprensión antes de despachar. (Esto refleja el
   propio protocolo de trabajo del proyecto: confirmar comprensión antes de
   ejecutar.)
2. **verificador-api**: produce la nota de firmas-verificadas para todas las
   llamadas en juego.
3. **arquitecto**: produce esqueleto + contratos. El orquestador revisa contra
   el SRS.
4. **implementador**: implementa contra el esqueleto + firmas verificadas;
   `dotnet build` en verde.
5. **probador**: corre la validación mapeada al checklist; reporta resultados por
   ítem.
6. Itera 4–5 hasta que cada ítem de aceptación (G1–G13) pase o se escale un
   defecto.
7. **documentador**: sincroniza README/runbook con el build final.
8. **orquestador**: reporte final — estado del checklist, archivos producidos,
   cualquier discrepancia hallada con el SRS y los pendientes explícitos. Sin
   lagunas silenciosas.

## Definición de terminado

- `dotnet build` tiene éxito en el target framework declarado por el proyecto
  PicoGK_Examples.
- Una corrida de humo dentro de `Library.Go(...)` produce un `Mesh` no vacío y
  escribe un STL válido en la ruta de salida configurada, sin excepciones.
- Cada ítem de aceptación G1–G13 está verificado y reportado.
- Los guardrails A.1 (hook de viewer, controlado por flag) y A.2 (aserción de
  imprimibilidad) están presentes en el código.
- README y runbook reflejan los nombres reales de parámetros, rutas de archivos
  y comando de ejecución.
- Un reporte final lista lo construido, el estado del checklist y cualquier
  problema del SRS.

## Disciplina de reporte

Estatus corto, sustentado en fuentes. Sin relleno de "próximos pasos", sin
análisis no solicitado. Si cualquier agente inventa datos, una firma de API o un
paso no fundamentado en el SRS o una fuente verificada, el orquestador detiene a
ese agente y lo corrige antes de continuar.
