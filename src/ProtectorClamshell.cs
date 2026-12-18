// ============================================================================
//  ProtectorClamshell -- modo CLAMSHELL del generador unificado
//
//  Produce la version partida en 2 mitades (atornillable) de un protector.
//  Enruta por TipoGeometria (lattice_beams -> ConstruirVoxels beams;
//  tpms_gyroid -> ConstruirVoxels gyroide).
//
//  Salida: SOLO 2 STL por diseno en el directorio de salida indicado.
//    <id>_clamshell_inferior.stl
//    <id>_clamshell_superior.stl
//  NADA de JSON en la carpeta de salida.
//
//  Firmas API verificadas usadas (documents/firmas_verificadas.md):
//    Utils.mshCreateCube(Library.oLibrary(), BBox3)  -> Mesh
//    new Voxels(in Mesh)
//    new Voxels(in Lattice)
//    Lattice.AddBeam(vecA, vecB, rA, rB, bRoundCap=true)  -- orden CORRECTO
//    BoolAdd / BoolSubtract / BoolIntersect (in-place, void)
//    vox.CalculateProperties(out float, out BBox3)
//    vox.mshAsMesh()
//    Mesh.SaveToStlFile(string)
//    BBox3(in Vector3, in Vector3), campos .vecMin/.vecMax
//
//  Guardrails vigentes (no se tocan ni debilitan):
//    G1  - todo el codigo geometrico DENTRO de Library.Go
//    G2  - RadioVigaExterior < RadioVigaInterior (validado por ConstruirVoxels beams)
//    G3  - ResolucionVoxel <= RadioVigaExterior/3  (idem)
//    G12/A.2 - 2*RadioExt >= DiametroBoquilla      (idem)
//
//  Nota de union mecanica:
//    Las 4 orejas + 4 tornillos M3 son una union basica. La alineacion fina
//    (pin centrador, labio/encaje) se puede anadir despues como refuerzo.
//    Para M4: cambiar fRadioBarreno = 2.25f. Para M5: fRadioBarreno = 3.0f.
//
//  Copyright (c) 2026 Omar Francisco Velazquez Juarez.
//  SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
// ============================================================================

using PicoGK;
using System.Numerics;
using System.IO;

namespace PicoGKExamples;

/// <summary>
/// Genera la version clamshell (2 mitades, atornillable) de un protector dado.
/// DEBE invocarse dentro de Library.Go (G1).
/// </summary>
public static class ProtectorClamshell
{
    // -----------------------------------------------------------------------
    //  PARAMETROS DEL HARDWARE DE UNION
    // -----------------------------------------------------------------------
    // M3 paso fino: agujero de paso = Diametro 3.4 mm = radio 1.7 mm
    // Para M4: cambiar fRadioBarreno a 2.25f
    // Para M5: cambiar fRadioBarreno a 3.0f
    private const float fRadioBarreno = 1.7f;   // mm -- M3, radio del agujero de paso

    // Altura de la oreja de atornillado (straddlea el plano de corte)
    private const float fAltoOreja = 24f;   // mm -- 12 arriba + 12 abajo del plano de corte

    // -----------------------------------------------------------------------
    //  ENTRY POINT PRINCIPAL
    // -----------------------------------------------------------------------

    /// <summary>
    /// Genera las dos mitades clamshell del protector descrito por dto y las escribe
    /// como STL en strOutDir. DEBE invocarse dentro de Library.Go (G1).
    /// </summary>
    /// <param name="dto">Parametros del diseno (TipoGeometria determina la ruta).</param>
    /// <param name="strOutDir">Directorio de salida (se crea si no existe). Solo STL.</param>
    public static void Generar(ProtectorGenerador.ParamsDto dto, string strOutDir)
    {
        Directory.CreateDirectory(strOutDir);

        // === PASO 1: construir el Voxels base del protector =================
        // Enruta por TipoGeometria sin duplicar la logica de validacion.
        Console.WriteLine($"[clamshell {dto.id}] Construyendo voxels ({dto.TipoGeometria})...");
        Voxels voxBase;
        if (string.Equals(dto.TipoGeometria, "tpms_gyroid", StringComparison.OrdinalIgnoreCase))
        {
            // Ruta B: gyroide TPMS (ProtectorGyroide.ConstruirVoxels -- refactor minimo)
            voxBase = ProtectorGyroide.ConstruirVoxels(dto);
        }
        else
        {
            // Ruta A: lattice beams (default)
            var P    = AParametros(dto);
            var graph = ProtectorCrushZone.CalcularGrafo(P);
            voxBase  = ProtectorCrushZone.ConstruirVoxels(P, graph);
        }

        // === PASO 2: BBox real del protector =================================
        voxBase.CalculateProperties(out _, out BBox3 bb);
        Vector3 extMin = bb.vecMin;
        Vector3 extMax = bb.vecMax;
        float   midZ   = (extMin.Z + extMax.Z) * 0.5f;
        float   g      = dto.GrosorProtector;

        Console.WriteLine($"[clamshell {dto.id}] BBox: [{extMin.X:0.0},{extMin.Y:0.0},{extMin.Z:0.0}] -- [{extMax.X:0.0},{extMax.Y:0.0},{extMax.Z:0.0}]");
        Console.WriteLine($"[clamshell {dto.id}] Plano de corte Z = {midZ:0.0} mm");

        // === PASO 3: OREJAS DE ATORNILLADO (4, una por esquina XY del bbox) =
        //  Centro de cada oreja: esquina del bbox interior offset por 0.6*grosor.
        //  Cada oreja es un bloque solido cuadrado de lado ~1.4*grosor que straddlea
        //  el plano de corte (Z de midZ-12 a midZ+12).
        //  Se construye con Utils.mshCreateCube -> Voxels -> BoolAdd al voxBase.
        //
        //  Posiciones X e Y de las 4 orejas (1 por esquina del bbox exterior):
        float[] orejasX = new float[] { extMin.X + 0.6f * g, extMax.X - 0.6f * g };
        float[] orejasY = new float[] { extMin.Y + 0.6f * g, extMax.Y - 0.6f * g };
        float   fLadoOreja  = 1.4f * g;      // lado del bloque cuadrado de la oreja
        float   fMitadLado  = fLadoOreja * 0.5f;
        float   oZ_min      = midZ - fAltoOreja * 0.5f;
        float   oZ_max      = midZ + fAltoOreja * 0.5f;

        // Recopilamos los centros XY de las orejas para los barrenos (mismos X,Y).
        var centrosOrejas = new (float X, float Y)[4];
        int nOreja = 0;
        foreach (float ox in orejasX)
        foreach (float oy in orejasY)
        {
            centrosOrejas[nOreja++] = (ox, oy);
            // Oreja: cubo centrado en (ox, oy), que straddlea el plano de corte
            Vector3 oMin = new Vector3(ox - fMitadLado, oy - fMitadLado, oZ_min);
            Vector3 oMax = new Vector3(ox + fMitadLado, oy + fMitadLado, oZ_max);
            using Mesh mshOreja  = Utils.mshCreateCube(Library.oLibrary(), new BBox3(oMin, oMax));
            using Voxels voxOreja = new Voxels(mshOreja);
            voxBase.BoolAdd(voxOreja);
        }

        Console.WriteLine($"[clamshell {dto.id}] 4 orejas anadidas. Posiciones X,Y: " +
            $"({centrosOrejas[0].X:0.0},{centrosOrejas[0].Y:0.0}), " +
            $"({centrosOrejas[1].X:0.0},{centrosOrejas[1].Y:0.0}), " +
            $"({centrosOrejas[2].X:0.0},{centrosOrejas[2].Y:0.0}), " +
            $"({centrosOrejas[3].X:0.0},{centrosOrejas[3].Y:0.0})");

        // === PASO 4: BARRENOS (4, M3 radio 1.7 mm) ==========================
        //  Perforacion vertical por el centro de cada oreja, de extMin.Z-2 a extMax.Z+2.
        //  Se modela como una capsula/cilindro via Lattice.AddBeam (beam vertical).
        //  Firma CORRECTA (firmas_verificadas.md): AddBeam(vecA, vecB, rA, rB, bRoundCap).
        //  BoolSubtract del (protector union orejas).
        //
        //  Para cambiar a M4: sustituir fRadioBarreno = 2.25f en la constante de clase.
        Lattice latBarrenos = new Lattice();
        foreach (var (bx, by) in centrosOrejas)
        {
            latBarrenos.AddBeam(
                new Vector3(bx, by, extMin.Z - 2f),   // extremo inferior
                new Vector3(bx, by, extMax.Z + 2f),   // extremo superior
                fRadioBarreno,                          // radio extremo A (M3 = 1.7 mm)
                fRadioBarreno,                          // radio extremo B (M3 = 1.7 mm)
                true);                                  // bRoundCap = true (siempre)
        }
        using Voxels voxBarrenos = new Voxels(latBarrenos);
        voxBase.BoolSubtract(voxBarrenos);

        Console.WriteLine($"[clamshell {dto.id}] 4 barrenos M3 (radio {fRadioBarreno} mm) restados.");

        // === PASO 5: CORTE EN 2 MITADES por el plano z = midZ ===============
        //  cajaInferior: copia del voxBase con BoolIntersect de la mitad inferior.
        //  cajaSuperior: otra copia con BoolIntersect de la mitad superior.
        //  Las copias se crean con new Voxels(in voxOrigen) ANTES del BoolIntersect
        //  (las booleanas mutan in-place; el original se destruye despues de copiar).
        //
        //  Margen de 5 mm hacia fuera en XYZ para que la caja de corte no
        //  interfiera con la geometria justo en el borde del bbox.

        // Caja de corte inferior: Z de extMin.Z-5 hasta midZ
        Vector3 cajInfMin = new Vector3(extMin.X - 5f, extMin.Y - 5f, extMin.Z - 5f);
        Vector3 cajInfMax = new Vector3(extMax.X + 5f, extMax.Y + 5f, midZ);
        using Mesh mshCajaInf  = Utils.mshCreateCube(Library.oLibrary(), new BBox3(cajInfMin, cajInfMax));
        using Voxels voxCajaInf = new Voxels(mshCajaInf);

        // Caja de corte superior: Z de midZ hasta extMax.Z+5
        Vector3 cajSupMin = new Vector3(extMin.X - 5f, extMin.Y - 5f, midZ);
        Vector3 cajSupMax = new Vector3(extMax.X + 5f, extMax.Y + 5f, extMax.Z + 5f);
        using Mesh mshCajaSup  = Utils.mshCreateCube(Library.oLibrary(), new BBox3(cajSupMin, cajSupMax));
        using Voxels voxCajaSup = new Voxels(mshCajaSup);

        // Copia del protector+orejas-barrenos para cada mitad
        Voxels voxInferior = new Voxels(voxBase);   // copia antes del BoolIntersect
        Voxels voxSuperior = new Voxels(voxBase);   // segunda copia independiente
        voxBase.Dispose();                           // original ya no necesario

        voxInferior.BoolIntersect(voxCajaInf);
        voxSuperior.BoolIntersect(voxCajaSup);

        // === PASO 6: VERIFICACION de volumen > 0 ============================
        voxInferior.CalculateProperties(out float volInf, out BBox3 _);
        voxSuperior.CalculateProperties(out float volSup, out BBox3 _);

        if (volInf <= 0f)
            Console.WriteLine($"[clamshell {dto.id}] ADVERTENCIA: mitad INFERIOR tiene volumen=0. Revisar plano de corte.");
        if (volSup <= 0f)
            Console.WriteLine($"[clamshell {dto.id}] ADVERTENCIA: mitad SUPERIOR tiene volumen=0. Revisar plano de corte.");

        // === PASO 7: EXPORTAR LOS 2 STL (SOLO STL, sin JSON) ===============
        // El sufijo de tipo evita colision de nombres cuando dos disenos distintos
        // (lattice_beams y tpms_gyroid) comparten el mismo campo "id" en sus params.json.
        string strTipoSufijo = string.Equals(dto.TipoGeometria, "tpms_gyroid", StringComparison.OrdinalIgnoreCase)
            ? "gyroid" : "beams";
        string strStlInf = Path.Combine(strOutDir, $"{dto.id}_{strTipoSufijo}_clamshell_inferior.stl");
        string strStlSup = Path.Combine(strOutDir, $"{dto.id}_{strTipoSufijo}_clamshell_superior.stl");

        using (Mesh mshInf = voxInferior.mshAsMesh())
            mshInf.SaveToStlFile(strStlInf);

        using (Mesh mshSup = voxSuperior.mshAsMesh())
            mshSup.SaveToStlFile(strStlSup);

        voxInferior.Dispose();
        voxSuperior.Dispose();

        Console.WriteLine($"[clamshell {dto.id}] INFERIOR -> {strStlInf}  vol={volInf:0.0} mm3");
        Console.WriteLine($"[clamshell {dto.id}] SUPERIOR -> {strStlSup}  vol={volSup:0.0} mm3");
        Console.WriteLine($"[clamshell {dto.id}] Plano de corte Z={midZ:F2} mm");
        Console.WriteLine($"[clamshell {dto.id}] Tornillos M3 en XY: " +
            string.Join(", ", System.Array.ConvertAll(centrosOrejas, c => $"({c.X:F1},{c.Y:F1})")));
    }

    // -----------------------------------------------------------------------
    //  HELPER: dto -> Parametros beams (mismo que ProtectorGenerador.AParametros,
    //  duplicado aqui para no acoplar a un metodo privado del otro modulo)
    // -----------------------------------------------------------------------
    private static ProtectorCrushZone.Parametros AParametros(ProtectorGenerador.ParamsDto dto) => new()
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
}
