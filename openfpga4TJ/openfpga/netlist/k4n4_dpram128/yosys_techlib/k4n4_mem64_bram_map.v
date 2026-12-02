// BRAM mapping template for 16x8 dual-port RAM (128bit)
// Maps Yosys $__MY_DPRAM_16x8 to dual_port_ram primitive

module $__MY_DPRAM_16x8 (
  output [7:0] B1DATA,
  input CLK1,
  input [3:0] B1ADDR,
  input [3:0] A1ADDR,
  input [7:0] A1DATA,
  input A1EN,
  input B1EN );

  generate
    dual_port_ram #() _TECHMAP_REPLACE_ (
      .clk    (CLK1),
      .wen    (A1EN),
      .waddr  (A1ADDR),
      .d_in   (A1DATA),
      .ren    (B1EN),
      .raddr  (B1ADDR),
      .d_out  (B1DATA) );
  endgenerate

endmodule