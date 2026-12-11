"""
Physics-anchored, optimism-safe residual model for interconnect parasitics.

Idea: the analytical baseline (models.py: Sakurai ground + coupling, exact R)
already captures R, isolated ground cap and near-neighbor coupling. The ML
model learns only the RESIDUAL to the Raphael FX golden -- in practice this is
dominated by NEIGHBOR SHIELDING of the ground cap. We learn it as a log-ratio
correction so predictions stay near the physical anchor:

    Cg_pred = Cg_anal * exp( f_g(features) )
    Cc_pred = Cc_anal * exp( f_c(features) )

Optimism-safe: capacitance is predicted with QUANTILE regression. Under-
predicting cap -> optimistic delay -> silicon risk, so the "safe" prediction
uses an UPPER quantile (cap biased slightly high => delay conservative). The
(upper - lower) spread is a per-net uncertainty for selective fallback.

Usage:
    python3 train_residual.py                 # trains on structures_golden.csv
    python3 train_residual.py --demo          # synthesizes a golden to run now
Outputs: metrics to stdout, figs/signed_error.png and figs/scatter.png
"""
from __future__ import annotations
import argparse
import os
import sys

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import train_test_split

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from config import DEFAULT  # noqa: E402

RSHEET = {L.name: L.rsheet for L in DEFAULT.layers}
THICK = {L.name: L.thickness for L in DEFAULT.layers}
KMAP = {L.name: L.k_dielectric for L in DEFAULT.layers}
FEATURES = ["w", "spacing", "length", "n_aggr", "thickness", "k", "rsheet",
            "anal_Cg", "anal_Cc"]
ALPHA_LO, ALPHA_HI = 0.10, 0.90   # 10-90 band; HI = optimism-safe (conservative) cap


def load(demo):
    """Read the self-contained dataset written by sde_raphael/parse_golden.py."""
    gpath = os.path.join(HERE, "structures_golden.csv")
    if not os.path.exists(gpath):
        sys.exit("structures_golden.csv not found -- run sde_raphael/parse_golden.py first.")
    df = pd.read_csv(gpath)
    df = df.rename(columns={"w_um": "w", "spacing_um": "spacing", "length_um": "length"})
    df["thickness"] = df["layer"].map(THICK)
    df["k"] = df["layer"].map(KMAP)
    df["rsheet"] = df["layer"].map(RSHEET)
    df["anal_Cg"] = pd.to_numeric(df["Cg_anal_ff"], errors="coerce")
    df["anal_Cc"] = pd.to_numeric(df["Cc_anal_ff"], errors="coerce").fillna(0.0)

    if not demo:
        df["Cg_gold"] = pd.to_numeric(df["Cg_gold_ff"], errors="coerce")
        df["Cc_gold"] = pd.to_numeric(df["Cc_gold_ff"], errors="coerce").fillna(0.0)
        before = len(df)
        df = df.dropna(subset=["Cg_gold"]).reset_index(drop=True)
        print(f"Loaded {len(df)}/{before} structures with Raphael golden.")
        if len(df) == 0:
            sys.exit("No golden values present -- run the Raphael sweep + parse_golden first.")
    else:
        rng = np.random.default_rng(0)
        shield = 1.0 / (1.0 + 1.1 * df["n_aggr"] * (df["spacing"].min() / df["spacing"]))
        df["Cg_gold"] = df["anal_Cg"] * 1.13 * shield * np.exp(rng.normal(0, 0.05, len(df)))
        df["Cc_gold"] = df["anal_Cc"] * 1.08 * np.exp(rng.normal(0, 0.06, len(df)))
        df.loc[df["n_aggr"] == 0, "Cc_gold"] = 0.0
        print(f"DEMO: synthesized golden for {len(df)} structures (placeholder).")
    return df


def fit_quantiles(Xtr, ytr, alphas):
    out = {}
    for a in alphas:
        m = GradientBoostingRegressor(loss="quantile", alpha=a,
                                      n_estimators=300, max_depth=3,
                                      learning_rate=0.05, subsample=0.9)
        m.fit(Xtr, ytr)
        out[a] = m
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()

    df = load(args.demo)
    df = df[df["anal_Cg"] > 0].copy()
    # log-ratio residual targets
    df["res_g"] = np.log(df["Cg_gold"] / df["anal_Cg"])
    mask_c = (df["n_aggr"] > 0) & (df["anal_Cc"] > 0) & (df["Cc_gold"] > 0)
    df["res_c"] = np.where(mask_c, np.log(df["Cc_gold"].clip(lower=1e-9) / df["anal_Cc"].clip(lower=1e-9)), 0.0)

    X = df[FEATURES].to_numpy(float)
    idx = np.arange(len(df))
    itr, ite = train_test_split(idx, test_size=0.25, random_state=1)

    # ground residual quantile models
    gq = fit_quantiles(X[itr], df["res_g"].to_numpy()[itr], [ALPHA_LO, 0.5, ALPHA_HI])
    # coupling residual (only on coupled rows) median + safe
    cmask_tr = itr[df["n_aggr"].to_numpy()[itr] > 0]
    cq = fit_quantiles(X[cmask_tr], df["res_c"].to_numpy()[cmask_tr], [ALPHA_LO, 0.5, ALPHA_HI])

    te = ite
    anal_g, anal_c = df["anal_Cg"].to_numpy(), df["anal_Cc"].to_numpy()
    gold_g, gold_c = df["Cg_gold"].to_numpy(), df["Cc_gold"].to_numpy()

    def predict(models, anchor, rows):
        return {a: anchor[rows] * np.exp(models[a].predict(X[rows])) for a in models}

    pg = predict(gq, anal_g, te)
    pc = predict(cq, anal_c, te)

    # effective cap (MCF=1) = ground + total coupling
    def ceff(cg, cc):
        return cg + cc
    gold_eff = ceff(gold_g[te], gold_c[te])
    anal_eff = ceff(anal_g[te], anal_c[te])
    med_eff = ceff(pg[0.5], pc[0.5])
    safe_eff = ceff(pg[ALPHA_HI], pc[ALPHA_HI])
    unc = ceff(pg[ALPHA_HI] - pg[ALPHA_LO], pc[ALPHA_HI] - pc[ALPHA_LO])

    def stats(pred, name):
        se = (pred - gold_eff) / gold_eff * 100.0
        opt = np.mean(pred < gold_eff) * 100.0
        mae = np.mean(np.abs(se))
        print(f"  {name:16} MAE={mae:5.1f}%  mean={se.mean():+5.1f}%  "
              f"optimistic(under-pred)={opt:4.0f}%")
        return se

    print("\nEffective-cap error on held-out structures (vs Raphael golden):")
    se_base = stats(anal_eff, "analytical")
    se_med = stats(med_eff, "ML median")
    se_safe = stats(safe_eff, "ML optimism-safe")

    r2 = 1 - np.sum((med_eff - gold_eff) ** 2) / np.sum((gold_eff - gold_eff.mean()) ** 2)
    print(f"\n  ML median R^2 (effective cap) = {r2:.3f}")
    print(f"  mean per-net uncertainty band = {np.mean(unc):.3f} fF")

    # ---- figures ----
    figs = os.path.join(HERE, "figs")
    os.makedirs(figs, exist_ok=True)
    INK, BLU, ORG = "#0E1726", "#2F6BF2", "#E08A2B"

    plt.figure(figsize=(7, 4.2))
    bins = np.linspace(-120, 120, 49)
    plt.hist(se_base, bins=bins, color=ORG, alpha=0.55, label="analytical baseline")
    plt.hist(se_med, bins=bins, color=BLU, alpha=0.55, label="ML median")
    plt.hist(se_safe, bins=bins, color=INK, alpha=0.75, histtype="step", linewidth=2,
             label="ML optimism-safe")
    plt.axvline(0, color="#888", lw=1)
    plt.xlabel("signed error of effective cap  (pred - golden)/golden  [%]")
    plt.ylabel("count")
    plt.title("Optimistic tail collapses under the optimism-safe model")
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(figs, "signed_error.png"), dpi=150)
    plt.close()

    plt.figure(figsize=(5.2, 5.2))
    lim = max(gold_eff.max(), med_eff.max()) * 1.05
    plt.plot([0, lim], [0, lim], color="#888", lw=1)
    plt.scatter(gold_eff, anal_eff, s=16, color=ORG, alpha=0.5, label="analytical")
    plt.scatter(gold_eff, med_eff, s=16, color=BLU, alpha=0.7, label=f"ML (R²={r2:.2f})")
    plt.xlabel("Raphael FX golden effective cap [fF]")
    plt.ylabel("predicted effective cap [fF]")
    plt.title("Predicted vs field-solver truth")
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(figs, "scatter.png"), dpi=150)
    plt.close()

    # feature importance of the ground-cap residual model (where shielding lives)
    imp = gq[0.5].feature_importances_
    order = np.argsort(imp)
    print("\nGround-residual feature importance (top first):")
    for i in order[::-1]:
        print(f"  {FEATURES[i]:10} {imp[i]:.3f}")
    plt.figure(figsize=(6.2, 4.2))
    plt.barh([FEATURES[i] for i in order], imp[order], color=BLU)
    plt.xlabel("importance — ground-cap residual model")
    plt.title("The residual model keys on neighbor count & spacing (= shielding)")
    plt.tight_layout()
    plt.savefig(os.path.join(figs, "feature_importance.png"), dpi=150)
    plt.close()
    print(f"\nFigures -> {figs}/signed_error.png , scatter.png , feature_importance.png")


if __name__ == "__main__":
    main()
