`timescale 1ns/1ps
`default_nettype none
// Am2960_CLK test, one chip: the Am2960 single-chip test with one CLK pulse
// per stimulus line (after the inputs settle). The outputs are sampled after
// the edge and checked with the Am2960 model in its clocked reading.
//   +stim=<file>   see ../Am2960/tools/am2960_model.py
//   +trace=<file>
module tb_am2960_clk;
    reg  [15:0] DATA_in = 0;
    reg  [6:0]  CB = 0;
    reg         CLK = 0;
    reg         LE_IN = 0, LE_OUT = 0, LE_DIAG = 0, GENERATE_n = 1, CORRECT = 0, PASS_THRU = 0;
    reg  [1:0]  DIAG_MODE = 0;
    reg  [2:0]  CODE_ID = 0;
    reg         OE_BYTE0_n = 1, OE_BYTE1_n = 1, OE_SC_n = 1;
    wire [15:0] DATA_out;
    wire [6:0]  SC;
    wire        DATA_oe0, DATA_oe1, SC_oe, ERROR_n, MULT_n;

    am2960_clk u (.CLK(CLK), .DATA_in(DATA_in), .DATA_out(DATA_out), .DATA_oe0(DATA_oe0), .DATA_oe1(DATA_oe1),
              .CB(CB), .SC(SC), .SC_oe(SC_oe), .ERROR_n(ERROR_n), .MULT_n(MULT_n),
              .LE_IN(LE_IN), .LE_OUT(LE_OUT), .LE_DIAG(LE_DIAG), .GENERATE_n(GENERATE_n),
              .CORRECT(CORRECT), .PASS_THRU(PASS_THRU), .DIAG_MODE(DIAG_MODE), .CODE_ID(CODE_ID),
              .OE_BYTE0_n(OE_BYTE0_n), .OE_BYTE1_n(OE_BYTE1_n), .OE_SC_n(OE_SC_n));

    // No reset on the chip; start the latches at zero to match the model.
    initial begin u.u_dil.R = 0; u.u_cl.R = 0; u.u_dl.R = 0; u.u_dol.R = 0; end

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [15:0] s_d;
    reg [6:0]  s_cb;
    reg        s_lei, s_leo, s_led, s_gen, s_cor, s_pas, s_o0, s_o1, s_osc;
    reg [1:0]  s_dm;
    reg [2:0]  s_code;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2960_clk: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2960_clk: cannot open files"); $finish; end
        cycles = 0;
        #1;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h\n", s_d, s_cb, s_lei, s_leo,
                        s_led, s_gen, s_cor, s_pas, s_dm, s_code, s_o0, s_o1, s_osc);
            if (n == 13) begin
                {LE_IN, LE_OUT, LE_DIAG} = 3'b000;
                #1;
                {DATA_in, CB, GENERATE_n, CORRECT, PASS_THRU, DIAG_MODE, CODE_ID} =
                    {s_d, s_cb, s_gen, s_cor, s_pas, s_dm, s_code};
                {OE_BYTE0_n, OE_BYTE1_n, OE_SC_n} = {s_o0, s_o1, s_osc};
                #1;
                {LE_IN, LE_OUT, LE_DIAG} = {s_lei, s_leo, s_led};
                #2; CLK = 1; #1; CLK = 0; #2;
                $fwrite(ft, "%h %h %h %h %h %h %h %h %h %h\n", DATA_out, DATA_oe0, DATA_oe1,
                        SC, SC_oe, ERROR_n, MULT_n, u.dil, u.cl, u.dl);
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2960_clk: ran %0d cycles", cycles);
        $finish;
    end
endmodule
