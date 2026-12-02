`timescale 1ns/1ps
`default_nettype none
module tb;
    localparam CASE_ID = "@@CASE_ID@@";
    wire pReset, enable, data_in, config_done;
    wire [0:20] address;
    tri [0:191] gfpga_pad_GPIO_PAD;
    reg reset = 1'b1;
    // This is a combinational experiment: no functional clock toggles.
    wire clk = 1'b0;
    wire set = 1'b0;
    reg input_drive = 1'b0;
    reg [2:0] input_value = 3'b0;
    wire [119:0] output_value;
    genvar pad;
    generate
        for (pad = 0; pad < 192; pad = pad + 1) begin: external_gpio
            if (pad < 3)
                assign gfpga_pad_GPIO_PAD[pad] = input_drive ? input_value[pad] : 1'bz;
            else
                assign gfpga_pad_GPIO_PAD[pad] = 1'bz;
        end
        for (pad = 0; pad < 120; pad = pad + 1) begin: output_gpio
            assign output_value[pad] = gfpga_pad_GPIO_PAD[48+pad];
        end
    endgenerate

    fpga_top dut (
        .pReset(pReset), .set(set), .reset(reset), .clk(clk),
        .gfpga_pad_GPIO_PAD(gfpga_pad_GPIO_PAD), .enable(enable),
        .address(address), .data_in(data_in)
    );
    fpga_config_driver configuration (
        .pReset(pReset), .enable(enable), .address(address),
        .data_in(data_in), .done(config_done)
    );

    integer actual_fd, obs_fd, expected_fd;
    integer step, row_step, parsed, ignored, settle, mismatches, row_match;
    reg [2:0] stimulus;
    reg [119:0] expected_value, mask_value;
    reg [8191:0] header;
    string case_dir, result_dir;
    // Generated read-only hierarchical probes: never force or deposit nets.
    `include "observe.vh"

    initial begin
        if (!$value$plusargs("CASE_DIR=%s", case_dir)) $fatal(1, "Missing +CASE_DIR");
        if (!$value$plusargs("RESULT_DIR=%s", result_dir)) $fatal(1, "Missing +RESULT_DIR");
        settle = 100;
        ignored = $value$plusargs("SETTLE_NS=%d", settle);
        if (settle <= 0) $fatal(1, "SETTLE_NS must be positive");
        actual_fd = $fopen({result_dir, "/actual.csv"}, "w");
        obs_fd = $fopen({result_dir, "/observed_luts.csv"}, "w");
        expected_fd = $fopen({case_dir, "/expected.csv"}, "r");
        if (!actual_fd || !obs_fd || !expected_fd) $fatal(1, "Cannot open CSV files");
        $fdisplay(actual_fd, "step,input_hex,actual_hex,expected_hex,mask_hex,match");
        $fdisplay(obs_fd, "step,physical_path,half,input_bits,truth_bits,mode,lut_output");
        if (!$fgets(header, expected_fd)) $fatal(1, "Missing expected.csv header");
        if ($test$plusargs("WAVE")) begin
            $dumpfile({result_dir, "/wave.vcd"});
            $dumpvars(0, tb);
        end
        wait (config_done === 1'b1);
        // GPIO direction bits are now fully loaded; never drive pads earlier.
        reset = 1'b0;
        input_drive = 1'b1;
        mismatches = 0;
        for (step = 0; step < 8; step = step + 1) begin
            parsed = $fscanf(expected_fd, "%d,%h,%h,%h\n", row_step, stimulus, expected_value, mask_value);
            if (parsed != 4 || row_step != step || stimulus !== step[2:0] ||
                (^expected_value) === 1'bx || mask_value !== {120{1'b1}})
                $fatal(1, "Invalid oracle row %0d", step);
            input_value = stimulus;
            #(settle);
            row_match = 1;
            if ((output_value & mask_value) !== (expected_value & mask_value)) begin
                row_match = 0;
                mismatches = mismatches + 1;
            end
            $fdisplay(actual_fd, "%0d,%01h,%030h,%030h,%030h,%0d", step,
                      stimulus, output_value, expected_value, mask_value, row_match);
            record_lut_observations(step);
            $fflush(actual_fd);
            $fflush(obs_fd);
        end
        $fclose(expected_fd);
        $fclose(actual_fd);
        $fclose(obs_fd);
        if (mismatches != 0) $fatal(1, "LUT3_FAIL case=%s mismatched_rows=%0d", CASE_ID, mismatches);
        $display("LUT3_PASS rows=8 checks=960");
        $finish;
    end
endmodule
`default_nettype wire
