`timescale 1ns/1ps
`default_nettype none
module tb;
    localparam CASE_ID = "ram_001";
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
    assign gfpga_pad_GPIO_PAD[0] = input_drive ? waddr[0] : 1'bz;
    assign gfpga_pad_GPIO_PAD[1] = input_drive ? waddr[1] : 1'bz;
    assign gfpga_pad_GPIO_PAD[2] = input_drive ? waddr[2] : 1'bz;
    assign gfpga_pad_GPIO_PAD[3] = input_drive ? waddr[3] : 1'bz;
    assign gfpga_pad_GPIO_PAD[4] = input_drive ? raddr[0] : 1'bz;
    assign gfpga_pad_GPIO_PAD[5] = input_drive ? raddr[1] : 1'bz;
    assign gfpga_pad_GPIO_PAD[6] = input_drive ? raddr[2] : 1'bz;
    assign gfpga_pad_GPIO_PAD[7] = input_drive ? raddr[3] : 1'bz;
    assign gfpga_pad_GPIO_PAD[8] = input_drive ? data_in[0] : 1'bz;
    assign gfpga_pad_GPIO_PAD[9] = input_drive ? data_in[1] : 1'bz;
    assign gfpga_pad_GPIO_PAD[10] = input_drive ? data_in[2] : 1'bz;
    assign gfpga_pad_GPIO_PAD[11] = input_drive ? data_in[3] : 1'bz;
    assign gfpga_pad_GPIO_PAD[12] = input_drive ? data_in[4] : 1'bz;
    assign gfpga_pad_GPIO_PAD[13] = input_drive ? data_in[5] : 1'bz;
    assign gfpga_pad_GPIO_PAD[14] = input_drive ? data_in[6] : 1'bz;
    assign gfpga_pad_GPIO_PAD[15] = input_drive ? data_in[7] : 1'bz;
    assign gfpga_pad_GPIO_PAD[16] = input_drive ? wen[0] : 1'bz;
    assign gfpga_pad_GPIO_PAD[17] = input_drive ? ren[0] : 1'bz;
    assign gfpga_pad_GPIO_PAD[18] = input_drive ? waddr[4] : 1'bz;
    assign gfpga_pad_GPIO_PAD[19] = input_drive ? waddr[5] : 1'bz;
    assign gfpga_pad_GPIO_PAD[20] = input_drive ? waddr[6] : 1'bz;
    assign gfpga_pad_GPIO_PAD[21] = input_drive ? waddr[7] : 1'bz;
    assign gfpga_pad_GPIO_PAD[22] = input_drive ? raddr[4] : 1'bz;
    assign gfpga_pad_GPIO_PAD[23] = input_drive ? raddr[5] : 1'bz;
    assign gfpga_pad_GPIO_PAD[24] = input_drive ? raddr[6] : 1'bz;
    assign gfpga_pad_GPIO_PAD[25] = input_drive ? raddr[7] : 1'bz;
    assign gfpga_pad_GPIO_PAD[26] = input_drive ? data_in[8] : 1'bz;
    assign gfpga_pad_GPIO_PAD[27] = input_drive ? data_in[9] : 1'bz;
    assign gfpga_pad_GPIO_PAD[28] = input_drive ? data_in[10] : 1'bz;
    assign gfpga_pad_GPIO_PAD[29] = input_drive ? data_in[11] : 1'bz;
    assign gfpga_pad_GPIO_PAD[30] = input_drive ? data_in[12] : 1'bz;
    assign gfpga_pad_GPIO_PAD[31] = input_drive ? data_in[13] : 1'bz;
    assign gfpga_pad_GPIO_PAD[32] = input_drive ? data_in[14] : 1'bz;
    assign gfpga_pad_GPIO_PAD[33] = input_drive ? data_in[15] : 1'bz;
    assign gfpga_pad_GPIO_PAD[34] = input_drive ? wen[1] : 1'bz;
    assign gfpga_pad_GPIO_PAD[35] = input_drive ? ren[1] : 1'bz;
    assign gfpga_pad_GPIO_PAD[36] = input_drive ? waddr[8] : 1'bz;
    assign gfpga_pad_GPIO_PAD[37] = input_drive ? waddr[9] : 1'bz;
    assign gfpga_pad_GPIO_PAD[38] = input_drive ? waddr[10] : 1'bz;
    assign gfpga_pad_GPIO_PAD[39] = input_drive ? waddr[11] : 1'bz;
    assign gfpga_pad_GPIO_PAD[40] = input_drive ? raddr[8] : 1'bz;
    assign gfpga_pad_GPIO_PAD[41] = input_drive ? raddr[9] : 1'bz;
    assign gfpga_pad_GPIO_PAD[42] = input_drive ? raddr[10] : 1'bz;
    assign gfpga_pad_GPIO_PAD[43] = input_drive ? raddr[11] : 1'bz;
    assign gfpga_pad_GPIO_PAD[44] = input_drive ? data_in[16] : 1'bz;
    assign gfpga_pad_GPIO_PAD[45] = input_drive ? data_in[17] : 1'bz;
    assign gfpga_pad_GPIO_PAD[46] = input_drive ? data_in[18] : 1'bz;
    assign gfpga_pad_GPIO_PAD[47] = input_drive ? data_in[19] : 1'bz;
    assign gfpga_pad_GPIO_PAD[48] = input_drive ? data_in[20] : 1'bz;
    assign gfpga_pad_GPIO_PAD[49] = input_drive ? data_in[21] : 1'bz;
    assign gfpga_pad_GPIO_PAD[50] = input_drive ? data_in[22] : 1'bz;
    assign gfpga_pad_GPIO_PAD[51] = input_drive ? data_in[23] : 1'bz;
    assign gfpga_pad_GPIO_PAD[52] = input_drive ? wen[2] : 1'bz;
    assign gfpga_pad_GPIO_PAD[53] = input_drive ? ren[2] : 1'bz;
    assign gfpga_pad_GPIO_PAD[54] = input_drive ? clk : 1'bz;
    assign gfpga_pad_GPIO_PAD[55] = 1'bz;
    assign gfpga_pad_GPIO_PAD[56] = 1'bz;
    assign gfpga_pad_GPIO_PAD[57] = 1'bz;
    assign gfpga_pad_GPIO_PAD[58] = 1'bz;
    assign gfpga_pad_GPIO_PAD[59] = 1'bz;
    assign gfpga_pad_GPIO_PAD[60] = 1'bz;
    assign gfpga_pad_GPIO_PAD[61] = 1'bz;
    assign gfpga_pad_GPIO_PAD[62] = 1'bz;
    assign gfpga_pad_GPIO_PAD[63] = 1'bz;
    assign gfpga_pad_GPIO_PAD[64] = 1'bz;
    assign gfpga_pad_GPIO_PAD[65] = 1'bz;
    assign gfpga_pad_GPIO_PAD[66] = 1'bz;
    assign gfpga_pad_GPIO_PAD[67] = 1'bz;
    assign gfpga_pad_GPIO_PAD[68] = 1'bz;
    assign gfpga_pad_GPIO_PAD[69] = 1'bz;
    assign gfpga_pad_GPIO_PAD[70] = 1'bz;
    assign gfpga_pad_GPIO_PAD[71] = 1'bz;
    assign gfpga_pad_GPIO_PAD[72] = 1'bz;
    assign gfpga_pad_GPIO_PAD[73] = 1'bz;
    assign gfpga_pad_GPIO_PAD[74] = 1'bz;
    assign gfpga_pad_GPIO_PAD[75] = 1'bz;
    assign gfpga_pad_GPIO_PAD[76] = 1'bz;
    assign gfpga_pad_GPIO_PAD[77] = 1'bz;
    assign gfpga_pad_GPIO_PAD[78] = 1'bz;
    assign gfpga_pad_GPIO_PAD[79] = 1'bz;
    assign gfpga_pad_GPIO_PAD[80] = 1'bz;
    assign gfpga_pad_GPIO_PAD[81] = 1'bz;
    assign gfpga_pad_GPIO_PAD[82] = 1'bz;
    assign gfpga_pad_GPIO_PAD[83] = 1'bz;
    assign gfpga_pad_GPIO_PAD[84] = 1'bz;
    assign gfpga_pad_GPIO_PAD[85] = 1'bz;
    assign gfpga_pad_GPIO_PAD[86] = 1'bz;
    assign gfpga_pad_GPIO_PAD[87] = 1'bz;
    assign gfpga_pad_GPIO_PAD[88] = 1'bz;
    assign gfpga_pad_GPIO_PAD[89] = 1'bz;
    assign gfpga_pad_GPIO_PAD[90] = 1'bz;
    assign gfpga_pad_GPIO_PAD[91] = 1'bz;
    assign gfpga_pad_GPIO_PAD[92] = 1'bz;
    assign gfpga_pad_GPIO_PAD[93] = 1'bz;
    assign gfpga_pad_GPIO_PAD[94] = 1'bz;
    assign gfpga_pad_GPIO_PAD[95] = 1'bz;
    assign gfpga_pad_GPIO_PAD[96] = 1'bz;
    assign gfpga_pad_GPIO_PAD[97] = 1'bz;
    assign gfpga_pad_GPIO_PAD[98] = 1'bz;
    assign gfpga_pad_GPIO_PAD[99] = 1'bz;
    assign gfpga_pad_GPIO_PAD[100] = 1'bz;
    assign gfpga_pad_GPIO_PAD[101] = 1'bz;
    assign gfpga_pad_GPIO_PAD[102] = 1'bz;
    assign gfpga_pad_GPIO_PAD[103] = 1'bz;
    assign gfpga_pad_GPIO_PAD[104] = 1'bz;
    assign gfpga_pad_GPIO_PAD[105] = 1'bz;
    assign gfpga_pad_GPIO_PAD[106] = 1'bz;
    assign gfpga_pad_GPIO_PAD[107] = 1'bz;
    assign gfpga_pad_GPIO_PAD[108] = 1'bz;
    assign gfpga_pad_GPIO_PAD[109] = 1'bz;
    assign gfpga_pad_GPIO_PAD[110] = 1'bz;
    assign gfpga_pad_GPIO_PAD[111] = 1'bz;
    assign gfpga_pad_GPIO_PAD[112] = 1'bz;
    assign gfpga_pad_GPIO_PAD[113] = 1'bz;
    assign gfpga_pad_GPIO_PAD[114] = 1'bz;
    assign gfpga_pad_GPIO_PAD[115] = 1'bz;
    assign gfpga_pad_GPIO_PAD[116] = 1'bz;
    assign gfpga_pad_GPIO_PAD[117] = 1'bz;
    assign gfpga_pad_GPIO_PAD[118] = 1'bz;
    assign gfpga_pad_GPIO_PAD[119] = 1'bz;
    assign gfpga_pad_GPIO_PAD[120] = 1'bz;
    assign gfpga_pad_GPIO_PAD[121] = 1'bz;
    assign gfpga_pad_GPIO_PAD[122] = 1'bz;
    assign gfpga_pad_GPIO_PAD[123] = 1'bz;
    assign gfpga_pad_GPIO_PAD[124] = 1'bz;
    assign gfpga_pad_GPIO_PAD[125] = 1'bz;
    assign gfpga_pad_GPIO_PAD[126] = 1'bz;
    assign gfpga_pad_GPIO_PAD[127] = 1'bz;
    assign gfpga_pad_GPIO_PAD[128] = 1'bz;
    assign gfpga_pad_GPIO_PAD[129] = 1'bz;
    assign gfpga_pad_GPIO_PAD[130] = 1'bz;
    assign gfpga_pad_GPIO_PAD[131] = 1'bz;
    assign gfpga_pad_GPIO_PAD[132] = 1'bz;
    assign gfpga_pad_GPIO_PAD[133] = 1'bz;
    assign gfpga_pad_GPIO_PAD[134] = 1'bz;
    assign gfpga_pad_GPIO_PAD[135] = 1'bz;
    assign gfpga_pad_GPIO_PAD[136] = 1'bz;
    assign gfpga_pad_GPIO_PAD[137] = 1'bz;
    assign gfpga_pad_GPIO_PAD[138] = 1'bz;
    assign gfpga_pad_GPIO_PAD[139] = 1'bz;
    assign gfpga_pad_GPIO_PAD[140] = 1'bz;
    assign gfpga_pad_GPIO_PAD[141] = 1'bz;
    assign gfpga_pad_GPIO_PAD[142] = 1'bz;
    assign gfpga_pad_GPIO_PAD[143] = 1'bz;
    assign gfpga_pad_GPIO_PAD[144] = 1'bz;
    assign gfpga_pad_GPIO_PAD[145] = 1'bz;
    assign gfpga_pad_GPIO_PAD[146] = 1'bz;
    assign gfpga_pad_GPIO_PAD[147] = 1'bz;
    assign gfpga_pad_GPIO_PAD[148] = 1'bz;
    assign gfpga_pad_GPIO_PAD[149] = 1'bz;
    assign gfpga_pad_GPIO_PAD[150] = 1'bz;
    assign gfpga_pad_GPIO_PAD[151] = 1'bz;
    assign gfpga_pad_GPIO_PAD[152] = 1'bz;
    assign gfpga_pad_GPIO_PAD[153] = 1'bz;
    assign gfpga_pad_GPIO_PAD[154] = 1'bz;
    assign gfpga_pad_GPIO_PAD[155] = 1'bz;
    assign gfpga_pad_GPIO_PAD[156] = 1'bz;
    assign gfpga_pad_GPIO_PAD[157] = 1'bz;
    assign gfpga_pad_GPIO_PAD[158] = 1'bz;
    assign gfpga_pad_GPIO_PAD[159] = 1'bz;
    assign gfpga_pad_GPIO_PAD[160] = 1'bz;
    assign gfpga_pad_GPIO_PAD[161] = 1'bz;
    assign gfpga_pad_GPIO_PAD[162] = 1'bz;
    assign gfpga_pad_GPIO_PAD[163] = 1'bz;
    assign gfpga_pad_GPIO_PAD[164] = 1'bz;
    assign gfpga_pad_GPIO_PAD[165] = 1'bz;
    assign gfpga_pad_GPIO_PAD[166] = 1'bz;
    assign gfpga_pad_GPIO_PAD[167] = 1'bz;
    assign gfpga_pad_GPIO_PAD[168] = 1'bz;
    assign gfpga_pad_GPIO_PAD[169] = 1'bz;
    assign gfpga_pad_GPIO_PAD[170] = 1'bz;
    assign gfpga_pad_GPIO_PAD[171] = 1'bz;
    assign gfpga_pad_GPIO_PAD[172] = 1'bz;
    assign gfpga_pad_GPIO_PAD[173] = 1'bz;
    assign gfpga_pad_GPIO_PAD[174] = 1'bz;
    assign gfpga_pad_GPIO_PAD[175] = 1'bz;
    assign gfpga_pad_GPIO_PAD[176] = 1'bz;
    assign gfpga_pad_GPIO_PAD[177] = 1'bz;
    assign gfpga_pad_GPIO_PAD[178] = 1'bz;
    assign gfpga_pad_GPIO_PAD[179] = 1'bz;
    assign gfpga_pad_GPIO_PAD[180] = 1'bz;
    assign gfpga_pad_GPIO_PAD[181] = 1'bz;
    assign gfpga_pad_GPIO_PAD[182] = 1'bz;
    assign gfpga_pad_GPIO_PAD[183] = 1'bz;
    assign gfpga_pad_GPIO_PAD[184] = 1'bz;
    assign gfpga_pad_GPIO_PAD[185] = 1'bz;
    assign gfpga_pad_GPIO_PAD[186] = 1'bz;
    assign gfpga_pad_GPIO_PAD[187] = 1'bz;
    assign gfpga_pad_GPIO_PAD[188] = 1'bz;
    assign gfpga_pad_GPIO_PAD[189] = 1'bz;
    assign gfpga_pad_GPIO_PAD[190] = 1'bz;
    assign gfpga_pad_GPIO_PAD[191] = 1'bz;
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
