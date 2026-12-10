`timescale 1ns/1ps
`default_nettype none
// One Am29112 (LSS HIGH) against tools/am29112_model.py.
//   +stim=<file>   lines: I MODE CC_n CCEN POL M D Y_in HOLD UINTR_n MINTR_n INTD RST CZIO_in
//   +trace=<file>  pins before the rising edge of CP, then internal state after it
module tb_am29112;
    reg  [4:0] I = 0;
    reg  [1:0] MODE = 0;
    reg  [3:0] M = 0;
    reg  [7:0] D_in = 0, Y_in = 0;
    reg        CP = 0, RST = 1, CC_n = 0, CCEN = 1, POL = 0, HOLD = 0;
    reg        UINTR_n = 1, MINTR_n = 1, INTD = 0, CZIO_in = 0;
    wire [7:0] D_out, Y_out;
    wire       D_oe, Y_oe, MINTA_n, STKERR;
    wire       acio, acio_oe, pcio, pcio_oe, cio, cio_oe, czio, czio_oe;

    am29112 u (.CP(CP), .RST(RST), .I(I), .MODE(MODE), .CC_n(CC_n), .CCEN(CCEN), .POL(POL),
               .M(M), .HOLD(HOLD), .UINTR_n(UINTR_n), .MINTR_n(MINTR_n), .INTD(INTD),
               .MINTA_n(MINTA_n), .STKERR(STKERR), .LSS(1'b1),
               .D_in(D_in), .D_out(D_out), .D_oe(D_oe), .Y_in(Y_in), .Y_out(Y_out), .Y_oe(Y_oe),
               .ACIO_in(1'b0), .ACIO_out(acio), .ACIO_oe(acio_oe),
               .PCIO_in(1'b0), .PCIO_out(pcio), .PCIO_oe(pcio_oe),
               .CIO_in(1'b0), .CIO_out(cio), .CIO_oe(cio_oe),
               .CZIO_in(CZIO_in), .CZIO_out(czio), .CZIO_oe(czio_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, k, cycles;
    reg [4:0] s_i;  reg [1:0] s_mode;  reg [3:0] s_m;  reg [7:0] s_d, s_y;
    reg s_ccn, s_ccen, s_pol, s_hold, s_uintr, s_mintr, s_intd, s_rst, s_czio;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29112: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29112: cannot open files"); $finish; end
        // Power-up state of the model.
        u.u_pc.Q = 0; u.u_cnt.CNT = 0; u.u_dw.DW = 0; u.u_intvect.Q = 0; u.u_intrtn.Q = 0; u.u_cr.CR = 3'b111; u.u_int.idf = 1;
        u.u_int.mack = 0; u.u_int.mack_d = 0; u.u_int.PUSH_PEND = 0; u.u_int.uint_r = 0;
        u.u_sp.SP = 0; u.u_sp.ovf = 0; u.u_sp.unf = 0;
        for (k = 0; k < 33; k = k + 1) u.u_stack.mem[k] = 8'h00;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h\n", s_i, s_mode, s_ccn,
                        s_ccen, s_pol, s_m, s_d, s_y, s_hold, s_uintr, s_mintr, s_intd, s_rst, s_czio);
            if (n == 14) begin
                {I, MODE, CC_n, CCEN, POL, M, D_in, Y_in, HOLD, UINTR_n, MINTR_n, INTD, RST, CZIO_in} =
                    {s_i, s_mode, s_ccn, s_ccen, s_pol, s_m, s_d, s_y, s_hold, s_uintr, s_mintr,
                     s_intd, s_rst, s_czio};
                #5;
                $fwrite(ft, "%h %h %h %h %h %h", Y_out, Y_oe, D_out, D_oe, MINTA_n, STKERR);
                CP = 1; #5; CP = 0; #1;
                $fwrite(ft, " %h %h %h %h %h %h %h\n", u.u_pc.Q, u.u_sp.SP, u.u_cnt.CNT, u.u_dw.DW, u.u_cr.CR,
                        u.u_intvect.Q, u.u_int.idf);
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29112: ran %0d cycles", cycles);
        $finish;
    end
endmodule
