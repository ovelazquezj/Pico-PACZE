import sys,glob,os,json
R=sys.argv[1]; sys.path.insert(0,R+"/optim")
from evaluator_gyroide import cargar_volume_grid, fraccion_componente_caras
rows=[]
for d in sorted(glob.glob(R+"/optim/bridge_gyroide_1U/1U_g*")):
    iid=os.path.basename(d); vg=glob.glob(d+"/volume_grid_*.json"); rp=glob.glob(d+"/geometry_report_*.json")
    if not vg: print(iid,"sin volume_grid"); continue
    rep=json.load(open(rp[0])); pts,hx=cargar_volume_grid(vg[0]); f,n=fraccion_componente_caras(pts,hx)
    import time; m=os.path.getmtime(vg[0])
    rows.append((iid,f,n,rep.get("volumen_mm3"),time.strftime("%Y-%m-%d %H:%M",time.localtime(m))))
for r in rows: print(*r)
bad=[r for r in rows if r[1]<0.95]; print("N",len(rows),"comp<95%:",len(bad))
