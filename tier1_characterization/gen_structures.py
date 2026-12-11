"""
Generate the parameterized interconnect-structure dataset.

For every (layer, width, spacing, length, #aggressors) combination it:
  1. records the physical parameters,
  2. computes the analytical BASELINE (Elmore + Miller + simple caps),
  3. emits the exact 3D GEOMETRY (conductor boxes + dielectric planes) as JSON,
     ready to be written into a field-solver deck once the Raphael FX syntax
     is locked.

Outputs:
  structures.csv          one row per structure + analytical baseline columns
  geometry/<id>.json       per-structure conductor geometry (coordinates in um)

Run:  python3 gen_structures.py
"""
from __future__ import annotations
import csv
import json
import os

from config import DEFAULT, LayerTech
from models import analytical_baseline

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
GEOM_DIR = os.path.join(OUT_DIR, "geometry")


def build_geometry(layer: LayerTech, w: float, spacing: float, length: float,
                   n_aggr: int) -> dict:
    """
    Victim wire centered at x=0 on the layer. Aggressors placed symmetrically at
    pitch (w + spacing). Ground planes modeled as z-planes above and below.
    Coordinates in um; wire runs along y from 0..length.
    """
    z_bot = layer.h_bottom                      # bottom of conductor
    z_top = z_bot + layer.thickness             # top of conductor
    conductors = []

    def box(name, xc):
        return {
            "name": name,
            "x_min": xc - w / 2.0, "x_max": xc + w / 2.0,
            "y_min": 0.0, "y_max": length,
            "z_min": z_bot, "z_max": z_top,
        }

    conductors.append(box("victim", 0.0))
    pitch = w + spacing
    for i in range(1, n_aggr + 1):
        conductors.append(box(f"aggr_L{i}", -i * pitch))
        conductors.append(box(f"aggr_R{i}", +i * pitch))

    return {
        "layer": layer.name,
        "k_dielectric": layer.k_dielectric,
        "params": {"w": w, "spacing": spacing, "length": length,
                   "n_aggr": n_aggr, "thickness": layer.thickness},
        "conductors": conductors,
        "ground_plane_below_z": 0.0,
        "ground_plane_above_z": z_top + layer.h_top,
    }


def main():
    cfg = DEFAULT
    os.makedirs(GEOM_DIR, exist_ok=True)
    rows = []
    sid = 0
    for layer in cfg.layers:
        for wm in cfg.sweep.width_mult:
            for sm in cfg.sweep.spacing_mult:
                for length in cfg.sweep.length_um:
                    for n_aggr in cfg.sweep.n_aggressors:
                        w = round(layer.min_w * wm, 4)
                        spacing = round(layer.min_s * sm, 4)
                        # spacing is irrelevant with no aggressors -> dedup
                        if n_aggr == 0 and sm != cfg.sweep.spacing_mult[0]:
                            continue
                        sid += 1
                        struct_id = f"S{sid:04d}"
                        base = analytical_baseline(layer, cfg.driver_load,
                                                   w, spacing, length, n_aggr)
                        geom = build_geometry(layer, w, spacing, length, n_aggr)
                        with open(os.path.join(GEOM_DIR, f"{struct_id}.json"), "w") as f:
                            json.dump(geom, f, indent=2)
                        rows.append({
                            "id": struct_id,
                            "layer": layer.name,
                            "width_um": w,
                            "spacing_um": spacing,
                            "length_um": length,
                            "n_aggr": n_aggr,
                            "thickness_um": layer.thickness,
                            "k": layer.k_dielectric,
                            **{k: round(v, 6) for k, v in base.items()},
                            # golden columns to be filled from Raphael FX later:
                            "C_ground_golden_ff": "",
                            "C_couple_total_golden_ff": "",
                        })

    csv_path = os.path.join(OUT_DIR, "structures.csv")
    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"Generated {len(rows)} structures")
    print(f"  manifest : {csv_path}")
    print(f"  geometry : {GEOM_DIR}/<id>.json")
    # quick summary
    by_layer = {}
    for r in rows:
        by_layer[r["layer"]] = by_layer.get(r["layer"], 0) + 1
    print("  per layer:", by_layer)


if __name__ == "__main__":
    main()
