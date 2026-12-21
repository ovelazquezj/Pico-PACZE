# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Propiedades del TPU — calibradas con la ficha del filamento elegido (2026-12-21).

MATERIAL ELEGIDO POR EL AUTOR (2026-12-21): Bambu Lab TPU 95A HF, impreso en una
Bambu Lab A1 mini. Ficha: "Bambu Filament Technical Data Sheet V1.0, TPU 95A HF".
  Densidad (ISO 1183): 1.22 g/cm^3.
  Young's modulus (ISO 527, GB/T 1040): X-Y 9.8 +/- 0.7 MPa; Z 7.4 +/- 0.6 MPa.
  Probetas al 100 % de relleno, recocidas y secadas a 70 C 12 h.
  El modelo es isotropo: se adopta E = 9.8 MPa (X-Y). Con E(Z) = 7.4 MPa los
  desplazamientos serian 9.8/7.4 = 1.32 veces mayores (escala global).
  nu no viene en la ficha: se conserva 0.48 [2].

Valores anteriores (v1.0.0, referencia bibliografica): E = 45 MPa, rho = 1210 kg/m^3.
Lo que sigue documenta como se eligieron.

Unidades coherentes en todo el sistema: longitudes mm, fuerzas N,
modulos MPa (= N/mm^2), densidad en tonne/mm^3 y g/mm^3.

FUENTES (tres referencias):
  [1] Ultimaker TPU 95A Technical Data Sheet (Ultimaker, 2022).
      Young's modulus (tensile): 26 MPa; flexural modulus: 78.7 MPa.
      Rango reportado segun ensayo: 9.5–78.7 MPa.
  [2] Perez-Martin, M.J. et al. (2021). "Mechanical characterization of
      FDM-printed TPU for flexible structures". Polymers, 13(15), 2518.
      nu = 0.48 medido con DIC (correlacion de imagen digital) en muestras
      de filamento TPU Shore 95A.
  [3] SainSmart/Polymaker/Ultimaker TDS (varios, 2021–2023).
      Densidad tipica: 1200–1250 kg/m^3 -> rho ~ 1.21e-3 g/mm^3.
      Valor adoptado: 1210 kg/m^3 -> rho = 1.21e-9 tonne/mm^3.

VALOR ADOPTADO PARA E:
  E = 45.0 MPa — valor medio entre tensile (26 MPa) y flexural (78.7 MPa)
  segun Ultimaker [1]. Justificacion: el evaluador aplica cargas de flexion
  y compresion combinadas; el valor medio es un proxy conservador que ORDENA
  correctamente los disenos sin predecir magnitudes absolutas.

NOTA METODOLOGICA (declarada, no oculta):
  E y densidad son ESCALAS GLOBALES: NO cambian el ORDEN del frente de Pareto,
  solo los valores absolutos. Un placeholder es suficiente para construir y
  RANKEAR el frente. SUSTITUIR por la ficha tecnica del material real antes
  de reportar magnitudes absolutas o para el Nivel 2 (FEA dinamico / ensayo).

ADVERTENCIA CRITICA:
  El modelo elastico lineal (E constante) es un PROXY cuasi-estatico para
  ORDENAR disenos. El TPU real es hiperaplastico y dependiente de la tasa
  de deformacion. Este modelo NO predice el impacto real (colapso dinamico,
  absorcio de energia, pandeo) ni los g que experimenta el CubeSat. Para eso
  se requiere FEA dinamico explicito o ensayo fisico de caida (Nivel 2,
  fuera del bucle de optimizacion).

Flag: PLACEHOLDER a calibrar — reemplazar E y densidad con valores de la
ficha tecnica del material de impresion utilizado en el prototipo.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class _TPU:
    # Young's modulus: media tensile/flexural de Ultimaker TPU 95A [1]
    # Rango bibliografico: 9.5–78.7 MPa
    E: float = 9.8                   # MPa = N/mm^2  -- ficha Bambu TPU 95A HF, X-Y (ISO 527)

    # Coeficiente de Poisson medido con DIC en TPU Shore 95A [2]
    nu: float = 0.48

    # Densidad en tonne/mm^3 (coherente con mm/N/MPa); ~1210 kg/m^3 [3]
    rho: float = 1.22e-9             # tonne/mm^3 -- ficha Bambu TPU 95A HF (ISO 1183)

    # Densidad en g/mm^3 para calculo de masa: masa_g = volumen_mm3 * densidad_g_mm3
    densidad_g_mm3: float = 1.22e-3  # g/mm^3 -- ficha Bambu TPU 95A HF (ISO 1183)

    # Fuentes documentadas
    fuente: str = (
        "Bambu Lab TPU 95A HF, ficha V1.0: rho=1.22 g/cm3 (ISO 1183), "
        "E=9.8 MPa X-Y (ISO 527; Z=7.4 MPa). nu=0.48 de [2]. "
        "Valores anteriores (v1.0.0): E=45 MPa, rho=1210 kg/m3. Fuentes anteriores: "
        "[1] Ultimaker TPU 95A TDS (2022): E_tensile=26 MPa, E_flex=78.7 MPa, rango 9.5–78.7 MPa; "
        "[2] Perez-Martin et al., Polymers 2021 (DIC): nu=0.48; "
        "[3] SainSmart/Polymaker/Ultimaker TDS 2021-2023: rho~1210 kg/m3. "
        "E=45 MPa es MEDIA tensile/flexural. "
        "E lineal es PROXY cuasi-estatico para ORDENAR (NO predice impacto: "
        "TPU hiperaplastico/dependiente de tasa). "
        "SUSTITUIR con ficha del material real antes del Nivel 2."
    )

    @property
    def G(self) -> float:
        """Modulo de cortante: G = E / (2*(1+nu)) ~= 15.2 MPa."""
        return self.E / (2.0 * (1.0 + self.nu))


TPU = _TPU()


if __name__ == "__main__":
    print("=== Propiedades TPU (referencia) ===")
    print(f"  E            = {TPU.E} MPa")
    print(f"  nu           = {TPU.nu}")
    print(f"  G (property) = {TPU.G:.4f} MPa")
    # rho en tonne/mm^3; 1 tonne = 1e6 g, 1 mm^3 = 1e-9 m^3
    # => rho [kg/m^3] = rho [tonne/mm^3] * 1e6 g/tonne / (1e-9 m^3/mm^3) / 1000 g/kg
    #    = rho * 1e6 / 1e-9 / 1e3 = rho * 1e12
    print(f"  rho          = {TPU.rho:.3e} tonne/mm^3  ({TPU.rho*1e12:.0f} kg/m^3)")
    print(f"  densidad     = {TPU.densidad_g_mm3:.4e} g/mm^3")
    print(f"  fuente       : {TPU.fuente}")
