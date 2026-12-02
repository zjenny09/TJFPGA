`timescale 1ns/1ps
`default_nettype none
// Logical source smoke model only. No initialization or fabricated reset.
module \$_DFF_P_ (input wire C, input wire D, output reg Q);
    always @(posedge C) Q <= D;
endmodule
`default_nettype wire
