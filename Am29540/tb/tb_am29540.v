`timescale 1ns/1ps
`default_nettype none
// One Am29540 (or, with CLOCKED defined, the Am29540_CLK) against
// tools/am29540_model.py. Per line: inputs applied (latch enables last, so a
// transparent latch sees the new data), outputs sampled, a rising CP edge,
// state sampled.
//   +stim=<file>   TL TSEL_n TSTRB_n RADIX4 PSD_n DIT SEL_n STRB_n I AS OE_n A_in
//   +trace=<file>  A_out A_oe ODD ITCOMP FFTCOMP TLQ TYQ P B OFFC OFFR
`ifndef DUT
`define DUT am29540
`endif
module tb_am29540;
    reg  [3:0]  TL = 0, AS = 0;
    reg         TSEL_n = 1, TSTRB_n = 1, RADIX4 = 0, PSD_n = 1, DIT = 0, SEL_n = 1, STRB_n = 1;
    reg  [1:0]  I = 0;
    reg         OE_n = 1, CP = 0;
    reg  [15:0] A_in = 0;
    wire [15:0] A_out;
    wire        A_oe, ODD, ITCOMP, FFTCOMP;

    `DUT u (.CP(CP), .TL(TL), .TSEL_n(TSEL_n), .TSTRB_n(TSTRB_n), .RADIX4(RADIX4), .PSD_n(PSD_n),
            .DIT(DIT), .SEL_n(SEL_n), .STRB_n(STRB_n), .I(I), .AS(AS), .OE_n(OE_n), .A_in(A_in),
            .A_out(A_out), .A_oe(A_oe), .ODD(ODD), .ITCOMP(ITCOMP), .FFTCOMP(FFTCOMP));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [3:0]  s_tl, s_as;
    reg        s_tsel, s_tstrb, s_rx, s_psd, s_dit, s_sel, s_strb, s_oe;
    reg [1:0]  s_i;
    reg [15:0] s_a;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29540: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29540: cannot open files"); $finish; end
        u.u_tl.Q = 0; u.u_ty.Q = 0;
        u.u_core.u_cnt.p_q = 0; u.u_core.u_cnt.b_q = 0;
        u.u_core.u_off.OFFC = 0; u.u_core.u_off.OFFR = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h\n", s_tl, s_tsel, s_tstrb, s_rx,
                        s_psd, s_dit, s_sel, s_strb, s_i, s_as, s_oe, s_a);
            if (n == 12) begin
                {TSEL_n, TSTRB_n, SEL_n, STRB_n} = 4'hF; #1;
                {TL, RADIX4, PSD_n, DIT, I, AS, OE_n, A_in} =
                    {s_tl, s_rx, s_psd, s_dit, s_i, s_as, s_oe, s_a}; #1;
                {TSEL_n, TSTRB_n, SEL_n, STRB_n} = {s_tsel, s_tstrb, s_sel, s_strb};
                #3;
                $fwrite(ft, "%h %h %h %h %h", A_out, A_oe, ODD, ITCOMP, FFTCOMP);
                CP = 1; #4;
                $fwrite(ft, " %h %h %h %h %h %h\n", u.u_tl.Q, u.u_ty.Q, u.u_core.u_cnt.p_q,
                        u.u_core.u_cnt.b_q, u.u_core.u_off.OFFC, u.u_core.u_off.OFFR);
                CP = 0; #1;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29540: ran %0d cycles", cycles);
        $finish;
    end
endmodule
