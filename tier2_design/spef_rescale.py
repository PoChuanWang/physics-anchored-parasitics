"""
Rescale a golden SPEF's per-net capacitances to each method's predicted total,
keeping the RC topology and R unchanged -> isolates "cap prediction error -> timing".
Produces <prefix>baseline.spef, <prefix>ml.spef, <prefix>safe.spef.
  python3 spef_rescale.py 6_final.spef predictions.csv out_
predictions.csv columns: net, golden_ff, baseline_ff, ml_ff, safe_ff
"""
import sys, csv

def main():
    spef, preds, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
    P = {}
    with open(preds) as f:
        for r in csv.DictReader(f):
            try:
                g = float(r["golden_ff"])
            except Exception:
                continue
            if g <= 0:
                continue
            P[r["net"]] = (float(r["baseline_ff"])/g, float(r["ml_ff"])/g, float(r["safe_ff"])/g)

    outs = [open(prefix + s + ".spef", "w") for s in ("baseline", "ml", "safe")]
    def wall(l):
        for o in outs: o.write(l)

    namemap = {}
    in_nm = False
    in_cap = False
    fac = (1.0, 1.0, 1.0)
    with open(spef, errors="ignore") as f:
        for line in f:
            st = line.strip()
            if st.startswith("*NAME_MAP"):
                in_nm = True; wall(line); continue
            if st.startswith("*PORTS") or st.startswith("*D_NET"):
                in_nm = False
            if in_nm:
                p = st.split()
                if len(p) >= 2 and p[0].startswith("*") and p[0][1:].isdigit():
                    namemap[p[0]] = p[1]
                wall(line); continue
            if st.startswith("*D_NET"):
                p = st.split()
                nm = namemap.get(p[1], p[1])
                fac = P.get(nm, (1.0, 1.0, 1.0))
                in_cap = False
                for o, fv in zip(outs, fac):
                    q = list(p); q[2] = f"{float(p[2])*fv:.6e}"
                    o.write(" ".join(q) + "\n")
                continue
            if st.startswith("*CAP"):
                in_cap = True; wall(line); continue
            if st.startswith("*RES") or st.startswith("*CONN"):
                in_cap = False; wall(line); continue
            if st.startswith("*END"):
                in_cap = False; wall(line); continue
            if in_cap and st and st[0].isdigit():
                t = st.split()
                if len(t) in (3, 4):
                    vi = len(t) - 1
                    for o, fv in zip(outs, fac):
                        q = list(t); q[vi] = f"{float(t[vi])*fv:.6e}"
                        o.write(" ".join(q) + "\n")
                    continue
            wall(line)
    for o in outs: o.close()
    print("wrote:", [prefix + s + ".spef" for s in ("baseline", "ml", "safe")])

if __name__ == "__main__":
    main()
