`timescale 1ns/1ps
`default_nettype none
module tb;
    localparam CASE_ID = "@@CASE_ID@@";
    wire pReset, enable, config_data, config_done;
    wire [0:20] address;
    tri [0:191] gfpga_pad_GPIO_PAD;
    reg reset = 1'b0;
    reg set = 1'b0;
    reg clk = 1'b0;
    reg input_drive = 1'b0;
    reg [11:0] waddr = 0, raddr = 0;
    reg [23:0] data_in = 0;
    reg [2:0] wen = 0, ren = 0;
    wire [23:0] output_value;
@@GPIO_DRIVERS@@
    fpga_top dut (
        .pReset(pReset), .set(set), .reset(reset), .clk(clk),
        .gfpga_pad_GPIO_PAD(gfpga_pad_GPIO_PAD), .enable(enable),
        .address(address), .data_in(config_data)
    );
    fpga_config_driver configuration (
        .pReset(pReset), .enable(enable), .address(address),
        .data_in(config_data), .done(config_done)
    );
    integer actual_fd, obs_fd, expected_fd;
    integer step, row_step, parsed, ignored, settle, data_setup, stimulus_rows;
    integer mismatches, row_match, ch, phase_length, row_clk, bit_number;
    integer gpio_checks, memory_checks, expected_gpio_checks, expected_memory_checks;
    reg [11:0] row_waddr, row_raddr;
    reg [23:0] row_data, expected_value, mask_value;
    reg [2:0] row_wen, row_ren;
    reg [383:0] expected_memory, pre_memory;
    reg [47:0] known_words;
    reg [23:0] pre_output;
    reg [1023:0] phase;
    reg [8191:0] header;
    string case_dir, result_dir;
    `include "observe.vh"

    initial begin
        if (!$value$plusargs("CASE_DIR=%s", case_dir)) $fatal(1, "Missing +CASE_DIR");
        if (!$value$plusargs("RESULT_DIR=%s", result_dir)) $fatal(1, "Missing +RESULT_DIR");
        if (!$value$plusargs("STIMULUS_ROWS=%d", stimulus_rows) || stimulus_rows <= 0)
            $fatal(1, "Missing or invalid +STIMULUS_ROWS");
        if (!$value$plusargs("GPIO_CHECKS=%d", expected_gpio_checks) || expected_gpio_checks <= 0)
            $fatal(1, "Missing or invalid +GPIO_CHECKS");
        if (!$value$plusargs("MEMORY_CHECKS=%d", expected_memory_checks) || expected_memory_checks <= 0)
            $fatal(1, "Missing or invalid +MEMORY_CHECKS");
        settle = 10;
        data_setup = 10;
        ignored = $value$plusargs("SETTLE_NS=%d", settle);
        ignored = $value$plusargs("DATA_SETUP_NS=%d", data_setup);
        if (settle <= 0 || data_setup <= 0) $fatal(1, "RAM delays must be positive");
        actual_fd = $fopen({result_dir, "/actual.csv"}, "w");
        obs_fd = $fopen({result_dir, "/observed_rams.csv"}, "w");
        expected_fd = $fopen({case_dir, "/expected.csv"}, "r");
        if (!actual_fd || !obs_fd || !expected_fd) $fatal(1, "Cannot open RAM CSV files");
        $fdisplay(actual_fd, "step,phase,clk,waddr_hex,raddr_hex,data_in_hex,wen_hex,ren_hex,actual_hex,actual_bin,expected_hex,mask_hex,match");
        $fdisplay(obs_fd, "step,pre_memory_hex,memory_hex,pre_output_hex,output_hex,waddr_hex,raddr_hex,data_in_hex,wen_hex,ren_hex,clk_hex");
        if (!$fgets(header, expected_fd)) $fatal(1, "Missing expected.csv header");
        if ($test$plusargs("WAVE")) begin
            $dumpfile({result_dir, "/wave.vcd"});
            $dumpvars(0, tb);
        end
        // No RAM initialization/reset: the unknown power-up state is observed honestly.
        // The unchanged frame driver loads all records while every pad remains Z.
        wait (config_done === 1'b1);
        input_drive = 1'b1;
        mismatches = 0;
        gpio_checks = 0;
        memory_checks = 0;
        for (step = 0; step < stimulus_rows; step = step + 1) begin
            parsed = $fscanf(expected_fd, "%d,", row_step);
            if (parsed != 1 || row_step != step) $fatal(1, "Invalid RAM oracle step %0d", step);
            phase = 0;
            phase_length = 0;
            ch = $fgetc(expected_fd);
            while (ch != 44 && ch != -1 && phase_length < 128) begin
                if (ch < 33 || ch > 126) $fatal(1, "Invalid RAM phase at %0d", step);
                phase = (phase << 8) | ch[7:0];
                phase_length = phase_length + 1;
                ch = $fgetc(expected_fd);
            end
            if (ch != 44 || phase_length == 0) $fatal(1, "Invalid RAM phase at %0d", step);
            parsed = $fscanf(expected_fd, "%d,%h,%h,%h,%h,%h,%h,%h,%h,%h\n",
                             row_clk, row_waddr, row_raddr, row_data, row_wen, row_ren,
                             expected_value, mask_value, expected_memory, known_words);
            if (parsed != 10 || row_clk < 0 || row_clk > 1 ||
                (^row_waddr) === 1'bx || (^row_raddr) === 1'bx || (^row_data) === 1'bx ||
                (^row_wen) === 1'bx || (^row_ren) === 1'bx ||
                (^mask_value) === 1'bx || (^known_words) === 1'bx)
                $fatal(1, "Invalid RAM oracle row %0d", step);
            waddr = row_waddr;
            raddr = row_raddr;
            data_in = row_data;
            wen = row_wen;
            ren = row_ren;
            #(data_setup);
            pre_memory = ram_memory;
            pre_output = ram_output;
            clk = row_clk[0];
            #(settle);
            row_match = 1;
            for (bit_number = 0; bit_number < 24; bit_number = bit_number + 1) begin
                if (mask_value[bit_number]) begin
                    gpio_checks = gpio_checks + 1;
                    if (output_value[bit_number] !== expected_value[bit_number]) row_match = 0;
                end
            end
            for (bit_number = 0; bit_number < 384; bit_number = bit_number + 1) begin
                if (known_words[bit_number / 8]) begin
                    memory_checks = memory_checks + 1;
                    if (ram_memory[bit_number] !== expected_memory[bit_number]) row_match = 0;
                end
            end
            if (!row_match) mismatches = mismatches + 1;
            $fdisplay(actual_fd, "%0d,%0s,%0d,%03h,%03h,%06h,%01h,%01h,%06h,%024b,%06h,%06h,%0d",
                      step, phase, row_clk, row_waddr, row_raddr, row_data, row_wen, row_ren,
                      output_value, output_value, expected_value, mask_value, row_match);
            $fdisplay(obs_fd, "%0d,%096h,%096h,%06h,%06h,%03h,%03h,%06h,%01h,%01h,%01h",
                      step, pre_memory, ram_memory, pre_output, ram_output,
                      ram_waddr, ram_raddr, ram_data_in, ram_wen, ram_ren, ram_clk);
        end
        ch = $fgetc(expected_fd);
        while (ch == 10 || ch == 13 || ch == 32 || ch == 9) ch = $fgetc(expected_fd);
        if (ch != -1) $fatal(1, "Unexpected extra RAM oracle rows");
        $fclose(expected_fd);
        $fclose(actual_fd);
        $fclose(obs_fd);
        if (mismatches != 0) $fatal(1, "RAM_FAIL case=%s mismatched_rows=%0d", CASE_ID, mismatches);
        if (gpio_checks != expected_gpio_checks || memory_checks != expected_memory_checks)
            $fatal(1, "RAM comparison count mismatch");
        $display("RAM_PASS rows=%0d checks=%0d gpio_checks=%0d memory_checks=%0d", stimulus_rows,
                 gpio_checks + memory_checks, gpio_checks, memory_checks);
        $finish;
    end
endmodule
`default_nettype wire
