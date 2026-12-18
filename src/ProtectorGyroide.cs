// ============================================================================
//  ProtectorGyroide - RUTA B del generador unificado (SRS-2 S6)
//
//  Genera un protector de CubeSat basado en gyroide TPMS con gradiente radial
//  envolvente: espesor de pared CRECE hacia la cavidad (rigido en la piel interna,
//  colapsable en la piel externa). Todas las 6 caras y esquinas quedan cubiertas
//  (gradiente radial, no unidireccional).
//
//  Contrato: requirements/SRS-2_generador_unificado.md  S6, S7, S8, S9
//  Firmas API: documents/firmas_verificadas.md  (ADDENDA SRS-2 -- secciones A y D)
//
//  INVARIANTES:
//   - Todo el codigo geometrico DENTRO de Library.Go (G1).
//   - RenderImplicit se llama UNA sola vez (no dentro de bucles).
//   - Export SOLO STL nativo (mshAsMesh + SaveToStlFile). Sin SaveTo3mfFile.
//   - Sin ScalarField/IImplicit inventados: IImplicit es la interfaz de PicoGK
//     (firmas_verificadas.md SA), fSignedDistance(in Vector3).
//
//  Copyright (c) 2026 Omar Francisco Velazquez Juarez.
//  SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
// ============================================================================

using PicoGK;
using System.Numerics;
using System.IO;
using System.Text.Json;

namespace PicoGKExamples;

// ---------------------------------------------------------------------------
//  IImplicit GYROIDE GRADUADO  (SRS-2 S6.2, firmas_verificadas.md ADDENDA SA y SB)
//
//  Formula gyroide cartesiana transcrita de RawTPMSPatterns.cs (LatticeLibrary):
//    fRaw = sin(s*x)*cos(s*y) + sin(s*y)*cos(s*z) + sin(s*z)*cos(s*x)
//    s    = 2PI / fTamCelda
//  Nivel-set para espesor de pared w (FullWallLogic / SplittingLogic.cs):
//    solido  <=>  |fRaw| <= 0.5*w
//    devolver  |fRaw| - 0.5*w   (negativo = solido, positivo = vacio)
//
//  Gradiente de espesor (SRS-2 S6.1):
//    d(p) = 1 - distancia_a_cavidad(p) / fGrosor,  recortado [0,1]
//    d=1 rigido junto a la cavidad;  d=0 colapsable en la piel externa.
//  NOTA sobre S6.1: el SRS-2 es ambiguo en el signo de d(). Se sigue la
//  semantica coherente del SRS-1 ("Profundidad"): espesor CRECE hacia la cavidad.
//  Esto implica d = 1 - dist/fGrosor (no dist/fGrosor); la nota explicita figura
//  tambien en firmas_verificadas.md ADDENDA SB.
// ---------------------------------------------------------------------------

/// <summary>
/// Gyroide TPMS cartesiano con espesor de pared graduado radialmente.
/// Implementa <see cref="IImplicit"/> (firmas_verificadas.md ADDENDA SA).
/// NO depende de LatticeLibrary (no existe NuGet). La formula es transcripcion
/// VERIFICADA de RawTPMSPatterns.cs + SplittingLogic.cs (LatticeLibrary).
/// </summary>
public sealed class ImplicitGyroidGraded : IImplicit
{
    private readonly float fTamCelda;    // mm - unit size del gyroide
    private readonly float fEspExt;      // mm - espesor de pared en la piel externa (colapsable)
    private readonly float fEspInt;      // mm - espesor de pared en la piel interna (rigido)
    private readonly float fGrosor;      // mm - grosor total del protector (normalizacion de d)
    private readonly Vector3 vecCavMin;  // mm - esquina min de la cavidad del CubeSat
    private readonly Vector3 vecCavMax;  // mm - esquina max de la cavidad del CubeSat

    /// <param name="fTamCeldaMM">Tamano de celda del gyroide (unit size, mm).</param>
    /// <param name="fEspExtMM">Espesor de pared externo / colapsable (mm).</param>
    /// <param name="fEspIntMM">Espesor de pared interno / rigido (mm).</param>
    /// <param name="fGrosorMM">Grosor total del protector (mm); normaliza la profundidad.</param>
    /// <param name="vecCavMinMM">Esquina minima de la cavidad del CubeSat (mm).</param>
    /// <param name="vecCavMaxMM">Esquina maxima de la cavidad del CubeSat (mm).</param>
    public ImplicitGyroidGraded(
        float   fTamCeldaMM,
        float   fEspExtMM,
        float   fEspIntMM,
        float   fGrosorMM,
        Vector3 vecCavMinMM,
        Vector3 vecCavMaxMM)
    {
        fTamCelda = fTamCeldaMM;
        fEspExt   = fEspExtMM;
        fEspInt   = fEspIntMM;
        fGrosor   = fGrosorMM;
        vecCavMin = vecCavMinMM;
        vecCavMax = vecCavMaxMM;
    }

    /// <summary>
    /// Distancia con signo del gyroide graduado. Negativo = dentro del solido TPMS.
    /// Firma verificada: <c>public abstract float fSignedDistance(in Vector3 vec)</c>
    /// (firmas_verificadas.md ADDENDA SA, IImplicit).
    /// </summary>
    public float fSignedDistance(in Vector3 vec)
    {
        // --- 1. Formula gyroide cartesiana (RawTPMSPatterns.cs, LatticeLibrary) ---
        float s    = 2f * MathF.PI / fTamCelda;
        float fRaw = MathF.Sin(s * vec.X) * MathF.Cos(s * vec.Y)
                   + MathF.Sin(s * vec.Y) * MathF.Cos(s * vec.Z)
                   + MathF.Sin(s * vec.Z) * MathF.Cos(s * vec.X);

        // --- 2. Distancia al paralelepipedo de la cavidad (SDF de caja) ---
        //    q[i] = max(cavMin[i] - vec[i],  vec[i] - cavMax[i])  (>0 fuera, <=0 dentro)
        //    dist = longitud de la parte positiva de q (0 si vec esta dentro de la caja)
        Vector3 vecQ = Vector3.Max(vecCavMin - vec, vec - vecCavMax);
        float   fDistToCav = Vector3.Max(vecQ, Vector3.Zero).Length();
        //    fDistToCav = 0 si el punto esta dentro o en la pared de la cavidad
        //    fDistToCav > 0 en la banda protectora; crece hacia la piel externa

        // --- 3. Profundidad normalizada d en [0,1] (semantica SRS-1/SRS-2 S6.1) ---
        //    d=1 junto a la cavidad (rigido), d=0 en la piel externa (colapsable)
        float fD = Math.Clamp(1f - fDistToCav / fGrosor, 0f, 1f);

        // --- 4. Espesor local interpolado (FullWallLogic / SplittingLogic.cs) ---
        float fEsp = float.Lerp(fEspExt, fEspInt, fD);

        // --- 5. Nivel-set: solido <=> distancia_fisica <= 0.5*fEsp ---
        //
        // fRaw es ADIMENSIONAL (suma de 3 terminos sin*cos, rango aprox [-1.5, 1.5]).
        // Para obtener una distancia FISICA en mm al muro del gyroide, hay que dividir
        // por el gradiente |∇fRaw|. En el muro del gyroide (zero set), |∇fRaw| ≈ s * sqrt(2),
        // pero s solo (sin el sqrt(2)) da la aproximacion estandar usada en la literatura
        // (el factor sqrt(2) queda absorbido como factor de calibracion del espesor nominal):
        //
        //   d_fisica(p) ≈ |fRaw(p)| / s        [mm]
        //
        // El criterio de espesor correcto es:  d_fisica <= 0.5 * fEsp  (fEsp en mm)
        //   => |fRaw| / s  <= 0.5 * fEsp
        //   => devolver  |fRaw| / s - 0.5 * fEsp    (negativo = solido, positivo = vacio)
        //
        // Con la formula ERRADA (|fRaw| - 0.5*fEsp), fEsp en mm (1.8–3.1) se comparaba
        // contra fRaw adimensional (max ~1.5): el umbral 0.5*3.13 = 1.565 capturo ~100%
        // del campo como solido -> gyroide 97% denso en vez del 30-50% TPMS esperado.
        //
        // Con la formula CORRECTA, la fraccion solida es ~30-55% (confirmado empiricamente
        // con el diagnostico gyroide-diag y calculo de gradiente en Python, 2026-06-23).
        return MathF.Abs(fRaw) / s - 0.5f * fEsp;
    }
}

// ---------------------------------------------------------------------------
//  GENERADOR DE LA RUTA B  (se invoca desde Library.Go -- G1)
// ---------------------------------------------------------------------------

/// <summary>
/// Genera la geometria de la ruta B (gyroide TPMS) del generador unificado SRS-2.
/// Debe invocarse DENTRO de <c>Library.Go</c> (G1): usa <c>new Voxels()</c> y
/// <c>Utils.mshCreateCube</c> que requieren la libreria global activa.
/// </summary>
public static class ProtectorGyroide
{
    private static readonly JsonSerializerOptions s_jsonOpts = new()
    {
        WriteIndented = true,
        PropertyNameCaseInsensitive = true
    };

    // -----------------------------------------------------------------------
    //  VALIDACIONES ABORTANTES -- RUTA B (SRS-2 S8, guardrails ruta B)
    // -----------------------------------------------------------------------

    /// <summary>
    /// Valida los parametros de la ruta B. Lanza <see cref="ArgumentException"/>
    /// con mensaje claro si se viola cualquier guardrail de la ruta B (SRS-2 S8).
    /// Patron identico a <see cref="ProtectorCrushZone.ValidarEntradas"/>.
    /// </summary>
    public static void ValidarEntradasGyroide(ProtectorGenerador.ParamsDto dto)
    {
        // Guardrail B1: EspesorParedExterior < EspesorParedInterior (gradiente monotono)
        if (!(dto.EspesorParedExterior < dto.EspesorParedInterior))
            throw new ArgumentException(
                $"Guardrail B1 violado: EspesorParedExterior ({dto.EspesorParedExterior}mm) " +
                $"debe ser < EspesorParedInterior ({dto.EspesorParedInterior}mm). " +
                $"La pared externa (colapsable) debe ser mas delgada que la interna (rigida).");

        // Guardrail B2: EspesorParedExterior >= DiametroBoquilla (imprimibilidad de la pared delgada)
        if (dto.EspesorParedExterior < dto.DiametroBoquilla)
            throw new ArgumentException(
                $"Guardrail B2 violado: EspesorParedExterior ({dto.EspesorParedExterior}mm) " +
                $"< DiametroBoquilla ({dto.DiametroBoquilla}mm). " +
                $"La pared mas delgada no es imprimible. Aumentar EspesorParedExterior a >= {dto.DiametroBoquilla}mm.");

        // Guardrail B3: ResolucionVoxel <= EspesorParedExterior/3 (pared delgada necesita >=3 voxeles)
        if (dto.ResolucionVoxel > dto.EspesorParedExterior / 3f)
            throw new ArgumentException(
                $"Guardrail B3 violado: ResolucionVoxel ({dto.ResolucionVoxel}mm) debe ser " +
                $"<= EspesorParedExterior/3 ({dto.EspesorParedExterior / 3f:0.000}mm). " +
                $"La pared mas delgada debe tener al menos 3 voxeles de anchura.");

        // Sanidad de dominio basica
        if (dto.GrosorProtector <= 0f)
            throw new ArgumentException("GrosorProtector debe ser > 0.");
        if (dto.TamanoCeldaGyroid <= 0f)
            throw new ArgumentException("TamanoCeldaGyroid debe ser > 0.");
        if (dto.DimensionesCaja == null || dto.DimensionesCaja.Length < 3 ||
            dto.DimensionesCaja[0] <= 0f || dto.DimensionesCaja[1] <= 0f || dto.DimensionesCaja[2] <= 0f)
            throw new ArgumentException("DimensionesCaja deben ser > 0 en cada eje.");
        if (dto.PasoMallaVolumen <= 0f)
            throw new ArgumentException("PasoMallaVolumen debe ser > 0.");
    }

    // -----------------------------------------------------------------------
    //  CONSTRUCTOR DE VOXELS PURO (sin I/O) -- reutilizable por ProtectorClamshell
    // -----------------------------------------------------------------------

    /// <summary>
    /// Construye el Voxels del gyroide sin escribir ningun archivo ni reporte.
    /// DEBE invocarse dentro de Library.Go (G1). El llamador es responsable de
    /// liberar el Voxels devuelto (using o Dispose).
    /// Refactor minimo: extrae la logica de construccion geometrica de GenerarGyroide
    /// para que ProtectorClamshell pueda reutilizarla sin efectos secundarios de I/O.
    /// </summary>
    /// <param name="dto">Parametros del individuo (ruta B).</param>
    /// <returns>Voxels del gyroide confinado a la cascara protectora.</returns>
    public static Voxels ConstruirVoxels(ProtectorGenerador.ParamsDto dto)
    {
        ValidarEntradasGyroide(dto);

        Vector3 vecDim    = new Vector3(dto.DimensionesCaja[0], dto.DimensionesCaja[1], dto.DimensionesCaja[2]);
        float   fG        = dto.GrosorProtector;
        Vector3 vecExtMin = Vector3.Zero;
        Vector3 vecExtMax = vecDim + new Vector3(2f * fG);
        Vector3 vecCavMin = new Vector3(fG);
        Vector3 vecCavMax = vecCavMin + vecDim;

        // Cascara solida: exterior menos cavidad
        Voxels voxOuter = new Voxels(Utils.mshCreateCube(Library.oLibrary(), new BBox3(vecExtMin, vecExtMax)));
        Voxels voxCav   = new Voxels(Utils.mshCreateCube(Library.oLibrary(), new BBox3(vecCavMin,  vecCavMax)));
        voxOuter.BoolSubtract(voxCav);
        voxCav.Dispose();

        // Render del gyroide UNA sola vez (G6 ruta B)
        var gyroide = new ImplicitGyroidGraded(
            fTamCeldaMM: dto.TamanoCeldaGyroid,
            fEspExtMM:   dto.EspesorParedExterior,
            fEspIntMM:   dto.EspesorParedInterior,
            fGrosorMM:   dto.GrosorProtector,
            vecCavMinMM: vecCavMin,
            vecCavMaxMM: vecCavMax);

        Voxels voxGy = new Voxels();
        voxGy.RenderImplicit(gyroide, new BBox3(vecExtMin, vecExtMax));
        voxGy.BoolIntersect(voxOuter);
        voxOuter.Dispose();

        return voxGy;
    }

    // -----------------------------------------------------------------------
    //  GENERADOR PRINCIPAL -- DENTRO de Library.Go (G1)
    // -----------------------------------------------------------------------

    // -----------------------------------------------------------------------
    //  HELPER: volumen por ocupación bIsInside (fix #2 bug cáscara hueca)
    //
    //  CalculateProperties hace Voxels→Mesh→Voxels internamente. Para gyroides
    //  de pared gruesa (cáscaras huecas), rellena la cavidad y devuelve el
    //  volumen exterior - cavidad_SDF, inflando el resultado en ~el volumen
    //  de la cavidad. Evidencia: rodilla fix#1 reportaba 2,096,092 mm³ pero
    //  la banda física es solo ~998,222 mm³ (cavidad 1U = 105×105×118.5 mm).
    //
    //  Solución: muestrear bIsInside sobre una rejilla regular de paso fino
    //  fPasoVol (≈2.0 mm) cubriendo el BBox exterior. El conteo × (paso³) da
    //  el volumen correcto, acotado por la banda, para gyroides porosos Y macizos.
    //
    //  SEPARACIÓN deliberada: este helper usa fPasoVol=2mm (volumen para masa).
    //  MuestrearVolumeGrid se sigue llamando con PasoMallaVolumen=5.5mm (SfePy).
    //  Los dos muestreos son independientes; no se mezclan.
    // -----------------------------------------------------------------------

    /// <summary>
    /// Calcula el volumen del gyroide por conteo de ocupación bIsInside sobre
    /// una rejilla regular de paso <paramref name="fPasoVol"/> mm.
    /// DEBE invocarse dentro de Library.Go (usa vox.bIsInside — G1).
    /// </summary>
    /// <param name="vox">Voxels del gyroide ya construido.</param>
    /// <param name="vecExtMin">Esquina mínima del dominio exterior (mm).</param>
    /// <param name="vecExtMax">Esquina máxima del dominio exterior (mm).</param>
    /// <param name="fPasoVol">Paso de la rejilla de muestreo (mm). Default 2.0 mm.</param>
    /// <returns>Volumen estimado en mm³ (conteo_ocupados × fPasoVol³).</returns>
    private static float VolumenPorOcupacion(
        Voxels  vox,
        Vector3 vecExtMin,
        Vector3 vecExtMax,
        float   fPasoVol = 2.0f)
    {
        int nX = (int)MathF.Ceiling((vecExtMax.X - vecExtMin.X) / fPasoVol);
        int nY = (int)MathF.Ceiling((vecExtMax.Y - vecExtMin.Y) / fPasoVol);
        int nZ = (int)MathF.Ceiling((vecExtMax.Z - vecExtMin.Z) / fPasoVol);

        long nOcupados = 0;
        for (int i = 0; i < nX; i++)
        for (int j = 0; j < nY; j++)
        for (int k = 0; k < nZ; k++)
        {
            Vector3 vecCentro = new Vector3(
                vecExtMin.X + (i + 0.5f) * fPasoVol,
                vecExtMin.Y + (j + 0.5f) * fPasoVol,
                vecExtMin.Z + (k + 0.5f) * fPasoVol);
            if (vox.bIsInside(vecCentro))
                nOcupados++;
        }
        return nOcupados * (fPasoVol * fPasoVol * fPasoVol);
    }

    /// <summary>
    /// Genera la geometria gyroide, el STL opcional y la malla de volumen para SfePy.
    /// Escribe geometry_report y volume_grid. DEBE invocarse dentro de Library.Go.
    /// </summary>
    /// <param name="dto">Parametros del individuo (campos de ruta B con defaults compatibles ruta A).</param>
    /// <param name="strOutDir">Directorio de salida.</param>
    /// <returns>true si la generacion fue exitosa; false si fallo un guardrail.</returns>
    public static bool GenerarGyroide(ProtectorGenerador.ParamsDto dto, string strOutDir)
    {
        Directory.CreateDirectory(strOutDir);
        string strRep = Path.Combine(strOutDir, $"geometry_report_{dto.id}.json");

        var sw = System.Diagnostics.Stopwatch.StartNew();

        try
        {
            // Construye el Voxels del gyroide (logica extraida en ConstruirVoxels para reutilizacion).
            Voxels voxGy = ConstruirVoxels(dto);

            sw.Stop();
            long msRender = sw.ElapsedMilliseconds;

            // Dominio exterior (necesario para VolumenPorOcupacion y MuestrearVolumeGrid)
            Vector3 vecDimPre = new Vector3(dto.DimensionesCaja[0], dto.DimensionesCaja[1], dto.DimensionesCaja[2]);
            float   fGPre     = dto.GrosorProtector;
            Vector3 vecExtMinPre = Vector3.Zero;
            Vector3 vecExtMaxPre = vecDimPre + new Vector3(2f * fGPre);

            // === VOLUMEN POR OCUPACION (fix #2: reemplaza CalculateProperties) ========
            //
            // CalculateProperties infla el volumen de gyroides de pared gruesa/cascaras
            // huecas porque el pipeline interno Voxels->Mesh->Voxels rellena la cavidad.
            // Evidencia: rodilla fix#1 reportaba 2,096,092 mm3 vs banda fisica ~998,222 mm3.
            //
            // Se usa un paso fino de 2.0 mm (independiente de PasoMallaVolumen=5.5mm de SfePy).
            // Costo extra: ~(64x64x72) / nOcupados * t_bIsInside ≈ 1-2 s/individuo.
            const float fPasoVolumen = 2.0f;
            var swVol = System.Diagnostics.Stopwatch.StartNew();
            float fVolumenMM3 = VolumenPorOcupacion(voxGy, vecExtMinPre, vecExtMaxPre, fPasoVolumen);
            swVol.Stop();
            long msVolumen = swVol.ElapsedMilliseconds;

            // === STL (opcional) ==========================================
            string? strStl = null;
            if (dto.ExportarStl)
            {
                strStl = Path.Combine(strOutDir, $"{dto.id}.stl");
                using Mesh msh = voxGy.mshAsMesh();
                msh.SaveToStlFile(strStl);
            }

            // === MALLA DE VOLUMEN PARA SfePy (RFC S4.3-a) ================
            // Usa PasoMallaVolumen (5.5mm para 1U) — INDEPENDIENTE del paso de volumen (2mm).
            var (strVolGridReal, nCeldas) = ProtectorGenerador.MuestrearVolumeGrid(
                vox:       voxGy,
                vecBoxMin: vecExtMinPre,
                vecBoxMax: vecExtMaxPre,
                fPaso:     dto.PasoMallaVolumen,
                strId:     dto.id,
                strTipo:   "tpms_gyroid",
                strOutDir: strOutDir);

            // === REPORTE =================================================
            File.WriteAllText(strRep, JsonSerializer.Serialize(new
            {
                id               = dto.id,
                TipoGeometria    = dto.TipoGeometria,
                ok               = true,
                volumen_mm3      = fVolumenMM3,
                volumen_metodo   = $"bIsInside_ocupacion_{fPasoVolumen}mm",
                ruta_stl         = strStl,
                ruta_volume_grid = strVolGridReal,
                n_celdas_volumen = nCeldas,
                ms_render        = msRender,
                ms_volumen       = msVolumen
            }, s_jsonOpts));

            Console.WriteLine($"[gyroide {dto.id}] OK  vol={fVolumenMM3:0.0} mm3 (bIsInside@{fPasoVolumen}mm, {msVolumen}ms)  " +
                              $"celdas_vol={nCeldas}  t_render={msRender} ms  " +
                              $"(TPMS muestrea TODO el dominio a resolucion de voxel: " +
                              $"costo >>  ruta A de beams)");

            voxGy.Dispose();
            return true;
        }
        catch (Exception e)
        {
            sw.Stop();
            File.WriteAllText(strRep, JsonSerializer.Serialize(new
            {
                id    = dto.id,
                ok    = false,
                error = e.Message
            }, s_jsonOpts));
            Console.WriteLine($"[gyroide {dto.id}] INVALIDO: {e.Message}");
            return false;
        }
    }
}
