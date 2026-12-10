`timescale 1ns/1ps
`default_nettype none
// Drives am2910 from a stimulus file and writes a trace of its outputs and
// internal state for tools/am2910_model.py to check.
//   +stim=<file>   lines: I CC_n CCEN_n RLD_n CI OE_n D (hex)
//   +trace=<file>  see tools/am2910_model.py
// Parameter DEPTH selects the stack depth (iverilog -Ptb_am2910.DEPTH=5).
module tb_am2910;
    parameter DEPTH = 9;

    reg  [3:0]  I = 0;
    reg         CC_n = 0, CCEN_n = 0, RLD_n = 1, CI = 1, OE_n = 0, CP = 0;
    reg  [11:0] D = 0;
    wire [11:0] Y;
    wire        Y_OE, FULL_n, PL_n, MAP_n, VECT_n;

    am2910 #(.STACK_DEPTH(DEPTH)) dut (
        .CP(CP), .I(I), .CC_n(CC_n), .CCEN_n(CCEN_n), .RLD_n(RLD_n), .CI(CI),
        .OE_n(OE_n), .D(D), .Y(Y), .Y_OE(Y_OE), .FULL_n(FULL_n),
        .PL_n(PL_n), .MAP_n(MAP_n), .VECT_n(VECT_n));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, k, cycles;
    reg [3:0]  s_i;
    reg        s_cc, s_ccen, s_rld, s_ci, s_oe;
    reg [11:0] s_d;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2910: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2910: cannot open files"); $finish; end

        // No reset pin; start from all-zero state to match the model.
        dut.u_upc.Q = 0; dut.u_r.R = 0; dut.u_sp.SP = 0;
        for (k = 0; k < DEPTH; k = k + 1) dut.u_stack.mem[k] = 0;

        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h\n", s_i, s_cc, s_ccen, s_rld, s_ci, s_oe, s_d);
            if (n == 7) begin
                {I, CC_n, CCEN_n, RLD_n, CI, OE_n, D} = {s_i, s_cc, s_ccen, s_rld, s_ci, s_oe, s_d};
                #5;
                $fwrite(ft, "%h %h %h %h %h %h", Y, Y_OE, FULL_n, PL_n, MAP_n, VECT_n);
                CP = 1; #5; CP = 0; #1;
                $fwrite(ft, " %h %h %h", dut.u_upc.Q, dut.u_r.R, dut.u_sp.SP);
                for (k = 0; k < DEPTH; k = k + 1) $fwrite(ft, " %h", dut.u_stack.mem[k]);
                $fwrite(ft, "\n");
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2910: ran %0d cycles", cycles);
        $finish;
    end
endmodule
