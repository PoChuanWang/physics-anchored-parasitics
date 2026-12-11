"""
Deliberately simple CLOSED-FORM analytical models = the physics ANCHOR / baseline.

These are intentionally first-order (parallel-plate area cap + lateral coupling,
lumped Elmore delay, Miller coupling factor). The whole point of the project is
that the ML model learns the RESIDUAL between these cheap estimates and the
Raphael FX field-solver ground truth, so do NOT over-engineer them here.

All caps in fF, resistance in ohm, length in um, delay in ps.
"""
from __future__ import annotations
from config import EPS0_FF_PER_UM, LayerTech, DriverLoad


def eps(layer: LayerTech) -> float:
    """Absolute permittivity of the layer's dielectric, fF/um."""
    return layer.k_dielectric * EPS0_FF_PER_UM


def ground_cap_ff(layer: LayerTech, w: float, length: float) -> float:
    """
    Wire-to-ground capacitance to the planes above and below, using the
    Sakurai-Tamaru single-wire closed form (per plane, per unit length):

        C/L = eps * [ W/H + 0.77 + 1.06*(W/H)^0.25 + 1.06*(T/H)^0.5 ]

    This is the physics ANCHOR: it already includes the dominant fringe and
    sidewall terms (verified against Raphael FX on S0001 to ~10%). The ML
    residual then captures the remaining 3D effects and neighbor shielding.
    Ref: Sakurai & Tamaru, IEEE TED 30(2), 1983.
    """
    e = eps(layer)
    t = layer.thickness

    def one_plane(h: float) -> float:
        wh = w / h
        th = t / h
        return e * length * (wh + 0.77 + 1.06 * (wh ** 0.25) + 1.06 * (th ** 0.5))

    return one_plane(layer.h_bottom) + one_plane(layer.h_top)


def coupling_cap_ff(layer: LayerTech, gap: float, length: float) -> float:
    """
    Lateral coupling to ONE neighbor at edge-to-edge 'gap', Sakurai-Tamaru style
    (sidewall plate term T/gap plus fringe). Verified against Raphael FX on S0005
    nearest-neighbor coupling to ~10%. Neighbor shielding of the ground cap is
    deliberately NOT modeled here -- that is the ML residual's job.
    """
    e = eps(layer)
    tg = layer.thickness / gap
    return e * length * (tg + 0.77 + 1.06 * (tg ** 0.25))


def resistance_ohm(layer: LayerTech, w: float, length: float) -> float:
    return layer.rsheet * (length / w)


def miller_effective_cap_ff(c_ground: float, c_couple_one: float, n_aggr: int,
                            mcf: float = 1.0) -> float:
    """
    Effective cap seen for delay = ground cap + MCF * (total coupling).
    MCF (Miller coupling factor): 0 both switch same direction, 1 aggressor
    static, 2 aggressor switches opposite (worst case). n_aggr neighbors per side.
    """
    return c_ground + mcf * (c_couple_one * n_aggr)


def elmore_delay_ps(r_driver: float, r_wire: float, c_eff: float,
                    c_load: float) -> float:
    """
    Lumped pi-model Elmore delay for driver -> wire -> receiver.
    t = 0.69 * [ Rd*(Cw + CL) + Rw*(Cw/2 + CL) ]
    Rd, Rw in ohm; Cw=c_eff, CL in fF -> ohm*fF = 1e-15 s = 1e-3 ps.
    """
    t_s = 0.69 * (r_driver * (c_eff + c_load) + r_wire * (c_eff / 2.0 + c_load))
    # ohm*fF = 1e-15 s; convert to ps (1e-12 s): multiply by 1e-3
    return t_s * 1e-3


def analytical_baseline(layer: LayerTech, driver_load: DriverLoad,
                        w: float, spacing: float, length: float, n_aggr: int):
    """
    Return the full baseline dict for one structure. Aggressors sit on BOTH
    sides at rings 1..n_aggr; ring i has edge-to-edge gap = i*(w+spacing) - w.
    """
    cg = ground_cap_ff(layer, w, length)
    pitch = w + spacing
    cc_near = 0.0
    cc_total = 0.0
    for i in range(1, n_aggr + 1):
        gap = i * pitch - w
        cci = coupling_cap_ff(layer, gap, length)
        if i == 1:
            cc_near = cci
        cc_total += 2.0 * cci          # neighbor on each side
    r = resistance_ohm(layer, w, length)
    c_eff_mcf1 = cg + 1.0 * cc_total   # Miller: aggressor static
    c_eff_mcf2 = cg + 2.0 * cc_total   # Miller: aggressor switching opposite
    return {
        "C_ground_ff": cg,
        "C_couple_per_aggr_ff": cc_near,
        "C_couple_total_ff": cc_total,
        "R_wire_ohm": r,
        "C_eff_mcf1_ff": c_eff_mcf1,
        "C_eff_mcf2_ff": c_eff_mcf2,
        "delay_mcf1_ps": elmore_delay_ps(driver_load.r_driver_ohm, r, c_eff_mcf1,
                                         driver_load.c_load_ff),
        "delay_mcf2_ps": elmore_delay_ps(driver_load.r_driver_ohm, r, c_eff_mcf2,
                                         driver_load.c_load_ff),
    }
