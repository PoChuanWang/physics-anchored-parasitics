# ORFS flow configuration — utilization sweep (u25 / u40 / u55)

This folder holds the **per-run customizations** used to place & route AES-128
on the GT2N 2 nm PDK at three block utilizations, via the OpenROAD-flow-scripts
(ORFS) engine. The flow engine itself (synthesis, floorplan, placement, CTS,
routing) is a separate open-source project and is not duplicated here:
https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts

The GT2N platform-level ORFS integration (`flow/platforms/gt2n/config.mk`)
likewise lives upstream in the GT2N PDK repository and is not duplicated here.

Each subfolder is one utilization point in the sweep:

- `u25/` — 25% utilization
- `u40/` — 40% utilization
- `u55/` — 55% utilization

Each contains:
- `config.mk` — per-design ORFS configuration for that run.
- `run_all.sh` — drives the flow for that run.

**Notable customization:** at `u25`, the default `ROUTING_LAYER_ADJUSTMENT`
(0.25) caused detailed-routing congestion (GRT-0232) — counterintuitively,
sparser placement produces longer average wire runs, which can congest more
than denser placement. Lowering it to 0.16 in `u25/config.mk` resolved it.

