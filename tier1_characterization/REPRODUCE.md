# Reproduce the structure-level results (trust checklist)

## Python versions — THE thing that bit you
- The analysis scripts (gen_structures.py, sde_raphael/gen_decks.py,
  sde_raphael/parse_golden.py, train_residual.py) use dataclasses + f-strings,
  so they need Python >= 3.7. Use a MODERN python3 (3.8+).
- `source env.sh` puts the Sentaurus-bundled python 3.6 on your PATH, which is
  why the scripts failed there. So:
  - run the Python analysis in a shell that has NOT sourced env.sh
    (or call the system python by full path, e.g. /usr/bin/python3);
  - `source env.sh` ONLY for the field solver (sde, raphael_fx) in step 2.
- Quick check: `python3 --version` should print 3.7 or higher before steps 1/3/4.

## Folder layout

    <root>/
      config.py  models.py  gen_structures.py  train_residual.py
      geometry/<id>.json                      # per-structure geometry (source of truth)
      sde_raphael/
        gen_decks.py  run_all.sh  env.sh  parse_golden.py
        runs/<id>/{sde_dvs.cmd, rcfx.cmd, opt_rcfx.*.spi}

## Steps

1. (already done — only to regenerate) structures + decks, MODERN python3:

       python3 gen_structures.py           # -> geometry/ + structures.csv
       python3 sde_raphael/gen_decks.py    # -> sde_raphael/runs/<id>/{sde_dvs.cmd,rcfx.cmd}

2. Field solver (Sentaurus shell):

       cd sde_raphael && source ./env.sh && ./run_all.sh

3. Build the dataset — MODERN python3, do NOT source env.sh:

       cd sde_raphael && python3 parse_golden.py      # or /usr/bin/python3 parse_golden.py

   Writes ../structures_golden.csv with analytical + golden + %error in ONE table
   (it recomputes the analytical itself from geometry/ + models.py, so it never
   depends on a stale structures.csv — that was the bug: your old structures.csv
   had empty/renamed analytical columns). It prints: #structures, #with golden,
   mean|err| on R (~0) and on Cg (large = neighbor shielding).

4. Train + figures — MODERN python3:

       cd .. && python3 train_residual.py             # add --demo to run without golden

   Prints the three-row table (analytical / ML median / ML optimism-safe) and writes
   figs/signed_error.png, figs/scatter.png.

## What to sanity-check yourself (so every step is trustworthy)
- err_R_pct ~ 0 everywhere: R is the pure formula Rsheet*L/w, and it matches the
  field solver exactly. (If not 0, something is wrong with units/parsing.)
- err_Cg_pct ~ -11% for n_aggr=0: Sakurai ground is slightly low when isolated.
- err_Cg_pct ~ +100% for n_aggr>=1 at min pitch: the closed form ignores NEIGHBOR
  SHIELDING -> this big, systematic residual is exactly what the ML learns.
- err_Cc_pct ~ -9% at min-pitch nearest neighbor; grows at wide spacing / 2nd ring
  (the coupling anchor is weakest there; ML corrects it).
- train_residual: analytical MAE ~50%, ML median ~2% (R^2 ~0.999), optimism-safe
  under-prediction ~7%.
