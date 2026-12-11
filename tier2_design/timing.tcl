# PrimeTime: read netlist + GT2N libs + SDC + one SPEF, report WNS (+ full QoR).
# Run once per SPEF via env vars:  NETLIST, SDC, TOP, SPEF
# Example: pt_shell -f timing.tcl   (with those env vars exported)

set lib_dir /nethome/pwang429/OpenROAD-flow-scripts/flow/platforms/gt2n/lib
set_app_var link_library "* $lib_dir/gt2_6t_w31_svt_tt_0p7v25c.lib $lib_dir/gt2_6t_w31_lvt_tt_0p7v25c.lib"

read_verilog $env(NETLIST)
link_design $env(TOP)
read_sdc $env(SDC)

read_parasitics -format spef $env(SPEF)
update_timing -full

set p   [get_timing_paths -delay_type max -nworst 1 -max_paths 1]
set wns [get_attribute $p slack]
puts "=== PT_RESULT  SPEF=$env(SPEF)  WNS=$wns ==="

# full QoR (includes TNS) to a file
report_qor > "qor_[file tail $env(SPEF)].rpt"
exit
