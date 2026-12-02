// DFF mapping for k4n4 architecture
// Maps Yosys internal FF cells to architecture-supported primitives
//
// Architecture supports: .latch (VPR native), $_DFF_P_ (via .latch)
// Architecture does NOT support: $_DFFE_PP_ (DFF with enable)
//
// Strategy: Decompose $_DFFE_PP_ to $_DFF_P_ + MUX logic

// DFF with enable (positive clock, positive enable)
// Decompose: D_mux = E ? D : Q_old
// This creates a mux before the DFF input
module \$_DFFE_PP_ (D, C, E, Q);
    input D;
    input C;
    input E;
    output Q;
    parameter _TECHMAP_WIREINIT_Q_ = 1'bx;

    // Internal wire for the muxed data input
    wire mux_d;

    // Mux logic: when E=1, pass D; when E=0, keep Q (feedback)
    assign mux_d = E ? D : Q;

    // Instantiate basic DFF with the muxed input
    // Note: $_DFF_P_ will be converted to .latch by Yosys simplemap
    $_DFF_P_ _TECHMAP_REPLACE_ (
        .D(mux_d),
        .C(C),
        .Q(Q)
    );
endmodule

// Note: $_DFF_P_ is NOT defined here on purpose.
// Yosys simplemap handles $_DFF_P_ and converts it to .latch (VPR native)
// If we define an empty $_DFF_P_ module, techmap will match but not replace,
// leaving $_DFF_P_ in the output which VPR doesn't recognize.

// Async reset variants - NOT SUPPORTED by this architecture
// Empty bodies will cause errors if used
module \$_DFF_PP0_ (D, C, R, Q);
    input D;
    input C;
    input R;
    output Q;
    parameter _TECHMAP_WIREINIT_Q_ = 1'bx;
endmodule

module \$_DFF_PN0_ (D, C, R, Q);
    input D;
    input C;
    input R;
    output Q;
    parameter _TECHMAP_WIREINIT_Q_ = 1'bx;
endmodule

module \$_DFFE_PP0P_ (D, C, E, R, Q);
    input D;
    input C;
    input E;
    input R;
    output Q;
    parameter _TECHMAP_WIREINIT_Q_ = 1'bx;
endmodule