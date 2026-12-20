import sys, os, numpy as np
d, which, out, bridge = sys.argv[1:5]
sys.path.insert(0, d)
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PM
from pymoo.operators.sampling.rnd import FloatRandomSampling
from pymoo.optimize import minimize
if which == "beams":
    from problem_beams_1U import ProtectorProblemBeams1U as P, build_cfg_beams_1U
    cfg = build_cfg_beams_1U(bridge_dir=bridge)
else:
    import run_gyroide_1U as r
    cfg = r.build_cfg_1U(); cfg["bridge_dir"] = bridge
    P = r.ProtectorProblemGyroide1U
cfg["cs_cmd"] = ["dotnet", r"ProtectorApp/bin/Release/net9.0/ProtectorApp.dll"]
allX, allF = [], []
class Q(P):
    def _evaluate(self, X, out, *a, **k):
        super()._evaluate(X, out, *a, **k)
        allX.append(X.copy()); allF.append(out["F"].copy())
alg = NSGA2(pop_size=4, n_offsprings=4, sampling=FloatRandomSampling(),
            crossover=SBX(prob=0.9, eta=15), mutation=PM(eta=20), eliminate_duplicates=True)
res = minimize(Q(cfg), alg, ("n_gen", 2), seed=1, verbose=False)
rF = np.atleast_2d(res.F) if res.F is not None else np.empty((0,2))
rX = np.atleast_2d(res.X) if res.X is not None else np.empty((0,4))
np.savez(out, X=np.vstack(allX), F=np.vstack(allF), rF=rF, rX=rX)
print(which, d, "evals", len(np.vstack(allF)), "frente", len(rF)); print(np.vstack(allF))
