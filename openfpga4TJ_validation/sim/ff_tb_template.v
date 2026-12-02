`timescale 1ns/1ps
`default_nettype none
module tb;
    localparam CASE_ID = "@@CASE_ID@@";
    localparam SEED_GPIO = @@SEED_GPIO@@;
    localparam TOGGLE_GPIO = @@TOGGLE_GPIO@@;
    localparam CLOCK_GPIO = @@CLOCK_GPIO@@;
    localparam OUTPUT_GPIO = @@OUTPUT_GPIO@@;
    wire pReset, enable, data_in, config_done;
    wire [0:20] address;
    tri [0:191] gfpga_pad_GPIO_PAD;
    reg reset = 1'b0;
    reg set = 1'b0;
    reg clk = 1'b0;
    reg input_drive = 1'b0;
    reg seed = 1'b0;
    reg toggle = 1'b0;
    wire output_value = gfpga_pad_GPIO_PAD[OUTPUT_GPIO];
    genvar pad;
    generate
        for (pad = 0; pad < 192; pad = pad + 1) begin: external_gpio
            if (pad == SEED_GPIO)
                assign gfpga_pad_GPIO_PAD[pad] = input_drive ? seed : 1'bz;
            else if (pad == TOGGLE_GPIO)
                assign gfpga_pad_GPIO_PAD[pad] = input_drive ? toggle : 1'bz;
            else if (pad == CLOCK_GPIO)
                // Placement placeholder mirrors, but never replaces, dedicated clk.
                assign gfpga_pad_GPIO_PAD[pad] = input_drive ? clk : 1'bz;
            else
                assign gfpga_pad_GPIO_PAD[pad] = 1'bz;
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
    integer step, row_step, parsed, ignored, settle, data_setup, stimulus_rows;
    integer mismatches, row_match, ch, phase_length;
    integer row_clk, row_set, row_reset, row_seed, row_toggle;
    reg expected_value, mask_value;
    reg [239:0] expected_state, pre_q, pre_d;
    reg [1023:0] phase;
    reg [8191:0] header;
    string case_dir, result_dir;
    // Only continuous read-only port probes are generated into this include.
    `include "observe.vh"

    initial begin
        if (!$value$plusargs("CASE_DIR=%s", case_dir)) $fatal(1, "Missing +CASE_DIR");
        if (!$value$plusargs("RESULT_DIR=%s", result_dir)) $fatal(1, "Missing +RESULT_DIR");
        if (!$value$plusargs("STIMULUS_ROWS=%d", stimulus_rows) || stimulus_rows <= 0)
            $fatal(1, "Missing or invalid +STIMULUS_ROWS");
        settle = 10;
        data_setup = 10;
        ignored = $value$plusargs("SETTLE_NS=%d", settle);
        ignored = $value$plusargs("DATA_SETUP_NS=%d", data_setup);
        if (settle <= 0 || data_setup <= 0) $fatal(1, "FF delays must be positive");
        actual_fd = $fopen({result_dir, "/actual.csv"}, "w");
        obs_fd = $fopen({result_dir, "/observed_ffs.csv"}, "w");
        expected_fd = $fopen({case_dir, "/expected.csv"}, "r");
        if (!actual_fd || !obs_fd || !expected_fd) $fatal(1, "Cannot open FF CSV files");
        $fdisplay(actual_fd, "step,phase,clk,set,reset,seed,toggle,actual_hex,expected_hex,mask_hex,match");
        $fdisplay(obs_fd, "step,pre_q_hex,pre_d_hex,q_hex,d_hex,clk_hex,set_hex,reset_hex");
        if (!$fgets(header, expected_fd)) $fatal(1, "Missing expected.csv header");
        if ($test$plusargs("WAVE")) begin
            $dumpfile({result_dir, "/wave.vcd"});
            $dumpvars(0, tb);
        end
        // Keep clock low during configuration; row zero asserts a real reset edge.
        // All GPIO drivers remain high impedance until the driver reports done.
        wait (config_done === 1'b1);
        input_drive = 1'b1;
        mismatches = 0;
        for (step = 0; step < stimulus_rows; step = step + 1) begin
            parsed = $fscanf(expected_fd, "%d,", row_step);
            if (parsed != 1 || row_step != step) $fatal(1, "Invalid FF oracle step %0d", step);
            // Read the comma-delimited phase without unsupported fscanf scansets.
            phase = 0;
            phase_length = 0;
            ch = $fgetc(expected_fd);
            while (ch != 44 && ch != -1 && phase_length < 128) begin
                if (ch < 33 || ch > 126) $fatal(1, "Invalid FF phase at %0d", step);
                phase = (phase << 8) | ch[7:0];
                phase_length = phase_length + 1;
                ch = $fgetc(expected_fd);
            end
            if (ch != 44 || phase_length == 0) $fatal(1, "Invalid FF phase at %0d", step);
            parsed = $fscanf(expected_fd, "%d,%d,%d,%d,%d,%h,%h,%h\n",
                             row_clk, row_set, row_reset, row_seed, row_toggle,
                             expected_value, mask_value, expected_state);
            if (parsed != 8 || row_clk < 0 || row_clk > 1 || row_set < 0 || row_set > 1 ||
                row_reset < 0 || row_reset > 1 || row_seed < 0 || row_seed > 1 ||
                row_toggle < 0 || row_toggle > 1 || mask_value !== 1'b1 ||
                (^expected_state) === 1'bx || expected_value !== expected_state[239])
                $fatal(1, "Invalid FF oracle row %0d", step);
            seed = row_seed[0];
            toggle = row_toggle[0];
            set = row_set[0];
            reset = row_reset[0];
            #(data_setup);
            pre_q = ff_q;
            pre_d = ff_d;
            clk = row_clk[0];
            #(settle);
            row_match = (output_value === expected_value) && (ff_q === expected_state);
            if (!row_match) mismatches = mismatches + 1;
            $fdisplay(actual_fd, "%0d,%0s,%0d,%0d,%0d,%0d,%0d,%01h,%01h,%01h,%0d",
                      step, phase, row_clk, row_set, row_reset, row_seed, row_toggle,
                      output_value, expected_value, mask_value, row_match);
            record_ff_observations(step);
        end
        ch = $fgetc(expected_fd);
        while (ch == 10 || ch == 13 || ch == 32 || ch == 9) ch = $fgetc(expected_fd);
        if (ch != -1) $fatal(1, "Unexpected extra FF oracle rows");
        // Buffered vector CSVs: close once, never flush 240 probes per event.
        $fclose(expected_fd);
        $fclose(actual_fd);
        $fclose(obs_fd);
        if (mismatches != 0) $fatal(1, "FF_FAIL case=%s mismatched_rows=%0d", CASE_ID, mismatches);
        $display("FF_PASS rows=%0d checks=%0d", stimulus_rows, 241 * stimulus_rows);
        $finish;
    end
endmodule
`default_nettype wire
