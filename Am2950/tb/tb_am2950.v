`timescale 1ns/1ps
`default_nettype none
// The Am2950, or with DUT=am2951 / am2952 / am2953 and NOFLAGS for the last
// two, against tools/am2950_model.py; with CLOCKED, Am2950_CLK or Am2951_CLK.
// Per line: inputs applied, outputs sampled; then (base) the CPR/CPS pulses
// rise, then the CLRR/CLRS pulses, or (CLOCKED) one CLK edge; state sampled.
//   +stim=<file>   CPR CPS CLRR CLRS CER_n CES_n OEBR_n OEAS_n A_in B_in (hex)
//   +trace=<file>  A_out A_oe B_out B_oe FR FS R S FR FS(after)
`ifndef DUT
`define DUT am2950
`endif
module tb_am2950;
    reg        CPR = 0, CPS = 0, CLRR = 0, CLRS = 0, CLK = 0;
    reg        CER_n = 1, CES_n = 1, OEBR_n = 1, OEAS_n = 1;
    reg  [7:0] A_in = 0, B_in = 0;
    wire [7:0] A_out, B_out;
    wire       A_oe, B_oe;
`ifdef NOFLAGS
    wire       FR = 1'b0, FS = 1'b0;
`else
    wire       FR, FS;
`endif

    `DUT u (
`ifdef CLOCKED
        .CLK(CLK),
`else
        .CPR(CPR), .CPS(CPS),
`endif
`ifndef NOFLAGS
        .CLRR(CLRR), .CLRS(CLRS), .FR(FR), .FS(FS),
`endif
        .CER_n(CER_n), .CES_n(CES_n), .OEBR_n(OEBR_n), .OEAS_n(OEAS_n),
        .A_in(A_in), .B_in(B_in), .A_out(A_out), .A_oe(A_oe), .B_out(B_out), .B_oe(B_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, lines;
    reg       s_cpr, s_cps, s_clrr, s_clrs, s_cer, s_ces, s_oebr, s_oeas;
    reg [7:0] s_a, s_b;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2950: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2950: cannot open files"); $finish; end
        u.u_r.Q = 0; u.u_s.Q = 0;
`ifndef NOFLAGS
`ifdef CLOCKED
        u.u_fr.F = 0; u.u_fs.F = 0; u.u_fr.clr_d = 0; u.u_fs.clr_d = 0;
`else
        u.u_fr.s = 0; u.u_fr.c = 0; u.u_fs.s = 0; u.u_fs.c = 0;
`endif
`endif
        lines = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h\n", s_cpr, s_cps, s_clrr, s_clrs,
                        s_cer, s_ces, s_oebr, s_oeas, s_a, s_b);
            if (n == 10) begin
                {CER_n, CES_n, OEBR_n, OEAS_n, A_in, B_in} = {s_cer, s_ces, s_oebr, s_oeas, s_a, s_b};
`ifdef CLOCKED
                {CLRR, CLRS} = {s_clrr, s_clrs};
`endif
                #5;
                $fwrite(ft, "%h %h %h %h %h %h", A_out, A_oe, B_out, B_oe, FR, FS);
`ifdef CLOCKED
                CLK = 1; #4;
`else
                {CPR, CPS} = {s_cpr, s_cps}; #2;
                {CLRR, CLRS} = {s_clrr, s_clrs}; #2;
`endif
                $fwrite(ft, " %h %h %h %h\n", u.r, u.s, FR, FS);
                CLK = 0;
`ifndef CLOCKED
                {CPR, CPS, CLRR, CLRS} = 4'b0;
`endif
                #1;
                lines = lines + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2950: ran %0d lines", lines);
        $finish;
    end
endmodule
