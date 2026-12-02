`timescale 1ns / 1ps

// 256-bit RAM using behavioral description
// 32 addresses x 8 bits = 256 bits total
// Yosys will infer and map to dual_port_ram primitives
module mem256 (
  input [4:0] waddr,
  input [4:0] raddr,
  input [7:0] d_in,
  input wen,
  input ren,
  input clk,
  output reg [7:0] d_out
);

  // Behavioral memory description for Yosys inference
  reg [7:0] mem [0:31];

  // Write operation
  always @(posedge clk) begin
    if (wen) begin
      mem[waddr] <= d_in;
    end
  end

  // Read operation
  always @(posedge clk) begin
    if (ren) begin
      d_out <= mem[raddr];
    end
  end

endmodule