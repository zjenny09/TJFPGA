// Logical source simulation uses the same frozen synchronous read-first model.
// Yosys reads this file with -lib, preserving dual_port_ram as a native macro.
module dual_port_ram (
  input clk,
  input [3:0] waddr,
  input [3:0] raddr,
  input [7:0] d_in,
  input wen,
  input ren,
  output [7:0] d_out
);
  dpram_16x8 storage (
    .clk(clk), .waddr(waddr), .raddr(raddr), .d_in(d_in),
    .wen(wen), .ren(ren), .d_out(d_out)
  );
endmodule
