// Cell simulation library for dual-port RAM 16x8 (128bit)
// Used by Yosys for BRAM mapping inference

module dual_port_ram (
  input clk,
  input [3:0] waddr,
  input [3:0] raddr,
  input [7:0] d_in,
  input wen,
  input ren,
  output reg [7:0] d_out
);

  // 128-bit memory: 16 addresses x 8 bits
  reg [7:0] ram [0:15];

  // Write operation
  always @(posedge clk) begin
    if (wen) begin
      ram[waddr] <= d_in;
    end
  end

  // Read operation
  always @(posedge clk) begin
    if (ren) begin
      d_out <= ram[raddr];
    end
  end

endmodule