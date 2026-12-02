//-------------------------------------------
//	FPGA Synthesizable Verilog Netlist
//	Description: Fabric Netlist Summary
//	Author: Xifan TANG
//	Organization: University of Utah
//	Date: Sun Apr 26 19:42:04 2026
//-------------------------------------------
// ------ Include defines: preproc flags -----
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/fpga_defines.v"

// ------ Include user-defined netlists -----
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/models/dff.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/models/latch.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/models/gpio.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/models/dpram128.v"
// ------ Include primitive module netlists -----
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/sub_module/inv_buf_passgate.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/sub_module/arch_encoder.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/sub_module/local_encoder.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/sub_module/mux_primitives.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/sub_module/muxes.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/sub_module/luts.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/sub_module/wires.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/sub_module/memories.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/sub_module/shift_register_banks.v"

// ------ Include logic block netlists -----
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/logical_tile_io_mode_physical__iopad.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/logical_tile_io_mode_io_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/logical_tile_clb_mode_default__fle_mode_physical__fabric_mode_default__frac_logic_mode_default__frac_lut4.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/logical_tile_clb_mode_default__fle_mode_physical__fabric_mode_default__frac_logic.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/logical_tile_clb_mode_default__fle_mode_physical__fabric_mode_default__ff.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/logical_tile_clb_mode_default__fle_mode_physical__fabric.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/logical_tile_clb_mode_default__fle.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/logical_tile_clb_mode_clb_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/logical_tile_memory_mode_mem_16x8_dp__mem_16x8_dp.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/logical_tile_memory_mode_memory_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/grid_io_top.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/grid_io_right.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/grid_io_bottom.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/grid_io_left.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/grid_clb.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/lb/grid_memory.v"

// ------ Include routing module netlists -----
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_0__0_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_0__1_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_0__6_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_1__0_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_1__1_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_1__2_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_1__6_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_2__0_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_2__1_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_2__2_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_2__6_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_3__0_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_3__1_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_3__6_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_6__0_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_6__1_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/sb_6__6_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/cbx_1__0_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/cbx_1__1_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/cbx_1__6_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/cbx_2__0_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/cbx_2__2_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/cbx_2__6_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/cby_0__1_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/cby_1__1_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/cby_2__1_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/cby_2__2_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/cby_3__1_.v"
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/routing/cby_6__1_.v"

// ------ Include tile module netlists -----

// ------ Include fabric top-level netlists -----
`include "/mnt/d/openFPGA/openfpga4TJ_validation/baseline/SRC/fpga_top.v"

