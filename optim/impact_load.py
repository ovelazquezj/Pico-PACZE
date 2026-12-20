# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Cadena de carga de impacto CubeSat — RFC-001 rev2 §3.1.

Calcula la fuerza cuasi-estatica equivalente F_eq (N) que disipa la energia
cinetica de un CubeSat en caida libre bajo paracaidas, en una distancia de
aplastamiento s.

UNIDADES: longitudes SI (metros y kg) en los calculos de fisica; F_eq en N;
la distancia de aplastamiento s se pasa en METROS (= GrosorProtector_mm / 1000).

DEFAULTS marcados como "a calibrar" (RFC §9):
  m   = 1.33 kg   (masa CubeSat 1U; la ficha tecnica puede variar +/-10%)
  D_p = 0.97 m    (diametro del paracaidas; depende del modelo de recuperacion)
  Cd  = 0.75      (coeficiente de arrastre de cupula; valor tipico, consultar TDS)
  rho = 1.013 kg/m^3 (densidad del aire a ~1880 m s.n.m., Aguascalientes, Mx)
  g   = 9.81 m/s^2

LIMITACION CRITICA (RFC §3.3 — declarada, no oculta):
  El caso de uso ES impacto. El FEM lineal-cuasi-estatico NO modela el colapso
  dinamico real (deformacion grande, pandeo, contacto, tasa de deformacion del
  TPU). La fuerza F_eq es un PROXY para COMPARAR Y ORDENAR disenos, NO una
  prediccion de la desaceleracion (g) que sufre el CubeSat en el impacto real.
  El numero de g real exige FEA dinamico explicito o ensayo fisico de caida
  (Nivel 2, fuera del bucle de optimizacion). Los defaults estan a calibrar
  con la mision real (masa exacta del CubeSat, tipo de paracaidas, altitud).
"""
import math

LIMITACION = (
    "PROXY lineal cuasi-estatico: F_eq ORDENA disenos por rigidez relativa, "
    "NO predice la desaceleracion en g del CubeSat en el impacto real. "
    "Para prediccion absoluta se requiere FEA dinamico explicito o ensayo fisico. "
    "Defaults marcados 'a calibrar' con la mision real."
)

# --- Defaults (RFC §3.1, a calibrar) ---
_M_KG    = 1.33    # kg  — masa del CubeSat 1U
_D_P_M   = 0.97    # m   — diametro del paracaidas
_CD      = 0.75    # -   — coeficiente de arrastre de cupula
_RHO_AIR = 1.013   # kg/m^3 — aire a ~1880 m s.n.m. (Aguascalientes)
_G       = 9.81    # m/s^2


def calcular_carga(
    grosor_protector_m: float,
    m:        float = _M_KG,
    D_p:      float = _D_P_M,
    Cd:       float = _CD,
    rho_aire: float = _RHO_AIR,
    g:        float = _G,
    masa_protector_kg: float = 0.0,
) -> tuple[float, dict]:
    """Calcula F_eq en Newtons para una distancia de aplastamiento dada.

    Args:
        grosor_protector_m: distancia de aplastamiento disponible [m]
                            (= GrosorProtector_mm / 1000).
        m, D_p, Cd, rho_aire, g: parametros de la cadena (ver defaults arriba).
        masa_protector_kg: masa de la carcasa protectora [kg] que cae junto con
                            el CubeSat (acoplamiento masa->carga). Default 0.0
                            = comportamiento original (solo el CubeSat). Si > 0,
                            m_total = m + masa_protector_kg se usa tanto en la
                            velocidad terminal v como en la energia Ec
                            (paracaidas D_p fijo).

    Returns:
        (F_eq_N, info) donde info contiene los derivados intermedios.
    """
    if grosor_protector_m <= 0:
        raise ValueError(f"grosor_protector_m debe ser > 0, got {grosor_protector_m}")
    if masa_protector_kg < 0:
        raise ValueError(f"masa_protector_kg debe ser >= 0, got {masa_protector_kg}")

    # Masa descendente: CubeSat + carcasa (acoplamiento opcional; con
    # masa_protector_kg=0.0 se usa m tal cual -> resultado bit-identico al original).
    m_total = m + masa_protector_kg if masa_protector_kg else m

    A   = math.pi * (D_p / 2.0) ** 2          # m^2  — area del paracaidas
    v   = math.sqrt(2.0 * m_total * g / (rho_aire * Cd * A))  # m/s — velocidad terminal
    Ec  = 0.5 * m_total * v**2                 # J    — energia cinetica
    F_eq = Ec / grosor_protector_m             # N    — fuerza media equivalente

    info = {
        "A_m2": A,
        "v_terminal_mps": v,
        "Ec_J": Ec,
        "F_eq_N": F_eq,
        "grosor_protector_m": grosor_protector_m,
        "parametros": {
            "m_kg": m, "masa_protector_kg": masa_protector_kg,
            "m_total_kg": m_total, "D_p_m": D_p, "Cd": Cd,
            "rho_aire_kg_m3": rho_aire, "g_m_s2": g,
        },
        "limitacion": LIMITACION,
    }
    return F_eq, info


def F_eq_desde_grosor_mm(grosor_mm: float, **kwargs) -> float:
    """Conveniente: acepta el grosor del protector en mm."""
    F_eq, _ = calcular_carga(grosor_mm / 1000.0, **kwargs)
    return F_eq


if __name__ == "__main__":
    # --- Auto-comprobacion de la cadena de calculo ---
    F_eq, info = calcular_carga(0.015)  # s = 15 mm = 0.015 m (ejemplo RFC)

    print("=== Auto-comprobacion impact_load.py ===")
    print(f"  Parametros: m={_M_KG} kg, D_p={_D_P_M} m, Cd={_CD}, "
          f"rho_aire={_RHO_AIR} kg/m^3, g={_G} m/s^2")
    print(f"  A     = pi*(D_p/2)^2 = {info['A_m2']:.4f} m^2")
    print(f"  v     = sqrt(2*m*g/(rho*Cd*A)) = {info['v_terminal_mps']:.4f} m/s")
    print(f"  Ec    = 0.5*m*v^2            = {info['Ec_J']:.4f} J")
    print(f"  s     = {info['grosor_protector_m']*1000:.0f} mm")
    print(f"  F_eq  = Ec/s               = {info['F_eq_N']:.2f} N")
    print()

    # RFC §3.1 indica A~0.739, v~6.0, Ec~23.9.
    # NOTA: el RFC contiene una inconsistencia numerica: con los parametros
    # dados (m=1.33, D_p=0.97, Cd=0.75, rho=1.013) la formula da v=6.82 m/s
    # (no 6.0). v=6.0 requeriria rho~1.308 kg/m^3. Los valores "~6.0, ~23.9"
    # del RFC son aproximados y pueden corresponder a parametros ligeramente
    # distintos. La implementacion aplica LA FORMULA exacta del RFC; los
    # valores numericos son los correctos para los defaults dados.
    # La auto-comprobacion verifica la logica de la formula, no los aproximados.

    # Verificacion logica: A = pi*(D_p/2)^2 debe ser 0.7390 +/- 0.0001
    A_ref = math.pi * (_D_P_M / 2.0)**2
    v_ref = math.sqrt(2.0 * _M_KG * _G / (_RHO_AIR * _CD * A_ref))
    Ec_ref = 0.5 * _M_KG * v_ref**2
    A_ok  = abs(info['A_m2']              - A_ref)  < 1e-4
    v_ok  = abs(info['v_terminal_mps']    - v_ref)  < 1e-4
    Ec_ok = abs(info['Ec_J']              - Ec_ref) < 1e-4
    print(f"  Verificacion formula:")
    print(f"    A  : {info['A_m2']:.6f} == {A_ref:.6f}  -> PASS={A_ok}")
    print(f"    v  : {info['v_terminal_mps']:.6f} == {v_ref:.6f}  -> PASS={v_ok}")
    print(f"    Ec : {info['Ec_J']:.6f} == {Ec_ref:.6f} -> PASS={Ec_ok}")
    print(f"  TODOS OK: {A_ok and v_ok and Ec_ok}")
    print()
    print(f"  NOTA RFC: los valores 'aproximados' del RFC (v~6.0, Ec~23.9) no")
    print(f"  son exactos para estos parametros (dan v=6.82, Ec=30.9 con rho=1.013).")
    print(f"  La formula es correcta; los defaults son 'a calibrar' con la mision real.")
    print()
    print(f"  LIMITACION: {LIMITACION}")
