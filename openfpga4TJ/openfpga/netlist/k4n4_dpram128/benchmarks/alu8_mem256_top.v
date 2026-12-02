`timescale 1ns / 1ps

// Top module: ALU8 + MEM256
// Demonstrates integrated design using ALU and 256-bit RAM

module alu8_mem256_top (
  input clk,
  input [7:0] a,
  input [7:0] b,
  input [2:0] alu_op,
  input [4:0] mem_addr,
  input mem_wen,
  input mem_ren,
  input mem_store_result,  // 1: store ALU result to memory, 0: use direct data_in
  input [7:0] data_in,
  output [7:0] alu_result,
  output overflow,
  output [7:0] mem_data_out
);

  // ALU instance
  alu8 u_alu (
    .clk(clk),
    .a(a),
    .b(b),
    .op(alu_op),
    .result(alu_result),
    .overflow(overflow)
  );

  // Memory data input selection
  wire [7:0] mem_d_in = mem_store_result ? alu_result : data_in;

  // Memory instance
  mem256 u_mem (
    .waddr(mem_addr),
    .raddr(mem_addr),
    .d_in(mem_d_in),
    .wen(mem_wen),
    .ren(mem_ren),
    .clk(clk),
    .d_out(mem_data_out)
  );

endmodule