module ram_test(input clk, input [11:0] waddr, input [11:0] raddr,
                input [23:0] data_in, input [2:0] wen, input [2:0] ren,
                output [23:0] data_out);
  (* keep = 1 *) dual_port_ram ram_0 (.clk(clk), .waddr(waddr[0 +: 4]), .raddr(raddr[0 +: 4]), .d_in(data_in[0 +: 8]), .wen(wen[0]), .ren(ren[0]), .d_out(data_out[0 +: 8]));
  (* keep = 1 *) dual_port_ram ram_1 (.clk(clk), .waddr(waddr[4 +: 4]), .raddr(raddr[4 +: 4]), .d_in(data_in[8 +: 8]), .wen(wen[1]), .ren(ren[1]), .d_out(data_out[8 +: 8]));
  (* keep = 1 *) dual_port_ram ram_2 (.clk(clk), .waddr(waddr[8 +: 4]), .raddr(raddr[8 +: 4]), .d_in(data_in[16 +: 8]), .wen(wen[2]), .ren(ren[2]), .d_out(data_out[16 +: 8]));
endmodule
