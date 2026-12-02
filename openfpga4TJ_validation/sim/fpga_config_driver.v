`timescale 1ns/1ps
`default_nettype none
// Digital simulation intervals only; these are not silicon timing claims.
module fpga_config_driver #(
    parameter integer CONFIGURATION_BITS = 18784
) (
    output reg pReset,
    output reg enable,
    output reg [0:20] address,
    output reg data_in,
    output reg done
);
    reg [0:21] frames [0:CONFIGURATION_BITS-1];
    string case_dir;
    integer config_reset, config_setup, config_write, config_hold;
    integer row, ignored;

    initial begin
        pReset = 1'b1;
        enable = 1'b0;
        address = 21'b0;
        data_in = 1'b0;
        done = 1'b0;
        config_reset = 100;
        config_setup = 5;
        config_write = 5;
        config_hold = 5;
        if (!$value$plusargs("CASE_DIR=%s", case_dir))
            $fatal(1, "Missing +CASE_DIR");
        ignored = $value$plusargs("CONFIG_RESET_NS=%d", config_reset);
        ignored = $value$plusargs("CONFIG_SETUP_NS=%d", config_setup);
        ignored = $value$plusargs("CONFIG_WRITE_NS=%d", config_write);
        ignored = $value$plusargs("CONFIG_HOLD_NS=%d", config_hold);
        if (config_reset <= 0 || config_setup <= 0 || config_write <= 0 || config_hold <= 0)
            $fatal(1, "Configuration intervals must be positive digital simulation settings");
        // The runner validates the exact count and syntax before compilation.
        // Ascending indexes retain the OpenFPGA frame character order unchanged.
        $readmemb({case_dir, "/design.bit"}, frames, 0, CONFIGURATION_BITS-1);
        for (row = 0; row < CONFIGURATION_BITS; row = row + 1)
            if ((^frames[row]) === 1'bx)
                $fatal(1, "Unknown or missing frame row %0d", row);
        #(config_reset);
        pReset = 1'b0;
        #(config_hold);
        for (row = 0; row < CONFIGURATION_BITS; row = row + 1) begin
            // The active-high configuration latches must be closed while
            // changing the frame address and data, including between rows.
            address = frames[row][0:20];
            data_in = frames[row][21];
            #(config_setup);
            enable = 1'b1;
            #(config_write);
            enable = 1'b0;
            #(config_hold);
        end
        done = 1'b1;
        $display("FPGA_CONFIG_DONE rows=%0d", CONFIGURATION_BITS);
    end
endmodule
`default_nettype wire
