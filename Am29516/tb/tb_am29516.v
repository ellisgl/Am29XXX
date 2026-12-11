`timescale 1ns/1ps
`default_nettype none
// One Am29516 (or, with -DAM29517, an Am29517) against tools/am29516_model.py:
// per line, inputs applied, the outputs sampled, then the line's clock edges
// (together) and the registers sampled.
//   +stim=<file>   Am29516: CX CY CM CL, Am29517: ENX_n ENY_n ENP_n; then
//                  X XM Y_in YM RND FA FT MSPSEL OEP_n OEL_n (hex)
//   +trace=<file>  P P_oe Y_out Y_oe XR YR MSPR LSPR (after the edge)
module tb_am29516;
    reg  [15:0] X = 0, Y_in = 0;
    reg         XM = 0, YM = 0, RND = 0, FA = 1, FT = 0, MSPSEL = 0, OEP_n = 1, OEL_n = 1;
    wire [15:0] P, Y_out;
    wire        P_oe, Y_oe;
`ifdef AM29517
    reg         CLK = 0, ENX_n = 1, ENY_n = 1, ENP_n = 1;
    am29517 u (.CLK(CLK), .ENX_n(ENX_n), .ENY_n(ENY_n), .ENP_n(ENP_n),
`else
    reg         CLKX = 0, CLKY = 0, CLKM = 0, CLKL = 0;
    am29516 u (.CLKX(CLKX), .CLKY(CLKY), .CLKM(CLKM), .CLKL(CLKL),
`endif
               .X(X), .XM(XM), .Y_in(Y_in), .Y_out(Y_out), .Y_oe(Y_oe), .YM(YM), .RND(RND),
               .FA(FA), .FT(FT), .MSPSEL(MSPSEL), .OEP_n(OEP_n), .OEL_n(OEL_n), .P(P), .P_oe(P_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [15:0] s_x, s_y;
    reg [3:0]  s_c;
    reg        s_xm, s_ym, s_rnd, s_fa, s_ft, s_sel, s_oep, s_oel;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb: cannot open files"); $finish; end
        u.u.u_x.Q = 0; u.u.u_x.QM = 0; u.u.u_y.Q = 0; u.u.u_y.QM = 0;
        u.u.u_msp.R = 0; u.u.u_lsp.R = 0;
        u.u.u_rnd.qx = 0; u.u.u_rnd.qy = 0; u.u.u_rnd.tx = 0; u.u.u_rnd.ty = 0;
        cycles = 0;
        while (!$feof(fs)) begin
`ifdef AM29517
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h\n", s_c[0], s_c[1], s_c[2],
                        s_x, s_xm, s_y, s_ym, s_rnd, s_fa, s_ft, s_sel, s_oep, s_oel) + 1;
`else
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h\n", s_c[0], s_c[1], s_c[2],
                        s_c[3], s_x, s_xm, s_y, s_ym, s_rnd, s_fa, s_ft, s_sel, s_oep, s_oel);
`endif
            if (n == 14) begin
                {X, XM, Y_in, YM, RND, FA, FT, MSPSEL, OEP_n, OEL_n} =
                    {s_x, s_xm, s_y, s_ym, s_rnd, s_fa, s_ft, s_sel, s_oep, s_oel};
`ifdef AM29517
                {ENX_n, ENY_n, ENP_n} = {s_c[0], s_c[1], s_c[2]};
`endif
                #5;
                $fwrite(ft, "%h %h %h %h", P, P_oe, Y_out, Y_oe);
`ifdef AM29517
                CLK = 1; #4;
`else
                {CLKX, CLKY, CLKM, CLKL} = {s_c[0], s_c[1], s_c[2], s_c[3]}; #4;
`endif
                $fwrite(ft, " %h %h %h %h\n", {u.u.u_x.QM, u.u.u_x.Q}, {u.u.u_y.QM, u.u.u_y.Q},
                        u.u.u_msp.R, u.u.u_lsp.R);
`ifdef AM29517
                CLK = 0; #1;
`else
                {CLKX, CLKY, CLKM, CLKL} = 4'b0000; #1;
`endif
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb: ran %0d cycles", cycles);
        $finish;
    end
endmodule
