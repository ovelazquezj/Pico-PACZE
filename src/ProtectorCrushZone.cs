// ============================================================================
//  Programmable Asymmetric Crush Zone Enclosure
//  Protector perimetral con gradiente de rigidez unidireccional (PicoGK / C#)
//
//  Contrato: requirements/SRS_protector_picogk.md  (FUNCIONES 1-5, guardrails G1-G13, Adenda A)
//  Firmas API: documents/firmas_verificadas.md  (verificadas contra leap71/PicoGK main)
//  Salida: STL.  3MF fuera de alcance (conversion externa en el slicer).
//
//  Copyright (c) 2026 Omar Francisco Velazquez Juarez.
//  SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
// ============================================================================

using PicoGK;
using System.Numerics;
using System.IO;
using System.Collections.Generic;

namespace PicoGKExamples;

/// <summary>
/// Genera una banda lattice de vigas cuyo radio interpola LINEALMENTE desde
/// RadioVigaExterior (cara externa, baja rigidez / colapsable) hasta
/// RadioVigaInterior (cara interna, alta rigidez), en funcion de la profundidad
/// perpendicular dentro de la banda protectora. Voxeliza UNA vez y exporta STL.
/// </summary>
public static class ProtectorCrushZone
{
    // -----------------------------------------------------------------------
    //  ESQUEMA DE ENTRADA  (SRS S2 + Adenda A)
    // -----------------------------------------------------------------------
    public struct Parametros
    {
        public Vector3 vecDimensionesCaja;   // mm  - dimensiones interiores X,Y,Z de la caja a proteger
        public float   fGrosorProtector;     // mm  - espesor radial de la banda protectora
        public float   fRadioVigaExterior;   // mm  - radio MINIMO de viga (cara externa, colapsable)
        public float   fRadioVigaInterior;   // mm  - radio MAXIMO de viga (cara interna, rigida)
        public float   fPasoCelda;           // mm  - distancia entre nodos de la rejilla de beams
        public float   fResolucionVoxel;     // mm  - DEBE coincidir con el 1er arg de Library.Go
        public string  strRutaSalidaStl;     // ruta del .stl (vacio => Library.strLogFolder/protector.stl)
        public bool    bMostrarEnViewer;     // A.1 - si true, anade al viewer GLFW. Headless => false
        public float   fDiametroBoquilla;    // mm  - A.2 - diametro de boquilla de la impresora
        public bool    bIncluirDiagonales;   // conectividad diagonal opcional (SRS F3, "opcional")
        public string  strTopologia;         // RFC-002: ortogonal|diag_cara|diag_cuerpo|octet
        public string  strFormaMacro;        // RFC-002: caja|cilindro|esfera|prisma
        public int     nLadosPrisma;         // RFC-002 (prisma): N lados de la seccion (3=triangulo, 5=pentagono, 6=hexagono...)
        public float   fFactorNodo;          // RFC-002 (nodos): esfera en cada nodo = factor * radio de viga incidente (0=off, junta ortogonal "cuadrada"; ~1.3-1.6 redondea la junta)
    }

    /// <summary>Configuracion por defecto. Satisface todas las invariantes (G2,G3,G12).</summary>
    public static Parametros ParametrosPorDefecto() => new Parametros
    {
        vecDimensionesCaja = new Vector3(40f, 30f, 20f),
        fGrosorProtector   = 12.0f,
        fRadioVigaExterior = 0.6f,   // 2*0.6 = 1.2mm >= boquilla 0.4 (G12) y >= 1.5x (no fragil)
        fRadioVigaInterior = 2.0f,   // > exterior (G2)
        fPasoCelda         = 4.0f,
        fResolucionVoxel   = 0.2f,   // <= 0.6/3 = 0.2 (G3)
        strRutaSalidaStl   = "",
        bMostrarEnViewer   = false,  // headless-safe por defecto (G11)
        fDiametroBoquilla  = 0.4f,
        bIncluirDiagonales = false,
        strTopologia       = "ortogonal",   // RFC-002
        strFormaMacro      = "caja",         // RFC-002
        nLadosPrisma       = 6,              // RFC-002 (solo aplica si strFormaMacro=prisma)
        fFactorNodo        = 0f              // RFC-002 (sin esfera de nodo: junta ortogonal por defecto)
    };

    /// <summary>
    /// Resolucion de voxel que Program.cs DEBE pasar a Library.Go para que
    /// coincida con fResolucionVoxel del esquema (runbook S2, guardrail G3).
    /// </summary>
    public static float fResolucionVoxelConfig => ParametrosPorDefecto().fResolucionVoxel;

    /// <summary>
    /// Perfil "imprimible / manejable": produce una malla MUCHO mas ligera que la de
    /// ParametrosPorDefecto. El voxel mas grueso (0.5mm) reduce los triangulos de forma
    /// cuadratica; para respetar G3 (voxel &lt;= radioExt/3) el radio exterior sube a 1.5mm.
    /// Celda mas amplia = menos vigas. El gradiente de rigidez se mantiene intacto.
    /// </summary>
    public static Parametros ParametrosImprimibles() => new Parametros
    {
        vecDimensionesCaja = new Vector3(40f, 30f, 20f),
        fGrosorProtector   = 10.0f,
        fRadioVigaExterior = 1.5f,   // 2*1.5 = 3.0mm >> boquilla 0.4 (G12); voxel 0.5 <= 1.5/3 (G3)
        fRadioVigaInterior = 3.0f,   // > exterior (G2)
        fPasoCelda         = 8.0f,   // celda amplia -> pocas vigas
        fResolucionVoxel   = 0.5f,   // <= 1.5/3 = 0.5 (G3)
        strRutaSalidaStl   = "",
        bMostrarEnViewer   = false,
        fDiametroBoquilla  = 0.4f,
        bIncluirDiagonales = false,
        strTopologia       = "ortogonal",
        strFormaMacro      = "caja",
        nLadosPrisma       = 6,
        fFactorNodo        = 0f
    };

    // -----------------------------------------------------------------------
    //  GRAFO DE LA LATTICE  (topologia para el frame-FEM, RFC-001 opcion (a))
    // -----------------------------------------------------------------------
    /// <summary>
    /// Captura nodos, vigas y radios por extremo durante el poblado de la lattice.
    /// Lo consume el evaluador Python (PyNite) sin reconstruir la topologia (evita
    /// la opcion (b) "fragil" del RFC). Indices de viga refieren a la lista de nodos.
    /// </summary>
    public sealed class LatticeGraph
    {
        public List<float[]> Nodos  { get; } = new();   // [x,y,z] en mm
        public List<int[]>   Vigas  { get; } = new();    // [iNodoA, iNodoB]
        public List<float>   RadioA { get; } = new();    // radio en el extremo A (mm)
        public List<float>   RadioB { get; } = new();    // radio en el extremo B (mm)
    }

    // -----------------------------------------------------------------------
    //  ENTRY POINT  (lo invoca Library.Go; ThreadStart-compatible)  -- G1
    // -----------------------------------------------------------------------
    public static void Run() => Construir(ParametrosPorDefecto());

    /// <summary>
    /// Construye la lattice y la voxeliza UNA vez (G6). Si <paramref name="graph"/> no es
    /// null, captura nodos/vigas/radios para alimentar el frame-FEM (RFC-001). Debe
    /// invocarse dentro de Library.Go. NO escribe STL ni toca el viewer.
    /// </summary>
    /// <summary>
    /// Calcula el grafo de la lattice (nodos+vigas+radios) en C# PURO, SIN PicoGK ni
    /// Library.Go. Lo usa el bucle de optimizacion (rapido, sin voxelizar). Valida G2/G3/G12.
    /// </summary>
    public static LatticeGraph CalcularGrafo(Parametros P)
    {
        // === Validaciones abortantes (G2, G3, G12/A.2) ===
        ValidarEntradas(P);

        // === FUNCION 1 - dominio y caja base ===
        Vector3 extMin = Vector3.Zero;
        Vector3 extMax = P.vecDimensionesCaja + new Vector3(2f * P.fGrosorProtector);
        Vector3 cavMin = new Vector3(P.fGrosorProtector);
        Vector3 cavMax = cavMin + P.vecDimensionesCaja;

        var graph = new LatticeGraph();
        // delegados ANALITICOS (C# puro): banda y radio segun la forma macro
        PoblarGrafo(P, extMin, extMax,
            p => EnBanda(p, P, extMin, extMax, cavMin, cavMax),
            p => fRadio(p, P, extMin, extMax),
            graph);
        return graph;
    }

    /// <summary>
    /// Grafo para FORMA = malla arbitraria (RFC-002 §4). USA PicoGK: la banda se prueba
    /// con bIsInside(voxBanda) y el gradiente con la distancia a la superficie del objeto.
    /// Debe invocarse DENTRO de Library.Go. voxBanda = (objeto + grosor) MENOS objeto.
    /// </summary>
    public static LatticeGraph CalcularGrafoMalla(Parametros P, Voxels voxObjeto, Voxels voxBanda)
    {
        ValidarEntradas(P);
        voxBanda.CalculateProperties(out _, out BBox3 bb);
        Vector3 extMin = bb.vecMin;
        Vector3 extMax = bb.vecMax;
        float g = P.fGrosorProtector, rExt = P.fRadioVigaExterior, rInt = P.fRadioVigaInterior;

        var graph = new LatticeGraph();
        PoblarGrafo(P, extMin, extMax,
            p => voxBanda.bIsInside(p),                       // en banda = dentro del solido banda
            p =>                                              // gradiente: distancia a la superficie del objeto
            {
                float dObj = voxObjeto.bClosestPointOnSurface(p, out Vector3 sp) ? (p - sp).Length() : g;
                float depth = System.Math.Clamp((g - dObj) / g, 0f, 1f);   // 0 exterior, 1 junto al objeto
                return rExt + (rInt - rExt) * depth;
            },
            graph);
        return graph;
    }

    /// <summary>
    /// Construye la lattice y la voxeliza UNA vez (G6). Debe invocarse DENTRO de Library.Go.
    /// Reproduce el grafo (unica fuente de la topologia) via AddBeam. NO escribe STL ni viewer.
    /// </summary>
    public static Voxels ConstruirVoxels(Parametros P, LatticeGraph? graph = null)
    {
        graph ??= CalcularGrafo(P);   // valida y calcula la topologia (puro)

        Lattice lat = new();   // usa la libreria global activa (dentro de Library.Go) -- G1
        for (int e = 0; e < graph.Vigas.Count; e++)
        {
            float[] a = graph.Nodos[graph.Vigas[e][0]];
            float[] b = graph.Nodos[graph.Vigas[e][1]];
            // ORDEN CORRECTO: vectores PRIMERO, radios DESPUES, bRoundCap=true -- G5, G8
            lat.AddBeam(new Vector3(a[0], a[1], a[2]), new Vector3(b[0], b[1], b[2]),
                        graph.RadioA[e], graph.RadioB[e], true);
        }

        // RFC-002 (nodos esfericos): si FactorNodo>0, coloca una esfera en cada nodo con
        // radio = FactorNodo * (radio de viga MAS GRUESO que llega a ese nodo). Suaviza la
        // junta ortogonal "cuadrada" (union de cilindros perpendiculares) a un filete
        // redondo/organico, respetando el gradiente. FactorNodo=0 => geometria intacta.
        if (P.fFactorNodo > 0f && graph.Nodos.Count > 0)
        {
            var fRadNodo = new float[graph.Nodos.Count];   // max radio de viga incidente por nodo
            for (int e = 0; e < graph.Vigas.Count; e++)
            {
                int ia = graph.Vigas[e][0], ib = graph.Vigas[e][1];
                if (graph.RadioA[e] > fRadNodo[ia]) fRadNodo[ia] = graph.RadioA[e];
                if (graph.RadioB[e] > fRadNodo[ib]) fRadNodo[ib] = graph.RadioB[e];
            }
            for (int n = 0; n < graph.Nodos.Count; n++)
            {
                if (fRadNodo[n] <= 0f) continue;   // nodo sin viga incidente
                float[] c = graph.Nodos[n];
                lat.AddSphere(new Vector3(c[0], c[1], c[2]), P.fFactorNodo * fRadNodo[n]);
            }
        }

        // FUNCION 4 - voxelizar UNA sola vez (G6). Banda confinada por filtrado de nodos.
        return new Voxels(lat);
    }

    public static void Construir(Parametros P)
    {
        Voxels voxFinal = ConstruirVoxels(P);

        // === Adenda A.1 - visualizacion en viewer (controlada por flag)  (G11) ===
        if (P.bMostrarEnViewer)
        {
            Library.oViewer().SetGroupMaterial(0, "AABBCCFF", 0.3f, 0.6f);
            Library.oViewer().Add(voxFinal);
        }

        // === FUNCION 5 - rasterizar a malla y guardar STL  (G9) ===
        Mesh msh = voxFinal.mshAsMesh();   // manifold por construccion (booleanas OpenVDB) -- G7
        string strRuta = string.IsNullOrWhiteSpace(P.strRutaSalidaStl)
            ? Path.Combine(Library.strLogFolder, "protector.stl")
            : P.strRutaSalidaStl;
        msh.SaveToStlFile(strRuta);   // SOLO STL. Sin llamadas 3MF nativas -- G9
        System.Console.WriteLine($"[Protector] STL escrito en: {strRuta}");
    }

    // -----------------------------------------------------------------------
    //  VALIDACIONES DE ENTRADA  (abortantes)  -- G2, G3, G12/A.2
    // -----------------------------------------------------------------------
    public static void ValidarEntradas(Parametros P)
    {
        // G2 - invariante de gradiente monotono creciente hacia el interior
        if (!(P.fRadioVigaExterior < P.fRadioVigaInterior))
            throw new System.ArgumentException(
                $"Invariante G2 violada: RadioVigaExterior ({P.fRadioVigaExterior}mm) " +
                $"debe ser < RadioVigaInterior ({P.fRadioVigaInterior}mm).");

        // G3 - resolucion suficiente para renderizar la viga mas delgada (~3 voxeles)
        if (P.fResolucionVoxel > P.fRadioVigaExterior / 3f)
            throw new System.ArgumentException(
                $"Invariante G3 violada: ResolucionVoxel ({P.fResolucionVoxel}mm) debe ser " +
                $"<= RadioVigaExterior/3 ({P.fRadioVigaExterior / 3f}mm). " +
                $"Vigas mas finas que ~3 voxeles se renderizan con error o desaparecen.");

        // G12 / A.2 - imprimibilidad: diametro de viga mas delgada vs boquilla (abortante)
        float fDiametroVigaMin = 2f * P.fRadioVigaExterior;
        if (fDiametroVigaMin < P.fDiametroBoquilla)
            throw new System.ArgumentException(
                $"Viga exterior no imprimible (A.2/G12): diametro {fDiametroVigaMin}mm " +
                $"< boquilla {P.fDiametroBoquilla}mm. " +
                $"Aumentar RadioVigaExterior a >= {P.fDiametroBoquilla / 2f}mm.");

        // A.2 - advertencia NO abortante si esta por debajo del margen 1.5x
        if (fDiametroVigaMin < 1.5f * P.fDiametroBoquilla)
            System.Console.WriteLine(
                $"[Protector] ADVERTENCIA: viga exterior imprimible pero fragil " +
                $"(diametro {fDiametroVigaMin}mm < 1.5x boquilla = {1.5f * P.fDiametroBoquilla}mm).");

        // Sanidad de dominio
        if (P.fGrosorProtector <= 0f || P.fPasoCelda <= 0f)
            throw new System.ArgumentException("GrosorProtector y PasoCelda deben ser > 0.");
        if (P.vecDimensionesCaja.X <= 0f || P.vecDimensionesCaja.Y <= 0f || P.vecDimensionesCaja.Z <= 0f)
            throw new System.ArgumentException("DimensionesCaja deben ser > 0 en cada eje.");
    }

    // -----------------------------------------------------------------------
    //  FUNCION 2 - gradiente de rigidez (codigo C# puro; sin API de PicoGK)  -- G4
    // -----------------------------------------------------------------------

    /// <summary>
    /// Profundidad normalizada d(p) en [0,1]: distancia perpendicular del punto a la
    /// cara EXTERNA mas cercana del solido, dividida entre el grosor de la banda.
    /// d=0 -> cara externa (colapsable);  d=1 -> cara interna (rigida).
    /// </summary>
    public static float Profundidad(in Vector3 vecP, in Vector3 vecExtMin, in Vector3 vecExtMax, float fGrosor)
    {
        float fDist = MathF.Min(
            MathF.Min(vecP.X - vecExtMin.X, vecExtMax.X - vecP.X),
            MathF.Min(
                MathF.Min(vecP.Y - vecExtMin.Y, vecExtMax.Y - vecP.Y),
                MathF.Min(vecP.Z - vecExtMin.Z, vecExtMax.Z - vecP.Z)));

        return System.Math.Clamp(fDist / fGrosor, 0f, 1f);   // continua, sin escalones -- G4
    }

    /// <summary>Mapeo posicion -> radio de viga. Interpolacion LINEAL (continua).</summary>
    public static float fRadio(in Vector3 vecP, in Parametros P, in Vector3 vecExtMin, in Vector3 vecExtMax)
    {
        float d = ProfundidadForma(vecP, P, vecExtMin, vecExtMax);
        return P.fRadioVigaExterior + (P.fRadioVigaInterior - P.fRadioVigaExterior) * d;
    }

    /// <summary>
    /// Profundidad normalizada segun la FORMA MACRO (RFC-002): distancia a la superficie
    /// externa mas cercana / grosor. 0 = exterior (colapsable), 1 = interior (rigido).
    /// Caja: distancia a la cara del box. Cilindro/esfera: distancia radial (con tapas).
    /// </summary>
    private static float ProfundidadForma(in Vector3 p, in Parametros P, in Vector3 extMin, in Vector3 extMax)
    {
        float g = P.fGrosorProtector;
        Vector3 cavMin = new Vector3(g);
        Vector3 cavMax = cavMin + P.vecDimensionesCaja;
        switch ((P.strFormaMacro ?? "caja").ToLowerInvariant())
        {
            case "esfera":
            {
                Vector3 c = (cavMin + cavMax) * 0.5f;
                float R = MathF.Min(MathF.Min(cavMax.X - cavMin.X, cavMax.Y - cavMin.Y), cavMax.Z - cavMin.Z) * 0.5f;
                float dc = (p - c).Length();
                return System.Math.Clamp((R + g - dc) / g, 0f, 1f);
            }
            case "cilindro":
            {
                float cx = (cavMin.X + cavMax.X) * 0.5f, cy = (cavMin.Y + cavMax.Y) * 0.5f;
                float R = MathF.Min(cavMax.X - cavMin.X, cavMax.Y - cavMin.Y) * 0.5f;
                float r = MathF.Sqrt((p.X - cx) * (p.X - cx) + (p.Y - cy) * (p.Y - cy));
                float d = MathF.Min((R + g - r) / g, MathF.Min((p.Z - extMin.Z) / g, (extMax.Z - p.Z) / g));
                return System.Math.Clamp(d, 0f, 1f);
            }
            case "prisma":
            {
                PrismaCavidad(P, cavMin, cavMax, out float cx, out float cy, out float aCav, out int n);
                float sdOuter = PrismaDistFirmada(p, cx, cy, aCav + g, n);   // dist perpendicular a la cara externa (>0 dentro)
                float d = MathF.Min(sdOuter / g, MathF.Min((p.Z - extMin.Z) / g, (extMax.Z - p.Z) / g));
                return System.Math.Clamp(d, 0f, 1f);
            }
            default:
                return Profundidad(p, extMin, extMax, g);
        }
    }

    // -----------------------------------------------------------------------
    //  RFC-002 (prisma): seccion poligonal regular de N lados, extruida en Z.
    //  Generaliza el cilindro (N -> infinito). El eje del prisma es Z; las "tapas"
    //  cierran arriba/abajo igual que el cilindro. Solo C# puro (sin API de PicoGK).
    // -----------------------------------------------------------------------

    /// <summary>
    /// Geometria de la cavidad poligonal centrada en la huella XY. Calcula la apotema
    /// de la cavidad de modo que el borde EXTERNO de la banda (apotema + grosor) quepa
    /// dentro del grid SIN recortar las esquinas del poligono (las esquinas del prisma
    /// sobresalen de su apotema, a diferencia del cilindro).
    /// </summary>
    private static void PrismaCavidad(in Parametros P, in Vector3 cavMin, in Vector3 cavMax,
                                      out float cx, out float cy, out float fApotemaCav, out int nLados)
    {
        nLados = P.nLadosPrisma < 3 ? 6 : P.nLadosPrisma;   // < 3 no es poligono => hexagono por defecto
        cx = (cavMin.X + cavMax.X) * 0.5f;
        cy = (cavMin.Y + cavMax.Y) * 0.5f;
        float fSemiMin = MathF.Min(cavMax.X - cavMin.X, cavMax.Y - cavMin.Y) * 0.5f;  // semi-huella menor
        float g = P.fGrosorProtector;
        float fCos = MathF.Cos(MathF.PI / nLados);          // apotema/circunradio del poligono regular
        // (apotema_cav + g) = circunradio_externo * cos; circunradio_externo = fSemiMin + g (toca el grid)
        fApotemaCav = MathF.Max((fSemiMin + g) * fCos - g, 0.1f);
    }

    /// <summary>
    /// Distancia perpendicular CON SIGNO (positiva = dentro) del punto a la cara mas
    /// cercana de un poligono regular de N lados, apotema <paramref name="fApotema"/>,
    /// centro (cx,cy), con una cara plana abajo (normal hacia -Y). El poligono es la
    /// interseccion de N semiplanos: dentro <=> max_k (p-c)·n_k &lt;= apotema.
    /// </summary>
    private static float PrismaDistFirmada(in Vector3 p, float cx, float cy, float fApotema, int nLados)
    {
        float dx = p.X - cx, dy = p.Y - cy;
        float fMaxDot = float.NegativeInfinity;
        for (int kf = 0; kf < nLados; kf++)
        {
            float fAng = -MathF.PI / 2f + MathF.Tau * kf / nLados;   // normal exterior de la cara kf
            float fDot = dx * MathF.Cos(fAng) + dy * MathF.Sin(fAng);
            if (fDot > fMaxDot) fMaxDot = fDot;
        }
        return fApotema - fMaxDot;   // > 0 dentro; magnitud = profundidad perpendicular a la cara mas cercana
    }

    // -----------------------------------------------------------------------
    //  FUNCION 3 - instanciacion de la microestructura (lattice de beams)
    // -----------------------------------------------------------------------

    /// <summary>
    /// "En banda" segun la FORMA MACRO (RFC-002): caja (cavidad rectangular), cilindro
    /// o esfera (analitico). Esta en banda si esta dentro del solido exterior
    /// (objeto + grosor) y NO dentro de la cavidad interior.
    /// </summary>
    private static bool EnBanda(in Vector3 p, in Parametros P,
                                Vector3 extMin, Vector3 extMax, Vector3 cavMin, Vector3 cavMax)
    {
        switch ((P.strFormaMacro ?? "caja").ToLowerInvariant())
        {
            case "cilindro":
            {
                float cx = (cavMin.X + cavMax.X) * 0.5f;
                float cy = (cavMin.Y + cavMax.Y) * 0.5f;
                float fR = MathF.Min(cavMax.X - cavMin.X, cavMax.Y - cavMin.Y) * 0.5f;
                float fr = MathF.Sqrt((p.X - cx) * (p.X - cx) + (p.Y - cy) * (p.Y - cy));
                bool inOuter = fr <= fR + P.fGrosorProtector;                  // tapas axiales = todo el grid en Z
                bool inInner = fr <= fR && p.Z > cavMin.Z && p.Z < cavMax.Z;
                return inOuter && !inInner;
            }
            case "esfera":
            {
                Vector3 c = (cavMin + cavMax) * 0.5f;
                float fR = MathF.Min(MathF.Min(cavMax.X - cavMin.X, cavMax.Y - cavMin.Y), cavMax.Z - cavMin.Z) * 0.5f;
                float fd = (p - c).Length();
                return fd <= fR + P.fGrosorProtector && fd > fR;
            }
            case "prisma":
            {
                PrismaCavidad(P, cavMin, cavMax, out float cx, out float cy, out float aCav, out int n);
                float sd = PrismaDistFirmada(p, cx, cy, aCav, n);                                        // >0 dentro de la cavidad
                bool inOuter = PrismaDistFirmada(p, cx, cy, aCav + P.fGrosorProtector, n) >= 0f;         // tapas en Z = todo el grid
                bool inInner = sd > 0f && p.Z > cavMin.Z && p.Z < cavMax.Z;
                return inOuter && !inInner;
            }
            default: // caja
            {
                bool inCav = p.X > cavMin.X && p.X < cavMax.X &&
                             p.Y > cavMin.Y && p.Y < cavMax.Y &&
                             p.Z > cavMin.Z && p.Z < cavMax.Z;
                return !inCav;
            }
        }
    }

    /// <summary>
    /// Puebla el grafo segun TOPOLOGIA (RFC-002). Base ortogonal en todas; extras:
    /// diag_cara (diagonales de cara), diag_cuerpo (centro de celda -> 8 esquinas),
    /// octet (centros de cara -> 4 esquinas de la cara). C# PURO, sin PicoGK.
    /// </summary>
    private static void PoblarGrafo(
        Parametros P,
        Vector3 extMin, Vector3 extMax,
        System.Func<Vector3, bool> enBanda, System.Func<Vector3, float> radioEn,
        LatticeGraph graph)
    {
        float fPaso = P.fPasoCelda;
        int nX = (int)MathF.Floor((extMax.X - extMin.X) / fPaso);
        int nY = (int)MathF.Floor((extMax.Y - extMin.Y) / fPaso);
        int nZ = (int)MathF.Floor((extMax.Z - extMin.Z) / fPaso);

        Vector3 Pos(float i, float j, float k) => new Vector3(
            extMin.X + i * fPaso, extMin.Y + j * fPaso, extMin.Z + k * fPaso);

        var dicReg = new Dictionary<(int, int, int, int), int>();   // clave (i,j,k,tipo)

        int Reg((int, int, int, int) key, in Vector3 v)
        {
            if (dicReg.TryGetValue(key, out int idx)) return idx;
            idx = graph.Nodos.Count; dicReg[key] = idx;
            graph.Nodos.Add(new[] { v.X, v.Y, v.Z });
            return idx;
        }

        void Strut((int, int, int, int) ka, Vector3 pa, (int, int, int, int) kb, Vector3 pb)
        {
            if (!enBanda(pa) || !enBanda(pb)) return;
            int ia = Reg(ka, pa), ib = Reg(kb, pb);
            graph.Vigas.Add(new[] { ia, ib });
            graph.RadioA.Add(radioEn(pa));   // radio independiente por extremo -- G5
            graph.RadioB.Add(radioEn(pb));
        }

        string topo = (P.strTopologia ?? "ortogonal").ToLowerInvariant();
        if (P.bIncluirDiagonales && topo == "ortogonal") topo = "diag_cara";   // compat flag legado

        // --- Base ortogonal (todas) + diagonales de cara (diag_cara) ---
        for (int i = 0; i <= nX; i++)
        for (int j = 0; j <= nY; j++)
        for (int k = 0; k <= nZ; k++)
        {
            var ka = (i, j, k, 0); Vector3 pa = Pos(i, j, k);
            if (i + 1 <= nX) Strut(ka, pa, (i + 1, j, k, 0), Pos(i + 1, j, k));
            if (j + 1 <= nY) Strut(ka, pa, (i, j + 1, k, 0), Pos(i, j + 1, k));
            if (k + 1 <= nZ) Strut(ka, pa, (i, j, k + 1, 0), Pos(i, j, k + 1));
            if (topo == "diag_cara")
            {
                if (i + 1 <= nX && j + 1 <= nY) Strut(ka, pa, (i + 1, j + 1, k, 0), Pos(i + 1, j + 1, k));
                if (i + 1 <= nX && k + 1 <= nZ) Strut(ka, pa, (i + 1, j, k + 1, 0), Pos(i + 1, j, k + 1));
                if (j + 1 <= nY && k + 1 <= nZ) Strut(ka, pa, (i, j + 1, k + 1, 0), Pos(i, j + 1, k + 1));
            }
        }

        // --- Extras por celda (diag_cuerpo / octet) ---
        if (topo == "diag_cuerpo" || topo == "octet")
        {
            for (int i = 0; i < nX; i++)
            for (int j = 0; j < nY; j++)
            for (int k = 0; k < nZ; k++)
            {
                if (topo == "diag_cuerpo")
                {
                    var kc = (i, j, k, 1); Vector3 pc = Pos(i + 0.5f, j + 0.5f, k + 0.5f);
                    for (int di = 0; di <= 1; di++)
                    for (int dj = 0; dj <= 1; dj++)
                    for (int dk = 0; dk <= 1; dk++)
                        Strut(kc, pc, (i + di, j + dj, k + dk, 0), Pos(i + di, j + dj, k + dk));
                }
                else // octet: centros de las 3 caras "bajas" -> sus 4 esquinas
                {
                    var fzc = (i, j, k, 4); Vector3 pfz = Pos(i + 0.5f, j + 0.5f, k);
                    Strut(fzc, pfz, (i, j, k, 0), Pos(i, j, k));
                    Strut(fzc, pfz, (i + 1, j, k, 0), Pos(i + 1, j, k));
                    Strut(fzc, pfz, (i, j + 1, k, 0), Pos(i, j + 1, k));
                    Strut(fzc, pfz, (i + 1, j + 1, k, 0), Pos(i + 1, j + 1, k));

                    var fyc = (i, j, k, 3); Vector3 pfy = Pos(i + 0.5f, j, k + 0.5f);
                    Strut(fyc, pfy, (i, j, k, 0), Pos(i, j, k));
                    Strut(fyc, pfy, (i + 1, j, k, 0), Pos(i + 1, j, k));
                    Strut(fyc, pfy, (i, j, k + 1, 0), Pos(i, j, k + 1));
                    Strut(fyc, pfy, (i + 1, j, k + 1, 0), Pos(i + 1, j, k + 1));

                    var fxc = (i, j, k, 2); Vector3 pfx = Pos(i, j + 0.5f, k + 0.5f);
                    Strut(fxc, pfx, (i, j, k, 0), Pos(i, j, k));
                    Strut(fxc, pfx, (i, j + 1, k, 0), Pos(i, j + 1, k));
                    Strut(fxc, pfx, (i, j, k + 1, 0), Pos(i, j, k + 1));
                    Strut(fxc, pfx, (i, j + 1, k + 1, 0), Pos(i, j + 1, k + 1));
                }
            }
        }
    }
}
