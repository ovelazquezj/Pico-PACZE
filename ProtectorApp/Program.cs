// Pico-PACZE — Programmable Asymmetric Crush Zone Enclosure
//  Copyright (c) 2026 Omar Francisco Velazquez Juarez.
//  SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).

using PicoGK;
using PicoGKExamples;
using System.Numerics;

// MODO VIEWER:  dotnet run -c Release -- view
//   Abre la ventana GLFW de PicoGK para inspeccionar la geometria (rotar/zoom con
//   el mouse). La ventana queda abierta hasta que la cierras (bEndAppWithTask:false).
bool bView = args.Length > 0 && args[0].Equals("view", StringComparison.OrdinalIgnoreCase);

// MODO IMPRIMIBLE:  dotnet run -c Release -- print
//   Genera un STL ligero (perfil ParametrosImprimibles) en protector_imprimible.stl.
bool bPrint = args.Length > 0 && args[0].Equals("print", StringComparison.OrdinalIgnoreCase);

// MODO GENERADOR (un individuo):  dotnet run -c Release -- generate <params.json> <out_dir>
bool bGen = args.Length >= 3 && args[0].Equals("generate", StringComparison.OrdinalIgnoreCase);

// MODO GENERADOR LOTE (una generacion):  dotnet run -c Release -- generate-batch <batch.json> <out_dir>
bool bBatch = args.Length >= 3 && args[0].Equals("generate-batch", StringComparison.OrdinalIgnoreCase);

// MODO GRAFO (bucle de optimizacion, sin PicoGK):  dotnet run -c Release -- graph <params.json> <out_dir>
bool bGraph = args.Length >= 3 && args[0].Equals("graph", StringComparison.OrdinalIgnoreCase);
// MODO GRAFO LOTE (una generacion, sin PicoGK):  dotnet run -c Release -- graph-batch <batch.json> <out_dir>
bool bGraphBatch = args.Length >= 3 && args[0].Equals("graph-batch", StringComparison.OrdinalIgnoreCase);

// MODO GRAFO MALLA (forma arbitraria, USA PicoGK):  graph-malla-batch <batch.json> <out_dir>
bool bGraphMalla = args.Length >= 3 && args[0].Equals("graph-malla-batch", StringComparison.OrdinalIgnoreCase);
// MODO OBJETO PRUEBA (crea un STL de objeto para la malla):  objeto-prueba <out.stl>
bool bObjPrueba = args.Length >= 2 && args[0].Equals("objeto-prueba", StringComparison.OrdinalIgnoreCase);
// MODO GYROIDE (ruta B SRS-2):  gyroide <params.json> <out_dir>
//   Genera una estructura TPMS gyroide graduada. El params.json DEBE incluir
//   TipoGeometria="tpms_gyroid" y los campos de ruta B.
bool bGyroide = args.Length >= 3 && args[0].Equals("gyroide", StringComparison.OrdinalIgnoreCase);

// MODO CLAMSHELL:  clamshell <params.json> <out_dir>
//   Genera la version partida en 2 mitades (atornillable) de un protector.
//   Enruta por TipoGeometria (lattice_beams o tpms_gyroid).
//   Salida: SOLO 2 STL en out_dir (<id>_clamshell_inferior.stl + _superior.stl).
bool bClamshell = args.Length >= 3 && args[0].Equals("clamshell", StringComparison.OrdinalIgnoreCase);

// (modo gyroide-diag removido: bug de densidad diagnosticado y corregido en ProtectorGyroide.cs)

// Los modos GRAFO (analiticos) NO usan Library.Go (C# puro): no abren viewer, son rapidos.
if (bGraph)
{
    ProtectorGenerador.EmitirGrafo(ProtectorGenerador.LeerParams(args[1]), args[2]);
    return;
}
if (bGraphBatch)
{
    ProtectorGenerador.EmitirGrafoBatch(ProtectorGenerador.LeerBatch(args[1]), args[2]);
    return;
}

// El modo MALLA SI usa Library.Go (voxeliza el objeto + bIsInside).
if (bGraphMalla)
{
    var listaM = ProtectorGenerador.LeerBatch(args[1]);
    float fVoxM = listaM.Count > 0 ? listaM[0].ResolucionVoxel : 0.13f;
    Library.Go(fVoxM, () => ProtectorGenerador.GenerarGrafoMallaBatch(listaM, args[2]), bEndAppWithTask: true);
    return;
}
if (bObjPrueba)
{
    Library.Go(0.3f, () => CrearObjetoPrueba(args[1]), bEndAppWithTask: true);
    return;
}

// Modo gyroide: carga params.json, entra en Library.Go con la resolucion de voxel del dto
// y llama a ProtectorGyroide.GenerarGyroide DENTRO del delegado (G1).
if (bGyroide)
{
    var dtoGy = ProtectorGenerador.LeerParams(args[1]);
    Library.Go(dtoGy.ResolucionVoxel,
               () => ProtectorGyroide.GenerarGyroide(dtoGy, args[2]),
               bEndAppWithTask: true);
    return;
}

// Modo clamshell: carga params.json, entra en Library.Go con la resolucion de voxel del dto
// y llama a ProtectorClamshell.Generar DENTRO del delegado (G1).
if (bClamshell)
{
    var dtoCl = ProtectorGenerador.LeerParams(args[1]);
    Library.Go(dtoCl.ResolucionVoxel,
               () => ProtectorClamshell.Generar(dtoCl, args[2]),
               bEndAppWithTask: true);
    return;
}

if (bView)
{
    Library.Go(ProtectorCrushZone.fResolucionVoxelConfig, RunConViewer, bEndAppWithTask: false);
    return;
}

if (bPrint)
{
    Library.Go(ProtectorCrushZone.ParametrosImprimibles().fResolucionVoxel,
               GenerarImprimible,
               bEndAppWithTask: true);
    return;
}

if (bGen)
{
    var dto = ProtectorGenerador.LeerParams(args[1]);
    Library.Go(dto.ResolucionVoxel, () => ProtectorGenerador.Generar(dto, args[2]), bEndAppWithTask: true);
    return;
}

if (bBatch)
{
    var lista = ProtectorGenerador.LeerBatch(args[1]);
    float fVox = lista.Count > 0 ? lista[0].ResolucionVoxel : 0.13f;
    Library.Go(fVox, () => ProtectorGenerador.GenerarBatch(lista, args[2]), bEndAppWithTask: true);
    return;
}

// MODO VALIDACION (por defecto):  dotnet run -c Release
Console.WriteLine("== Protector Crush Zone — arranque ==");

// 1) Validacion SIN runtime nativo: invariantes (G2/G3/G12) + gradiente (G4/G5).
bool bNivel1 = ProtectorValidacion.ValidarSinRuntime();

// 2) Smoke run DENTRO del runtime nativo: voxeliza, mshAsMesh, escribe STL (G6/G7/G9).
//    bEndAppWithTask:true -> el viewer se cierra al terminar la tarea (no bloquea).
Library.Go(ProtectorCrushZone.fResolucionVoxelConfig,
           ProtectorValidacion.SmokeRun,
           bEndAppWithTask: true);

Console.WriteLine(bNivel1 ? "Nivel 1: OK." : "Nivel 1: con fallos (revisar arriba).");

// Construye el protector con el viewer activado (Adenda A.1).
static void RunConViewer()
{
    var P = ProtectorCrushZone.ParametrosPorDefecto();
    P.bMostrarEnViewer = true;
    ProtectorCrushZone.Construir(P);
}

// Genera el STL ligero del perfil imprimible.
static void GenerarImprimible()
{
    var P = ProtectorCrushZone.ParametrosImprimibles();
    P.strRutaSalidaStl = Path.Combine(Library.strLogFolder, "protector_imprimible.stl");
    ProtectorCrushZone.Construir(P);
}

// RFC-002: crea un objeto de prueba (capsula = dos esferas unidas) y lo guarda como STL.
static void CrearObjetoPrueba(string strOut)
{
    Voxels a = Voxels.voxSphere(new Vector3(-5f, 0f, 0f), 7f);
    Voxels b = Voxels.voxSphere(new Vector3(5f, 0f, 0f), 7f);
    a.BoolAdd(b);
    a.mshAsMesh().SaveToStlFile(strOut);
    Console.WriteLine($"[objeto-prueba] capsula escrita en {strOut}");
}
