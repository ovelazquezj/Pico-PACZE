// ============================================================================
//  ProtectorGenerador — puente C# del RFC-001 (capa de optimizacion evolutiva)
//
//  DOS modos:
//   - GRAFO (bucle, Nivel 1):  C# PURO, sin PicoGK ni Library.Go. Milisegundos, sin
//     ventana. Emite lattice_graph_<id>.json (nodos+vigas+radios) para el frame-FEM.
//     f1 (volumen) se calcula analiticamente en Python; f2 con PyNite.
//   - VOXELIZAR (finalistas, Nivel 2): DENTRO de Library.Go. Volumen exacto via
//     CalculateProperties + STL. Solo para los pocos diseños del frente de Pareto.
//
//  Por que: medido ~27 s/individuo voxelizando a 0.13 -> inviable para cientos de
//  evaluaciones. El RFC §10 pide calibrar tras medir; este es el resultado.
//  Los guardrails G1-G13 siguen vigentes: individuo invalido -> ok:false (no truena).
// ============================================================================

using PicoGK;
using System.Numerics;
using System.IO;
using System.Text.Json;
using System.Collections.Generic;

namespace PicoGKExamples;

public static class ProtectorGenerador
{
    private static readonly JsonSerializerOptions s_jsonOpts = new()
    {
        WriteIndented = true,
        PropertyNameCaseInsensitive = true
    };

    /// <summary>Genotipo + constantes del problema (esquema params.json del RFC §4).</summary>
    public sealed class ParamsDto
    {
        public string id { get; set; } = "ind";
        public float RadioVigaExterior { get; set; }
        public float RadioVigaInterior { get; set; }
        public float PasoCelda { get; set; }
        public float GrosorProtector { get; set; }
        public float ResolucionVoxel { get; set; } = 0.13f;   // resolucion de IMPRESION (chequeo G3)
        public float[] DimensionesCaja { get; set; } = new float[] { 40f, 30f, 20f };
        public float DiametroBoquilla { get; set; } = 0.4f;
        public bool ExportarStl { get; set; } = false;        // true solo para finalistas
        public string Topologia { get; set; } = "ortogonal";  // RFC-002
        public string FormaMacro { get; set; } = "caja";       // RFC-002: caja|cilindro|esfera|prisma|malla
        public int LadosPrisma { get; set; } = 6;              // RFC-002: N lados si FormaMacro=prisma (3,5,6,8...)
        public float FactorNodo { get; set; } = 0f;            // RFC-002: esfera en cada nodo = factor * radio viga incidente (0=off; ~1.3-1.6 redondea la junta)
        public string RutaMallaMacro { get; set; } = "";        // RFC-002: STL del objeto si FormaMacro=malla
    }

    public static ParamsDto LeerParams(string strPath)
        => JsonSerializer.Deserialize<ParamsDto>(File.ReadAllText(strPath), s_jsonOpts)
           ?? throw new System.IO.InvalidDataException($"params.json invalido: {strPath}");

    public static List<ParamsDto> LeerBatch(string strPath)
        => JsonSerializer.Deserialize<List<ParamsDto>>(File.ReadAllText(strPath), s_jsonOpts)
           ?? throw new System.IO.InvalidDataException($"batch.json invalido: {strPath}");

    private static ProtectorCrushZone.Parametros AParametros(ParamsDto dto) => new()
    {
        vecDimensionesCaja = new Vector3(dto.DimensionesCaja[0], dto.DimensionesCaja[1], dto.DimensionesCaja[2]),
        fGrosorProtector   = dto.GrosorProtector,
        fRadioVigaExterior = dto.RadioVigaExterior,
        fRadioVigaInterior = dto.RadioVigaInterior,
        fPasoCelda         = dto.PasoCelda,
        fResolucionVoxel   = dto.ResolucionVoxel,
        strRutaSalidaStl   = "",
        bMostrarEnViewer   = false,
        fDiametroBoquilla  = dto.DiametroBoquilla,
        bIncluirDiagonales = false,
        strTopologia       = dto.Topologia,
        strFormaMacro      = dto.FormaMacro,
        nLadosPrisma       = dto.LadosPrisma,
        fFactorNodo        = dto.FactorNodo
    };

    // ---------------------------------------------------------------------
    //  MODO GRAFO (bucle) — C# puro, sin PicoGK
    // ---------------------------------------------------------------------
    public static bool EmitirGrafo(ParamsDto dto, string strOutDir)
    {
        Directory.CreateDirectory(strOutDir);
        string strRep   = Path.Combine(strOutDir, $"geometry_report_{dto.id}.json");
        string strGrafo = Path.Combine(strOutDir, $"lattice_graph_{dto.id}.json");
        try
        {
            ProtectorCrushZone.LatticeGraph graph = ProtectorCrushZone.CalcularGrafo(AParametros(dto));   // valida G2/G3/G12
            File.WriteAllText(strGrafo, JsonSerializer.Serialize(new
            {
                id = dto.id, nodos = graph.Nodos, vigas = graph.Vigas, radioA = graph.RadioA, radioB = graph.RadioB
            }, s_jsonOpts));
            File.WriteAllText(strRep, JsonSerializer.Serialize(new
            {
                id = dto.id, ok = true, n_nodos = graph.Nodos.Count, n_beams = graph.Vigas.Count, ruta_grafo = strGrafo
            }, s_jsonOpts));
            return true;
        }
        catch (System.Exception e)
        {
            File.WriteAllText(strRep, JsonSerializer.Serialize(new { id = dto.id, ok = false, error = e.Message }, s_jsonOpts));
            return false;
        }
    }

    public static void EmitirGrafoBatch(List<ParamsDto> lista, string strOutDir)
    {
        Directory.CreateDirectory(strOutDir);
        int ok = 0;
        foreach (var dto in lista) if (EmitirGrafo(dto, strOutDir)) ok++;
        System.Console.WriteLine($"[graph-batch] {ok}/{lista.Count} grafos OK en {strOutDir}");
    }

    /// <summary>
    /// RFC-002 FORMA=malla: grafos para un objeto STL arbitrario. DENTRO de Library.Go
    /// (usa PicoGK). Carga el objeto una vez; por individuo construye la banda
    /// (offset grosor - objeto) y prueba la pertenencia con bIsInside.
    /// </summary>
    public static void GenerarGrafoMallaBatch(List<ParamsDto> lista, string strOutDir)
    {
        Directory.CreateDirectory(strOutDir);
        if (lista.Count == 0) return;
        using Mesh mshObjeto = Mesh.mshFromStlFile(lista[0].RutaMallaMacro);
        using Voxels voxObjeto = new Voxels(mshObjeto);
        int ok = 0;
        foreach (var dto in lista)
        {
            string strRep = Path.Combine(strOutDir, $"geometry_report_{dto.id}.json");
            string strGrafo = Path.Combine(strOutDir, $"lattice_graph_{dto.id}.json");
            try
            {
                using Voxels voxBanda = new Voxels(voxObjeto);   // copia del objeto
                voxBanda.Offset(dto.GrosorProtector);            // solido exterior = objeto + grosor
                voxBanda.BoolSubtract(voxObjeto);                // banda = exterior - objeto
                var graph = ProtectorCrushZone.CalcularGrafoMalla(AParametros(dto), voxObjeto, voxBanda);

                string? strStl = null;
                if (dto.ExportarStl)   // voxeliza el grafo de la malla y exporta STL
                {
                    using Voxels voxLat = ProtectorCrushZone.ConstruirVoxels(AParametros(dto), graph);
                    using Mesh mshLat = voxLat.mshAsMesh();
                    strStl = Path.Combine(strOutDir, $"{dto.id}.stl");
                    mshLat.SaveToStlFile(strStl);
                }

                File.WriteAllText(strGrafo, JsonSerializer.Serialize(new
                {
                    id = dto.id, nodos = graph.Nodos, vigas = graph.Vigas, radioA = graph.RadioA, radioB = graph.RadioB
                }, s_jsonOpts));
                File.WriteAllText(strRep, JsonSerializer.Serialize(new
                {
                    id = dto.id, ok = true, n_nodos = graph.Nodos.Count, n_beams = graph.Vigas.Count,
                    ruta_grafo = strGrafo, ruta_stl = strStl
                }, s_jsonOpts));
                ok++;
            }
            catch (System.Exception e)
            {
                File.WriteAllText(strRep, JsonSerializer.Serialize(new { id = dto.id, ok = false, error = e.Message }, s_jsonOpts));
            }
        }
        System.Console.WriteLine($"[graph-malla-batch] {ok}/{lista.Count} grafos OK en {strOutDir}");
    }

    // ---------------------------------------------------------------------
    //  MODO VOXELIZAR (finalistas) — DENTRO de Library.Go
    // ---------------------------------------------------------------------
    public static void GenerarBatch(List<ParamsDto> lista, string strOutDir)
    {
        Directory.CreateDirectory(strOutDir);
        int ok = 0;
        foreach (var dto in lista) if (Generar(dto, strOutDir)) ok++;
        System.Console.WriteLine($"[batch] {ok}/{lista.Count} individuos OK en {strOutDir}");
    }

    /// <summary>Voxeliza un individuo: volumen exacto (CalculateProperties) + STL opcional.</summary>
    public static bool Generar(ParamsDto dto, string strOutDir)
    {
        Directory.CreateDirectory(strOutDir);
        string strRep   = Path.Combine(strOutDir, $"geometry_report_{dto.id}.json");
        string strGrafo = Path.Combine(strOutDir, $"lattice_graph_{dto.id}.json");
        try
        {
            var P = AParametros(dto);
            if (dto.ExportarStl) P.strRutaSalidaStl = Path.Combine(strOutDir, $"{dto.id}.stl");

            var graph = ProtectorCrushZone.CalcularGrafo(P);                   // valida + topologia (pura)
            using Voxels vox = ProtectorCrushZone.ConstruirVoxels(P, graph);   // voxeliza 1 vez desde el grafo
            vox.CalculateProperties(out float fVolumenMM3, out BBox3 _);

            string? strStl = null;
            if (dto.ExportarStl)
            {
                using Mesh msh = vox.mshAsMesh();
                strStl = (string)P.strRutaSalidaStl;
                msh.SaveToStlFile(strStl);
            }

            File.WriteAllText(strGrafo, JsonSerializer.Serialize(new
            {
                id = dto.id, nodos = graph.Nodos, vigas = graph.Vigas, radioA = graph.RadioA, radioB = graph.RadioB
            }, s_jsonOpts));
            File.WriteAllText(strRep, JsonSerializer.Serialize(new
            {
                id = dto.id, ok = true, volumen_mm3 = fVolumenMM3,
                n_nodos = graph.Nodos.Count, n_beams = graph.Vigas.Count,
                ruta_stl = strStl, ruta_grafo = strGrafo
            }, s_jsonOpts));
            System.Console.WriteLine($"[gen {dto.id}] OK vol={fVolumenMM3:0.0}mm3 nodos={graph.Nodos.Count} vigas={graph.Vigas.Count}");
            return true;
        }
        catch (System.Exception e)
        {
            File.WriteAllText(strRep, JsonSerializer.Serialize(new { id = dto.id, ok = false, error = e.Message }, s_jsonOpts));
            System.Console.WriteLine($"[gen {dto.id}] INVALIDO: {e.Message}");
            return false;
        }
    }
}
