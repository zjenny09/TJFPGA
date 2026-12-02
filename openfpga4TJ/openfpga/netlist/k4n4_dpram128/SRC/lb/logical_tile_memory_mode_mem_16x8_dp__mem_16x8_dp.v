//-------------------------------------------
//	FPGA Synthesizable Verilog Netlist
//	Description: Verilog modules for primitive pb_type: mem_16x8_dp
//	Author: Xifan TANG
//	Organization: University of Utah
//	Date: Sun Apr 26 19:42:04 2026
//-------------------------------------------
//----- Default net type -----
`default_nettype none

// ----- Verilog module for logical_tile_memory_mode_mem_16x8_dp__mem_16x8_dp -----
module logical_tile_memory_mode_mem_16x8_dp__mem_16x8_dp(clk,
                                                         mem_16x8_dp_waddr,
                                                         mem_16x8_dp_raddr,
                                                         mem_16x8_dp_d_in,
                                                         mem_16x8_dp_wen,
                                                         mem_16x8_dp_ren,
                                                         mem_16x8_dp_d_out,
                                                         mem_16x8_dp_clk);
//----- GLOBAL PORTS -----
input [0:0] clk;
//----- INPUT PORTS -----
input [0:3] mem_16x8_dp_waddr;
//----- INPUT PORTS -----
input [0:3] mem_16x8_dp_raddr;
//----- INPUT PORTS -----
input [0:7] mem_16x8_dp_d_in;
//----- INPUT PORTS -----
input [0:0] mem_16x8_dp_wen;
//----- INPUT PORTS -----
input [0:0] mem_16x8_dp_ren;
//----- OUTPUT PORTS -----
output [0:7] mem_16x8_dp_d_out;
//----- CLOCK PORTS -----
input [0:0] mem_16x8_dp_clk;

//----- BEGIN wire-connection ports -----
wire [0:3] mem_16x8_dp_waddr;
wire [0:3] mem_16x8_dp_raddr;
wire [0:7] mem_16x8_dp_d_in;
wire [0:0] mem_16x8_dp_wen;
wire [0:0] mem_16x8_dp_ren;
wire [0:7] mem_16x8_dp_d_out;
wire [0:0] mem_16x8_dp_clk;
//----- END wire-connection ports -----


//----- BEGIN Registered ports -----
//----- END Registered ports -----



// ----- BEGIN Local short connections -----
// ----- END Local short connections -----
// ----- BEGIN Local output short connections -----
// ----- END Local output short connections -----

	dpram_16x8 dpram_16x8_0_ (
		.clk(clk),
		.waddr(mem_16x8_dp_waddr[0:3]),
		.raddr(mem_16x8_dp_raddr[0:3]),
		.d_in(mem_16x8_dp_d_in[0:7]),
		.wen(mem_16x8_dp_wen),
		.ren(mem_16x8_dp_ren),
		.d_out(mem_16x8_dp_d_out[0:7]));

endmodule
// ----- END Verilog module for logical_tile_memory_mode_mem_16x8_dp__mem_16x8_dp -----

//----- Default net type -----
`default_nettype wire



