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
//
//  Copyright (c) 2026 Omar Francisco Velazquez Juarez.
//  SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
// ============================================================================

using PicoGK;
using System.Numerics;
using System.IO;
using System.Text.Json;
using System.Collections.Generic;
using System.Diagnostics;

namespace PicoGKExamples;

public static class ProtectorGenerador
{
    private static readonly JsonSerializerOptions s_jsonOpts = new()
    {
        WriteIndented = true,
        PropertyNameCaseInsensitive = true
    };

    /// <summary>
    /// Suma de volúmenes de frustum cónico por viga: V += (π·L/3)·(rA² + rA·rB + rB²).
    /// PROXY analítico — sobreestima los solapamientos en los nodos. NO es el volumen
    /// exacto de Voxels; ese se obtiene en modo voxelizar (generate/finalize) con
    /// CalculateProperties. Es monótono con el volumen real: válido para RANKEAR.
    /// Misma fórmula que optim/evaluator.py::volumen_analitico_mm3.
    /// </summary>
    private static double VolumenAnaliticoMm3(ProtectorCrushZone.LatticeGraph graph)
    {
        double V = 0.0;
        for (int e = 0; e < graph.Vigas.Count; e++)
        {
            float[] a = graph.Nodos[graph.Vigas[e][0]];
            float[] b = graph.Nodos[graph.Vigas[e][1]];
            double L = System.Math.Sqrt(
                System.Math.Pow(b[0] - a[0], 2) +
                System.Math.Pow(b[1] - a[1], 2) +
                System.Math.Pow(b[2] - a[2], 2));
            double ra = graph.RadioA[e];
            double rb = graph.RadioB[e];
            V += (System.Math.PI * L / 3.0) * (ra * ra + ra * rb + rb * rb);
        }
        return V;
    }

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

        // --- Campos RUTA B (SRS-2 §4) — defaults que NO alteran la ruta A ---
        public string TipoGeometria      { get; set; } = "lattice_beams";   // "lattice_beams" | "tpms_gyroid"
        public float  TamanoCeldaGyroid  { get; set; } = 8f;                // mm — unit size del gyroide
        public float  EspesorParedExterior { get; set; } = 1.0f;            // mm — colapsable (delgado)
        public float  EspesorParedInterior { get; set; } = 3.0f;            // mm — rigido (grueso)
        public string FamiliaTPMS        { get; set; } = "gyroid";          // variable futura (solo "gyroid" implementado)
        public float  PasoMallaVolumen   { get; set; } = 2.0f;              // mm — paso rejilla hexaedrica para SfePy (NO es ResolucionVoxel)
    }

    public static ParamsDto LeerParams(string strPath)
        => JsonSerializer.Deserialize<ParamsDto>(File.ReadAllText(strPath), s_jsonOpts)
           ?? throw new System.IO.InvalidDataException($"params.json invalido: {strPath}");

    public static List<ParamsDto> LeerBatch(string strPath)
        => JsonSerializer.Deserialize<List<ParamsDto>>(File.ReadAllText(strPath), s_jsonOpts)
           ?? throw new System.IO.InvalidDataException($"batch.json invalido: {strPath}");

    // -------------------------------------------------------------------------
    //  HELPER COMPARTIDO: muestrear ocupación sobre la rejilla hexaédrica
    //  Reutilizado por ruta A (lattice_beams) y ruta B (gyroide) sin duplicar lógica.
    //  DEBE invocarse DENTRO de Library.Go (usa vox.bIsInside — G1).
    // -------------------------------------------------------------------------

    /// <summary>
    /// Muestrea si cada celda de una rejilla regular está ocupada según
    /// <c>vox.bIsInside(centro)</c>. Devuelve la lista de índices de celdas ocupadas
    /// y escribe <c>volume_grid_&lt;id&gt;.json</c> en <paramref name="strOutDir"/>.
    /// </summary>
    /// <param name="vox">Campo de vóxeles ya construido.</param>
    /// <param name="vecBoxMin">Esquina mínima del dominio de muestreo (mm).</param>
    /// <param name="vecBoxMax">Esquina máxima del dominio de muestreo (mm).</param>
    /// <param name="fPaso">Paso de la rejilla hexaédrica (mm). Debe ser > 0.</param>
    /// <param name="strId">Identificador del individuo (para el nombre de archivo).</param>
    /// <param name="strTipo">Tipo de geometría: "lattice_beams" o "tpms_gyroid".</param>
    /// <param name="strOutDir">Directorio donde se escribe el JSON.</param>
    /// <returns>
    /// Tupla (ruta_volume_grid, n_celdas) listas para insertar en geometry_report.
    /// </returns>
    public static (string strRutaVG, int nCeldas) MuestrearVolumeGrid(
        Voxels vox,
        Vector3 vecBoxMin,
        Vector3 vecBoxMax,
        float   fPaso,
        string  strId,
        string  strTipo,
        string  strOutDir)
    {
        int nX = (int)MathF.Ceiling((vecBoxMax.X - vecBoxMin.X) / fPaso);
        int nY = (int)MathF.Ceiling((vecBoxMax.Y - vecBoxMin.Y) / fPaso);
        int nZ = (int)MathF.Ceiling((vecBoxMax.Z - vecBoxMin.Z) / fPaso);

        var listCeldas = new List<int[]>();
        for (int i = 0; i < nX; i++)
        for (int j = 0; j < nY; j++)
        for (int k = 0; k < nZ; k++)
        {
            Vector3 vecCentro = new Vector3(
                vecBoxMin.X + (i + 0.5f) * fPaso,
                vecBoxMin.Y + (j + 0.5f) * fPaso,
                vecBoxMin.Z + (k + 0.5f) * fPaso);
            if (vox.bIsInside(vecCentro))
                listCeldas.Add(new[] { i, j, k });
        }

        string strRutaVG = Path.Combine(strOutDir, $"volume_grid_{strId}.json");
        File.WriteAllText(strRutaVG, JsonSerializer.Serialize(new
        {
            id       = strId,
            tipo     = strTipo,
            origin   = new[] { vecBoxMin.X, vecBoxMin.Y, vecBoxMin.Z },
            spacing  = fPaso,
            dims     = new[] { nX, nY, nZ },
            occupied = listCeldas
        }, s_jsonOpts));

        return (strRutaVG, listCeldas.Count);
    }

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
            var sw = Stopwatch.StartNew();
            ProtectorCrushZone.LatticeGraph graph = ProtectorCrushZone.CalcularGrafo(AParametros(dto));   // valida G2/G3/G12
            sw.Stop();
            long msGrafo = sw.ElapsedMilliseconds;

            // PROXY analítico: misma fórmula que optim/evaluator.py::volumen_analitico_mm3.
            // Sobreestima los solapamientos en nodos. Volumen exacto: modo voxelizar (generate/finalize).
            double volAnalitico = VolumenAnaliticoMm3(graph);

            File.WriteAllText(strGrafo, JsonSerializer.Serialize(new
            {
                id = dto.id, nodos = graph.Nodos, vigas = graph.Vigas, radioA = graph.RadioA, radioB = graph.RadioB
            }, s_jsonOpts));
            File.WriteAllText(strRep, JsonSerializer.Serialize(new
            {
                id = dto.id, ok = true, n_nodos = graph.Nodos.Count, n_beams = graph.Vigas.Count,
                volumen_mm3_analitico = volAnalitico, ms_grafo = msGrafo,
                ruta_grafo = strGrafo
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

                var swM = Stopwatch.StartNew();
                var graph = ProtectorCrushZone.CalcularGrafoMalla(AParametros(dto), voxObjeto, voxBanda);
                swM.Stop();
                long msGrafo = swM.ElapsedMilliseconds;

                // PROXY analítico: misma fórmula que optim/evaluator.py::volumen_analitico_mm3.
                // Sobreestima los solapamientos en nodos. Volumen exacto: modo voxelizar (generate/finalize).
                double volAnalitico = VolumenAnaliticoMm3(graph);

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
                    volumen_mm3_analitico = volAnalitico, ms_grafo = msGrafo,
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

    /// <summary>Voxeliza un individuo: volumen exacto (CalculateProperties) + STL opcional.
    /// Enruta a la ruta B (gyroide) si TipoGeometria == "tpms_gyroid", sin tocar la ruta A.</summary>
    public static bool Generar(ParamsDto dto, string strOutDir)
    {
        // Selector unificado SRS-2 §3: enrutar por TipoGeometria SIN alterar la ruta A.
        if (string.Equals(dto.TipoGeometria, "tpms_gyroid", System.StringComparison.OrdinalIgnoreCase))
            return ProtectorGyroide.GenerarGyroide(dto, strOutDir);
        // Ruta A (lattice_beams, SRS-1): comportamiento byte-identico. NO se modifica.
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
            vox.CalculateProperties(out float fVolumenMM3, out BBox3 oBBox);

            string? strStl = null;
            if (dto.ExportarStl)
            {
                using Mesh msh = vox.mshAsMesh();
                strStl = (string)P.strRutaSalidaStl;
                msh.SaveToStlFile(strStl);
            }

            // --- Volume grid para SfePy (solo si PasoMallaVolumen > 0) ---
            // El dominio de muestreo es el BBox real del campo de vóxeles.
            // Si PasoMallaVolumen == 0 el comportamiento de la ruta A no cambia (regresión intacta).
            string? strRutaVG = null;
            int nCeldasVG = 0;
            if (dto.PasoMallaVolumen > 0f)
            {
                (strRutaVG, nCeldasVG) = MuestrearVolumeGrid(
                    vox,
                    vecBoxMin: oBBox.vecMin,
                    vecBoxMax: oBBox.vecMax,
                    fPaso:     dto.PasoMallaVolumen,
                    strId:     dto.id,
                    strTipo:   "lattice_beams",
                    strOutDir: strOutDir);
            }

            File.WriteAllText(strGrafo, JsonSerializer.Serialize(new
            {
                id = dto.id, nodos = graph.Nodos, vigas = graph.Vigas, radioA = graph.RadioA, radioB = graph.RadioB
            }, s_jsonOpts));
            File.WriteAllText(strRep, JsonSerializer.Serialize(new
            {
                id               = dto.id,
                TipoGeometria    = dto.TipoGeometria,
                ok               = true,
                volumen_mm3      = fVolumenMM3,
                n_nodos          = graph.Nodos.Count,
                n_beams          = graph.Vigas.Count,
                ruta_stl         = strStl,
                ruta_grafo       = strGrafo,
                ruta_volume_grid = strRutaVG,
                n_celdas_volumen = nCeldasVG
            }, s_jsonOpts));
            System.Console.WriteLine($"[gen {dto.id}] OK vol={fVolumenMM3:0.0}mm3 nodos={graph.Nodos.Count} vigas={graph.Vigas.Count}" +
                (strRutaVG != null ? $" celdas_vol={nCeldasVG}" : ""));
            return true;
        }
        catch (System.Exception e)
        {
            File.WriteAllText(strRep, JsonSerializer.Serialize(new { id = dto.id, ok = false, error = e.Message }, s_jsonOpts));
            System.Console.WriteLine($"[gen {dto.id}] INVALIDO: {e.Message}");
            return false;
        }
        } // fin bloque ruta A
    }
}
