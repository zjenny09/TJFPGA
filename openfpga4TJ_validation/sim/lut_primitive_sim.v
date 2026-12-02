`timescale 1ns/1ps
`default_nettype none
// Optional logical reference only. The acceptance oracle reads actual DUT GPIO.
module \$lut #(
    parameter integer WIDTH = 4,
    parameter [((1 << WIDTH)-1):0] LUT = 0
) (
    input wire [WIDTH-1:0] A,
    output wire Y
);
    assign Y = LUT[A];
endmodule
`default_nettype wire
