# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Llamada al generador C# (ProtectorApp.dll) con reintento ante 0xC0000374.

PicoGK sale de forma intermitente con STATUS_HEAP_CORRUPTION (0xC0000374) aun
con un solo proceso. El generador es determinista: repetir la llamada da la
misma geometria. `run_cs` es `subprocess.run` con los mismos argumentos y
resultado; solo repite (hasta 3 intentos) si el codigo es 0xC0000374. Cualquier
otro codigo se devuelve o se lanza igual que con `subprocess.run`.

Autoprueba (sin PicoGK): python optim/cs_run.py
"""
import subprocess

# 0xC0000374 sin signo (Windows/Python) y su forma con signo de 32 bits
_HEAP = (0xC0000374, 0xC0000374 - (1 << 32))
_INTENTOS = 3


def run_cs(cmd, **kw):
    """subprocess.run(cmd, **kw) repetido solo si sale con 0xC0000374."""
    for intento in range(1, _INTENTOS + 1):
        try:
            res = subprocess.run(cmd, **kw)
            rc = res.returncode
        except subprocess.CalledProcessError as exc:   # check=True
            if exc.returncode not in _HEAP or intento == _INTENTOS:
                raise
            rc = exc.returncode
        else:
            if rc not in _HEAP or intento == _INTENTOS:
                return res
        print(f"  [reintento] dotnet 0x{rc & 0xFFFFFFFF:08X} en {cmd[-1]} "
              f"(intento {intento}/{_INTENTOS}); se repite", flush=True)
    raise AssertionError("inalcanzable: el ultimo intento devuelve o lanza")


if __name__ == "__main__":
    import os
    import sys
    import tempfile

    py = sys.executable
    with tempfile.TemporaryDirectory() as tmp:
        marca = os.path.join(tmp, "ya_fallo")
        # falla con 0xC0000374 la primera vez y sale con 0 la segunda
        # (sys.exit no acepta int > 2^31 en Windows: se pasa con signo)
        falla_una = [py, "-c",
                     "import os,sys; m=sys.argv[1]\n"
                     "if os.path.exists(m): sys.exit(0)\n"
                     "open(m,'w').close(); sys.exit(-1073740940)", marca]
        r = run_cs(falla_una, check=True)
        assert r.returncode == 0, r.returncode
        os.remove(marca)
        r = run_cs(falla_una, capture_output=True, text=True)   # sin check
        assert r.returncode == 0, r.returncode

    # otro codigo: se propaga sin reintento
    try:
        run_cs([py, "-c", "import sys; sys.exit(3)"], check=True)
        raise AssertionError("debio lanzar CalledProcessError")
    except subprocess.CalledProcessError as exc:
        assert exc.returncode == 3
    r = run_cs([py, "-c", "import sys; sys.exit(3)"])
    assert r.returncode == 3

    # 0xC0000374 persistente: se rinde tras 3 intentos y propaga
    try:
        run_cs([py, "-c", "import sys; sys.exit(-1073740940)"], check=True)
        raise AssertionError("debio lanzar CalledProcessError")
    except subprocess.CalledProcessError as exc:
        assert exc.returncode in _HEAP
    print("cs_run: autoprueba OK")
