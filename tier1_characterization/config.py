"""
Technology + sweep configuration for the interconnect-structure dataset.

IMPORTANT: the numbers below are GENERIC PLACEHOLDERS so the pipeline runs
end-to-end today. Replace them with the real values from the PDK you will
field-solve against (e.g., Nangate45 or SKY130 metal stack) before trusting
any analytical baseline. Every field is documented so you know what to swap.

Units: length in micrometers (um), capacitance in femtofarads (fF),
resistance in ohms, time in picoseconds (ps).
"""
from dataclasses import dataclass, field


# vacuum permittivity in fF/um  (8.854e-12 F/m -> 8.854e-3 fF/um)
EPS0_FF_PER_UM = 8.854e-3


@dataclass
class LayerTech:
    name: str              # metal layer label, e.g. "M3"
    thickness: float       # conductor thickness T (um)  -> drives lateral coupling
    h_bottom: float        # dielectric gap to the ground plane below (um)
    h_top: float           # dielectric gap to the ground plane above (um)
    rsheet: float          # sheet resistance (ohm/square)
    min_w: float           # DRC minimum width (um)
    min_s: float           # DRC minimum spacing (um)
    k_dielectric: float = 4.2   # relative permittivity of the surrounding dielectric


@dataclass
class DriverLoad:
    """Simple driver + receiver model used only for the Elmore delay baseline."""
    r_driver_ohm: float = 5000.0   # effective driver on-resistance (ohm) - rough 2nm inverter
    c_load_ff: float = 0.5         # receiver pin cap (fF) - small at 2nm


@dataclass
class SweepSpec:
    """Multiplicative sweep over DRC minimums + absolute length / aggressor sweep."""
    width_mult: tuple = (1.0, 2.0, 3.0)          # x min_w
    spacing_mult: tuple = (1.0, 2.0, 3.0, 5.0)   # x min_s
    length_um: tuple = (2.0, 10.0, 50.0)         # parallel run length
    n_aggressors: tuple = (0, 1, 2)              # neighbors on each side (symmetric)


@dataclass
class TechConfig:
    # Real GT2N (2nm GAAFET + BSPDN) BEOL stack, taken from nxtgrd/GT2.itf.
    # h_bottom/h_top are a first-order proxy = (dielectric_thickness - metal_thickness)
    # from the ITF (= metal thickness for these layers). Deliberately rough: the
    # field solver on the true multi-conductor geometry is the ground truth, and
    # the residual model corrects this approximation.
    # Three representative signal layers: fine-pitch local / intermediate / semi-global.
    layers: list = field(default_factory=lambda: [
        LayerTech(name="M2", thickness=0.024, h_bottom=0.024, h_top=0.024,
                  rsheet=7.461, min_w=0.012, min_s=0.012, k_dielectric=2.4),
        LayerTech(name="M5", thickness=0.042, h_bottom=0.042, h_top=0.042,
                  rsheet=3.506, min_w=0.021, min_s=0.021, k_dielectric=2.5),
        LayerTech(name="M8", thickness=0.076, h_bottom=0.076, h_top=0.076,
                  rsheet=1.009, min_w=0.038, min_s=0.038, k_dielectric=2.5),
    ])
    driver_load: DriverLoad = field(default_factory=DriverLoad)
    sweep: SweepSpec = field(default_factory=SweepSpec)


DEFAULT = TechConfig()
