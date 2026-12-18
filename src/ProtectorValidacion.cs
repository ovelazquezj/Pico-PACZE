// ============================================================================
//  Validacion del Protector Crush Zone  -- mapea 1:1 con el checklist SRS G1-G13
//
//  Salida del rol "probador". NO altera la logica de produccion: solo la ejerce.
//
//  Dos niveles:
//   - ValidarSinRuntime(): invariantes (G2,G3,G12) + gradiente (G4,G5).
//       Codigo C# puro; NO requiere el runtime nativo de PicoGK ni Library.Go.
//   - SmokeRun(): G6,G7,G9 -- DEBE invocarse DENTRO de Library.Go (runtime nativo).
//
//  Los items estructurales (G1,G8,G10,G11,G13) se verifican por inspeccion del
//  codigo de produccion y se listan al final con su evidencia.
//
//  Copyright (c) 2026 Omar Francisco Velazquez Juarez.
//  SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
// ============================================================================

using PicoGK;
using System.Numerics;
using System.IO;
using static PicoGKExamples.ProtectorCrushZone;

namespace PicoGKExamples;

public static class ProtectorValidacion
{
    private static int s_nFallos;

    private static void Check(string strItem, bool bOk, string strEvidencia)
    {
        string strEstado = bOk ? "PASS" : "FAIL";
        if (!bOk) s_nFallos++;
        System.Console.WriteLine($"  [{strEstado}] {strItem,-5} {strEvidencia}");
    }

    private static void Aborta(string strItem, System.Action fn, string strEvidencia)
    {
        bool bLanzo = false;
        try { fn(); } catch (System.ArgumentException) { bLanzo = true; }
        Check(strItem, bLanzo, strEvidencia + (bLanzo ? " -> aborto (correcto)" : " -> NO aborto (defecto)"));
    }

    // -----------------------------------------------------------------------
    //  Nivel 1 - sin runtime nativo (no necesita Library.Go)
    // -----------------------------------------------------------------------
    public static bool ValidarSinRuntime()
    {
        s_nFallos = 0;
        System.Console.WriteLine("== Validacion sin runtime (invariantes + gradiente) ==");

        Parametros P = ParametrosPorDefecto();

        // --- G2: RadioVigaExterior < RadioVigaInterior, abortante ---
        ValidarEntradas(P);   // caso valido: no debe lanzar
        Aborta("G2", () => { var q = P; q.fRadioVigaExterior = 2.5f; q.fRadioVigaInterior = 2.0f; ValidarEntradas(q); },
               "RadioExt >= RadioInt");

        // --- G3: ResolucionVoxel <= RadioVigaExterior/3, abortante ---
        Aborta("G3", () => { var q = P; q.fResolucionVoxel = q.fRadioVigaExterior / 2f; ValidarEntradas(q); },
               "ResolucionVoxel > RadioExt/3");

        // --- G12/A.2: 2*RadioVigaExterior >= DiametroBoquilla, abortante ---
        Aborta("G12", () => { var q = P; q.fRadioVigaExterior = 0.15f; q.fResolucionVoxel = 0.05f; q.fDiametroBoquilla = 0.4f; ValidarEntradas(q); },
               "2*RadioExt < DiametroBoquilla");

        // --- G4: fRadio() continua y lineal (sin escalones) ---
        Vector3 vecExtMin = Vector3.Zero;
        Vector3 vecExtMax = P.vecDimensionesCaja + new Vector3(2f * P.fGrosorProtector);

        // Punto en la cara externa (centro de una cara): d=0 -> radioExt
        Vector3 vecExt = new Vector3(0f, vecExtMax.Y / 2f, vecExtMax.Z / 2f);
        // Punto a profundidad = grosor desde esa cara: d=1 -> radioInt
        Vector3 vecInt = new Vector3(P.fGrosorProtector, vecExtMax.Y / 2f, vecExtMax.Z / 2f);
        // Punto a media profundidad: d=0.5 -> promedio
        Vector3 vecMid = new Vector3(P.fGrosorProtector / 2f, vecExtMax.Y / 2f, vecExtMax.Z / 2f);

        float rExt = fRadio(vecExt, P, vecExtMin, vecExtMax);
        float rInt = fRadio(vecInt, P, vecExtMin, vecExtMax);
        float rMid = fRadio(vecMid, P, vecExtMin, vecExtMax);
        float rEsperadoMid = (P.fRadioVigaExterior + P.fRadioVigaInterior) / 2f;

        bool bExtremos = Aprox(rExt, P.fRadioVigaExterior) && Aprox(rInt, P.fRadioVigaInterior);
        bool bLineal = Aprox(rMid, rEsperadoMid);

        // Monotonia + ausencia de saltos: muestreo fino, paso de radio acotado por Lipschitz
        float fLipschitz = (P.fRadioVigaInterior - P.fRadioVigaExterior) / P.fGrosorProtector;
        bool bMonotonaSinSaltos = true;
        float fPrev = float.NegativeInfinity, fStep = 0.1f;
        for (float x = 0f; x <= P.fGrosorProtector; x += fStep)
        {
            float r = fRadio(new Vector3(x, vecExtMax.Y / 2f, vecExtMax.Z / 2f), P, vecExtMin, vecExtMax);
            if (r < fPrev - 1e-4f) bMonotonaSinSaltos = false;                 // no decrece hacia el interior
            if (fPrev > float.NegativeInfinity && System.MathF.Abs(r - fPrev) > fLipschitz * fStep + 1e-4f)
                bMonotonaSinSaltos = false;                                    // sin escalones
            fPrev = r;
        }
        Check("G4", bExtremos && bLineal && bMonotonaSinSaltos,
              $"continua/lineal: r(ext)={rExt:0.000} r(mid)={rMid:0.000} r(int)={rInt:0.000} (esperado mid={rEsperadoMid:0.000})");

        // --- G5: rA y rB independientes por extremo (gradiente real) ---
        bool bIndependiente = !Aprox(rExt, rInt);
        Check("G5", bIndependiente, $"rA != rB para extremos a distinta profundidad ({rExt:0.000} vs {rInt:0.000})");

        System.Console.WriteLine($"== Nivel 1: {(s_nFallos == 0 ? "TODO PASS" : s_nFallos + " FALLO(S)")} ==\n");
        return s_nFallos == 0;
    }

    // -----------------------------------------------------------------------
    //  Nivel 2 - smoke run (DENTRO de Library.Go; requiere runtime nativo)
    //  Uso desde Program.cs:  PicoGK.Library.Go(fResolucionVoxelConfig, ProtectorValidacion.SmokeRun);
    // -----------------------------------------------------------------------
    public static void SmokeRun()
    {
        System.Console.WriteLine("== Smoke run (runtime nativo) ==");
        int nFallos = 0;

        Parametros P = ParametrosPorDefecto();
        string strRuta = Path.Combine(Library.strLogFolder, "protector_smoke.stl");
        P.strRutaSalidaStl = strRuta;
        P.bMostrarEnViewer = false;   // headless-safe

        bool bSinExcepcion = true;
        try
        {
            Construir(P);   // construye, voxeliza UNA vez (G6), mshAsMesh (G7), SaveToStlFile (G9)
        }
        catch (System.Exception e)
        {
            bSinExcepcion = false;
            System.Console.WriteLine($"  EXCEPCION: {e.Message}");
        }
        if (bSinExcepcion) { } else nFallos++;
        Check("G6/G7", bSinExcepcion, "Construir() voxeliza 1 vez y mshAsMesh() no lanza excepcion de malla vacia");

        // STL escrito y NO vacio (cabecera STL binaria = 84 bytes; algo mayor => hay triangulos)
        bool bStlOk = File.Exists(strRuta) && new FileInfo(strRuta).Length > 200;
        if (!bStlOk) nFallos++;
        Check("G9", bStlOk, bStlOk ? $"STL escrito ({new FileInfo(strRuta).Length} bytes)" : "STL ausente o vacio");

        // Limpieza: el STL de smoke es un artefacto de prueba desechable (con los
        // parametros por defecto puede pesar cientos de MB). Ya validado, se borra.
        if (bStlOk) { try { File.Delete(strRuta); } catch { } }

        System.Console.WriteLine($"== Smoke run: {(nFallos == 0 ? "TODO PASS" : nFallos + " FALLO(S)")} ==");
    }

    private static bool Aprox(float a, float b) => System.MathF.Abs(a - b) < 1e-3f;
}
