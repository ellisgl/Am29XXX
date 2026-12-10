`timescale 1ns/1ps
`default_nettype none
// One Am29325 against tools/am29325_model.py. Each line is one CLK cycle:
// with CLK HIGH the controls and R1/S1 are applied, CLK falls (the holding
// registers take R1/S1), R2/S2 are applied, the outputs are sampled with
// CLK LOW, CLK rises, and the outputs are sampled again with CLK HIGH.
//   +stim=<file>   I IEEE RND PROJ S16 ONEBUS FT0 FT1 ENR_n ENS_n ENF_n OE_n R1 S1 R2 S2
//   +trace=<file>  (F F_oe_lo F_oe_hi FLAGS) with CLK LOW, then with CLK HIGH
module tb_am29325;
    reg         CLK = 1, IEEE = 1, PROJ = 0, S16 = 0, ONEBUS = 0, FT0 = 0, FT1 = 0;
    reg         ENR_n = 1, ENS_n = 1, ENF_n = 1, OE_n = 0;
    reg  [4:0]  I = 0;
    reg  [1:0]  RND = 0;
    reg  [31:0] R = 0, S = 0;
    wire [31:0] F_out;
    wire        F_oe_lo, F_oe_hi, INVALID, OVERFLOW, UNDERFLOW, INEXACT, ZERO, NAN;
    wire [5:0]  FL = {INVALID, OVERFLOW, UNDERFLOW, INEXACT, ZERO, NAN};

    am29325 u (.CLK(CLK), .I(I), .IEEE(IEEE), .RND(RND), .PROJ(PROJ), .S16(S16), .ONEBUS(ONEBUS),
               .FT0(FT0), .FT1(FT1), .ENR_n(ENR_n), .ENS_n(ENS_n), .ENF_n(ENF_n), .OE_n(OE_n),
               .R(R), .S(S), .F_out(F_out), .F_oe_lo(F_oe_lo), .F_oe_hi(F_oe_hi),
               .INVALID(INVALID), .OVERFLOW(OVERFLOW), .UNDERFLOW(UNDERFLOW), .INEXACT(INEXACT),
               .ZERO(ZERO), .NAN(NAN));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [31:0] f [0:15];

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29325: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29325: cannot open files"); $finish; end
        u.u_in.rr = 0; u.u_in.rs = 0; u.u_out.FREG = 0; u.u_out.flreg = 0;   // the model starts at zero
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                        f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], f[8], f[9],
                        f[10], f[11], f[12], f[13], f[14], f[15]);
            if (n == 16) begin
                I = f[0]; IEEE = f[1]; RND = f[2]; PROJ = f[3]; S16 = f[4]; ONEBUS = f[5];
                FT0 = f[6]; FT1 = f[7]; ENR_n = f[8]; ENS_n = f[9]; ENF_n = f[10]; OE_n = f[11];
                R = f[12]; S = f[13];
                #2 CLK = 0;
                #2 R = f[14]; S = f[15];
                #3 $fwrite(ft, "%h %h %h %h ", F_out, F_oe_lo, F_oe_hi, FL);
                CLK = 1;
                #2 $fwrite(ft, "%h %h %h %h\n", F_out, F_oe_lo, F_oe_hi, FL);
                #1;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29325: ran %0d cycles", cycles);
        $finish;
    end
endmodule
