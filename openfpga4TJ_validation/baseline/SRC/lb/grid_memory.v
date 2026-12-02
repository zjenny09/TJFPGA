//-------------------------------------------
//	FPGA Synthesizable Verilog Netlist
//	Description: Verilog modules for physical tile: memory]
//	Author: Xifan TANG
//	Organization: University of Utah
//	Date: Sun Apr 26 19:42:04 2026
//-------------------------------------------
// ----- BEGIN Grid Verilog module: grid_memory -----
//----- Default net type -----
`default_nettype none

// ----- Verilog module for grid_memory -----
module grid_memory(clk,
                   right_width_0_height_0_subtile_0__pin_waddr_0_,
                   right_width_0_height_0_subtile_0__pin_waddr_1_,
                   right_width_0_height_0_subtile_0__pin_raddr_0_,
                   right_width_0_height_0_subtile_0__pin_raddr_1_,
                   right_width_0_height_0_subtile_0__pin_d_in_0_,
                   right_width_0_height_0_subtile_0__pin_d_in_1_,
                   right_width_0_height_0_subtile_0__pin_d_in_2_,
                   right_width_0_height_0_subtile_0__pin_d_in_3_,
                   right_width_0_height_0_subtile_0__pin_wen_0_,
                   right_width_0_height_1_subtile_0__pin_waddr_2_,
                   right_width_0_height_1_subtile_0__pin_waddr_3_,
                   right_width_0_height_1_subtile_0__pin_raddr_2_,
                   right_width_0_height_1_subtile_0__pin_raddr_3_,
                   right_width_0_height_1_subtile_0__pin_d_in_4_,
                   right_width_0_height_1_subtile_0__pin_d_in_5_,
                   right_width_0_height_1_subtile_0__pin_d_in_6_,
                   right_width_0_height_1_subtile_0__pin_d_in_7_,
                   right_width_0_height_1_subtile_0__pin_ren_0_,
                   left_width_0_height_0_subtile_0__pin_clk_0_,
                   right_width_0_height_0_subtile_0__pin_d_out_0_,
                   right_width_0_height_0_subtile_0__pin_d_out_1_,
                   right_width_0_height_0_subtile_0__pin_d_out_2_,
                   right_width_0_height_0_subtile_0__pin_d_out_3_,
                   right_width_0_height_1_subtile_0__pin_d_out_4_,
                   right_width_0_height_1_subtile_0__pin_d_out_5_,
                   right_width_0_height_1_subtile_0__pin_d_out_6_,
                   right_width_0_height_1_subtile_0__pin_d_out_7_);
//----- GLOBAL PORTS -----
input [0:0] clk;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_0_subtile_0__pin_waddr_0_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_0_subtile_0__pin_waddr_1_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_0_subtile_0__pin_raddr_0_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_0_subtile_0__pin_raddr_1_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_0_subtile_0__pin_d_in_0_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_0_subtile_0__pin_d_in_1_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_0_subtile_0__pin_d_in_2_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_0_subtile_0__pin_d_in_3_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_0_subtile_0__pin_wen_0_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_1_subtile_0__pin_waddr_2_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_1_subtile_0__pin_waddr_3_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_1_subtile_0__pin_raddr_2_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_1_subtile_0__pin_raddr_3_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_1_subtile_0__pin_d_in_4_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_1_subtile_0__pin_d_in_5_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_1_subtile_0__pin_d_in_6_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_1_subtile_0__pin_d_in_7_;
//----- INPUT PORTS -----
input [0:0] right_width_0_height_1_subtile_0__pin_ren_0_;
//----- INPUT PORTS -----
input [0:0] left_width_0_height_0_subtile_0__pin_clk_0_;
//----- OUTPUT PORTS -----
output [0:0] right_width_0_height_0_subtile_0__pin_d_out_0_;
//----- OUTPUT PORTS -----
output [0:0] right_width_0_height_0_subtile_0__pin_d_out_1_;
//----- OUTPUT PORTS -----
output [0:0] right_width_0_height_0_subtile_0__pin_d_out_2_;
//----- OUTPUT PORTS -----
output [0:0] right_width_0_height_0_subtile_0__pin_d_out_3_;
//----- OUTPUT PORTS -----
output [0:0] right_width_0_height_1_subtile_0__pin_d_out_4_;
//----- OUTPUT PORTS -----
output [0:0] right_width_0_height_1_subtile_0__pin_d_out_5_;
//----- OUTPUT PORTS -----
output [0:0] right_width_0_height_1_subtile_0__pin_d_out_6_;
//----- OUTPUT PORTS -----
output [0:0] right_width_0_height_1_subtile_0__pin_d_out_7_;

//----- BEGIN wire-connection ports -----
//----- END wire-connection ports -----


//----- BEGIN Registered ports -----
//----- END Registered ports -----



// ----- BEGIN Local short connections -----
// ----- END Local short connections -----
// ----- BEGIN Local output short connections -----
// ----- END Local output short connections -----

	logical_tile_memory_mode_memory_ logical_tile_memory_mode_memory__0 (
		.clk(clk),
		.memory_waddr({right_width_0_height_0_subtile_0__pin_waddr_0_, right_width_0_height_0_subtile_0__pin_waddr_1_, right_width_0_height_1_subtile_0__pin_waddr_2_, right_width_0_height_1_subtile_0__pin_waddr_3_}),
		.memory_raddr({right_width_0_height_0_subtile_0__pin_raddr_0_, right_width_0_height_0_subtile_0__pin_raddr_1_, right_width_0_height_1_subtile_0__pin_raddr_2_, right_width_0_height_1_subtile_0__pin_raddr_3_}),
		.memory_d_in({right_width_0_height_0_subtile_0__pin_d_in_0_, right_width_0_height_0_subtile_0__pin_d_in_1_, right_width_0_height_0_subtile_0__pin_d_in_2_, right_width_0_height_0_subtile_0__pin_d_in_3_, right_width_0_height_1_subtile_0__pin_d_in_4_, right_width_0_height_1_subtile_0__pin_d_in_5_, right_width_0_height_1_subtile_0__pin_d_in_6_, right_width_0_height_1_subtile_0__pin_d_in_7_}),
		.memory_wen(right_width_0_height_0_subtile_0__pin_wen_0_),
		.memory_ren(right_width_0_height_1_subtile_0__pin_ren_0_),
		.memory_clk(left_width_0_height_0_subtile_0__pin_clk_0_),
		.memory_d_out({right_width_0_height_0_subtile_0__pin_d_out_0_, right_width_0_height_0_subtile_0__pin_d_out_1_, right_width_0_height_0_subtile_0__pin_d_out_2_, right_width_0_height_0_subtile_0__pin_d_out_3_, right_width_0_height_1_subtile_0__pin_d_out_4_, right_width_0_height_1_subtile_0__pin_d_out_5_, right_width_0_height_1_subtile_0__pin_d_out_6_, right_width_0_height_1_subtile_0__pin_d_out_7_}));

endmodule
// ----- END Verilog module for grid_memory -----

//----- Default net type -----
`default_nettype wire



// ----- END Grid Verilog module: grid_memory -----

