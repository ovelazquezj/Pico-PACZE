"""Propiedades del TPU — PLACEHOLDER CITADO (RFC-001, decision del usuario).

Valores tipicos de literatura para TPU Shore ~95A. SUSTITUIR por la ficha tecnica
del material real antes de reportar magnitudes ABSOLUTAS o para el Nivel 2.

Nota metodologica (declarada, no oculta): E y la densidad son ESCALAS GLOBALES ->
NO cambian el ORDEN del frente de Pareto, solo los valores absolutos. Por eso un
placeholder es suficiente para construir y RANKEAR el frente.

Unidades coherentes: longitudes en mm, fuerzas en N, modulos en MPa (= N/mm^2).
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class _TPU:
    E: float = 26.0                 # MPa = N/mm^2   (TPU 95A, rango tipico ~20-40 MPa)
    nu: float = 0.48                # casi incompresible (elastomero)
    rho: float = 1.2e-9             # tonne/mm^3 (=1200 kg/m3); no afecta el estatico sin gravedad
    densidad_g_mm3: float = 1.2e-3  # g/mm^3 -> masa_g = volumen_mm3 * densidad_g_mm3
    fuente: str = ("PLACEHOLDER: valores tipicos de TPU Shore 95A "
                   "(p.ej. TDS de filamentos TPU 95A; E~20-40 MPa, nu~0.48, rho~1.2 g/cm3). "
                   "REEMPLAZAR con la ficha tecnica del material real.")

    @property
    def G(self) -> float:
        return self.E / (2.0 * (1.0 + self.nu))


TPU = _TPU()
