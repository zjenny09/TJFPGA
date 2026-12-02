`timescale 1ns / 1ps

// 8-bit ALU module with registered outputs (sequential logic)
module alu8 (
  input clk,
  input [7:0] a,
  input [7:0] b,
  input [2:0] op,
  output reg [7:0] result,
  output reg overflow
);

  // Intermediate variables with extended width for carry/borrow detection
  wire [8:0] add_result = {1'b0, a} + {1'b0, b};
  wire [8:0] sub_result = {1'b0, a} - {1'b0, b};

  always @(posedge clk) begin
    case (op)
      3'b000: begin  // add
        result <= add_result[7:0];
        overflow <= add_result[8];
      end
      3'b001: begin  // sub
        result <= sub_result[7:0];
        overflow <= sub_result[8];
      end
      3'b010: begin  // and
        result <= a & b;
        overflow <= 1'b0;
      end
      3'b011: begin  // or
        result <= a | b;
        overflow <= 1'b0;
      end
      3'b100: begin  // xor
        result <= a ^ b;
        overflow <= 1'b0;
      end
      3'b101: begin  // not
        result <= ~a;
        overflow <= 1'b0;
      end
      3'b110: begin  // shift left
        result <= a << 1;
        overflow <= a[7];
      end
      3'b111: begin  // shift right
        result <= a >> 1;
        overflow <= 1'b0;
      end
      default: begin
        result <= 8'b0;
        overflow <= 1'b0;
      end
    endcase
  end

endmodule