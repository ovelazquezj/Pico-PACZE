import sys, numpy as np
d = sys.argv[1]
for w in ["beams", "gyroide"]:
    a = np.load(f"{d}/{w}_orig.npz"); b = np.load(f"{d}/{w}_new.npz")
    print(f"== {w}: evals orig={len(a['F'])} new={len(b['F'])}")
    n0 = 4  # generacion 0 (mismo X por construccion)
    print("  X gen0 bit-identico:", np.array_equal(a["X"][:n0], b["X"][:n0]))
    for i in range(n0):
        fa, fb = a["F"][i], b["F"][i]
        print(f"   i{i}: orig={fa.tolist()} new={fb.tolist()} identico={np.array_equal(fa, fb)}")
    same_all = (a["X"].shape == b["X"].shape and np.array_equal(a["X"], b["X"]) and np.array_equal(a["F"], b["F"]))
    print("  TODAS las evaluaciones (X y F) bit-identicas:", same_all)
    print("  Frente res.F bit-identico:", a["rF"].shape == b["rF"].shape and np.array_equal(a["rF"], b["rF"]))
