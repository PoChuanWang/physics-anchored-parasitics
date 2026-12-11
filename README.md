# Physics-Anchored, Signoff-Safe Interconnect Parasitic Prediction

A two-tier method for predicting interconnect **coupling capacitance** at the 2 nm node.
A closed-form physics model carries the first-order coupling; a small machine-learning
model learns **only the residual** it misses — physically, the **neighbor shielding** the
formula cannot see. The estimate is biased **optimism-safe** for timing and validated
end-to-end on a real routed design down to PrimeTime sign-off.

> NVIDIA ASIC-PD Internship — Business Challenge 2027
> Po-Chuan (Morris) Wang · Nanoelectronics Research Lab, Georgia Institute of Technology · Advisor: Prof. Azad Naeemi

---

## Motivation

At 2 nm, coupling capacitance sets timing — but the tools that predict it reliably run
only at the very end of the flow, when geometry is frozen. **Reliable extraction arrives too
late; early estimates are too rough for physical-design decisions.**

- **12 nm** M2 minimum pitch on the GT2N PDK — effectively a neighbor beside every wire.
- Coupling is a **median 37%** of a net's capacitance, and dominates the worst-coupled nets.
- The extraction dilemma: early estimates are fast but crude; StarRC/OpenRCX are signoff-grade
  but need post-route geometry; a 3D field solver is the truth but far too slow per net.

## Method

**Physics-anchored residual learning**, in three parts:

1. **Physics anchor** — analytical Sakurai-Tamaru coupling from width, spacing, overlap,
   metal thickness and dielectric. Zero training.
2. **Learned correction** — a gradient-boosted tree predicts the *residual* to the golden
   truth (dominated by neighbor shielding), as a log-ratio correction so predictions stay
   near the physical anchor.
3. **Safe decisions** — a quantile (pinball) objective at tau = [0.10, 0.50, 0.90]; the 0.90
   quantile never under-predicts coupling, so the estimate is safe for timing.

The model predicts **coupling capacitance only**. Resistance is geometry-determined
(Rsheet * L/W, exact); **delay is still computed by PrimeTime**. The method does
**not** replace signoff extraction.

**Two tiers:**

- **Tier 1 — offline characterization.** 243 parametric victim-aggressor structures through
  Sentaurus SDE + Raphael FX (3D field solver, absolute truth); the model learns the residual.
- **Tier 2 — physical-design validation.** A routed AES-128 on the GT2N 2 nm PDK, with
  OpenRCX as golden coupling and PrimeTime for timing.

## Results

| Validation point | Metric | Result |
|---|---|---|
| Tier-1 vs 3D field solver (parametric) | MAE / R2 | **1.7% / 0.999** |
| In-loop coupling, routed AES (test > 1 fF) | MAE / R2 | **8.1% / 0.982** |
|   learned GNN on the same anchor | MAE / R2 | 9.1% / 0.980 |
| Timing — ML vs golden WNS | error | **1.5 ps** (coupling-blind baseline: 471 ps optimistic) |
| Timing — optimism-safe variant | WNS | -87 ps (~7 ps pessimistic, never optimistic) |
| Pre-route top-5% risk ranking | recall | **87%** (pure analytical, no labels: 85%) |

Key findings: physics-as-a-feature **beats** a learned GNN; the 0.90-quantile estimate covers
golden coupling on **90.0%** of ~157k nets by construction; pre-route, the bottleneck is
geometry estimation, not the physics.

## Repository layout

```
physics-anchored-parasitics/
tier1_characterization/     Stage 1 - field-solver characterization
  config.py
  models.py
  gen_structures.py
  train_residual.py
  REPRODUCE.md
tier2_design/                Stage 2 - real routed AES-128 (GT2N 2 nm)
  orfs_flow/                 u25/u40/u55 config.mk + run_all.sh (utilization sweep)
  feature_extraction/
  spef_rescale.py
  timing.tcl
data/
  structures_golden.csv
  net_cap_golden.csv
  predictions.csv
```

## Built on

- **GT2N** — open-source 2 nm nanosheet-GAAFET PDK with backside power delivery
  (D. E. Shim, P. Kumar, D. Jang, A. Naeemi, Georgia Tech, 2025).
- **OpenROAD / OpenRCX** — open-source place-and-route and parasitic extraction.
- **Synopsys** Sentaurus SDE, Raphael FX, PrimeTime.
- Anchor model: T. Sakurai & K. Tamaru, *Simple formulas for two- and three-dimensional
  capacitances*, IEEE TED, 1983.

## Author

**Po-Chuan (Morris) Wang** — Graduate Research Assistant, Nanoelectronics Research Lab,
Georgia Institute of Technology.

## License

Released under the MIT License — see `LICENSE`.
