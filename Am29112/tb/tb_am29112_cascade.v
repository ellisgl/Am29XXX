`timescale 1ns/1ps
`default_nettype none
// Two Am29112s as a 16-bit sequencer: slice 0 is the LSS, slice 1 the MSS.
// The LSS drives ACIO, PCIO and CIO into the MSS; the MSS drives CZIO into
// the LSS. Both see the same control inputs; M[3:0] goes to the LSS and
// M[7:4] to the MSS.
//   +stim=<file>   lines: I MODE CC_n CCEN POL M D Y_in HOLD UINTR_n MINTR_n INTD RST
//   +trace=<file>  as tb_am29112, 16 bits wide (tools/am29112_model.py ccheck)
module tb_am29112_cascade;
    reg  [4:0]  I = 0;
    reg  [1:0]  MODE = 0;
    reg  [7:0]  M = 0;
    reg  [15:0] D_in = 0, Y_in = 0;
    reg         CP = 0, RST = 1, CC_n = 0, CCEN = 1, POL = 0, HOLD = 0;
    reg         UINTR_n = 1, MINTR_n = 1, INTD = 0;
    wire [15:0] D_out, Y_out;
    wire [1:0]  D_oe, Y_oe, MINTA_n, STKERR;
    wire [1:0]  acio, acio_oe, pcio, pcio_oe, cio, cio_oe, czio, czio_oe;

    genvar k;
    generate
        for (k = 0; k < 2; k = k + 1) begin : sl
            am29112 u (.CP(CP), .RST(RST), .I(I), .MODE(MODE), .CC_n(CC_n), .CCEN(CCEN), .POL(POL),
                       .M(M[4*k +: 4]), .HOLD(HOLD), .UINTR_n(UINTR_n), .MINTR_n(MINTR_n),
                       .INTD(INTD), .MINTA_n(MINTA_n[k]), .STKERR(STKERR[k]), .LSS(k == 0),
                       .D_in(D_in[8*k +: 8]), .D_out(D_out[8*k +: 8]), .D_oe(D_oe[k]),
                       .Y_in(Y_in[8*k +: 8]), .Y_out(Y_out[8*k +: 8]), .Y_oe(Y_oe[k]),
                       .ACIO_in(acio[0]), .ACIO_out(acio[k]), .ACIO_oe(acio_oe[k]),
                       .PCIO_in(pcio[0]), .PCIO_out(pcio[k]), .PCIO_oe(pcio_oe[k]),
                       .CIO_in(cio[0]),   .CIO_out(cio[k]),   .CIO_oe(cio_oe[k]),
                       .CZIO_in(czio[1]), .CZIO_out(czio[k]), .CZIO_oe(czio_oe[k]));
        end
    endgenerate

    // Exactly one end drives each cascade line, and the two chips agree.
    always @(posedge CP) begin
        if (acio_oe != 2'b01 || pcio_oe != 2'b01 || cio_oe != 2'b01 || czio_oe != 2'b10)
            $display("FAIL tb_am29112_cascade: cascade line drivers wrong at %0t", $time);
        if (Y_oe[0] != Y_oe[1] || D_oe[0] != D_oe[1] || MINTA_n[0] != MINTA_n[1]
            || STKERR[0] != STKERR[1])
            $display("FAIL tb_am29112_cascade: slices disagree at %0t", $time);
    end

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, j, cycles;
    reg [4:0] s_i;  reg [1:0] s_mode;  reg [7:0] s_m;  reg [15:0] s_d, s_y;
    reg s_ccn, s_ccen, s_pol, s_hold, s_uintr, s_mintr, s_intd, s_rst;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29112_cascade: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29112_cascade: cannot open files"); $finish; end
        sl[0].u.u_pc.Q = 0; sl[0].u.u_cnt.CNT = 0; sl[0].u.u_dw.DW = 0; sl[0].u.u_intvect.Q = 0; sl[0].u.u_intrtn.Q = 0;
        sl[1].u.u_pc.Q = 0; sl[1].u.u_cnt.CNT = 0; sl[1].u.u_dw.DW = 0; sl[1].u.u_intvect.Q = 0; sl[1].u.u_intrtn.Q = 0;
        sl[0].u.u_cr.CR = 3'b111; sl[1].u.u_cr.CR = 3'b101; sl[0].u.u_int.idf = 1; sl[1].u.u_int.idf = 1;
        sl[0].u.u_int.mack = 0; sl[0].u.u_int.mack_d = 0; sl[0].u.u_int.PUSH_PEND = 0; sl[0].u.u_int.uint_r = 0;
        sl[1].u.u_int.mack = 0; sl[1].u.u_int.mack_d = 0; sl[1].u.u_int.PUSH_PEND = 0; sl[1].u.u_int.uint_r = 0;
        sl[0].u.u_sp.SP = 0; sl[0].u.u_sp.ovf = 0; sl[0].u.u_sp.unf = 0;
        sl[1].u.u_sp.SP = 0; sl[1].u.u_sp.ovf = 0; sl[1].u.u_sp.unf = 0;
        for (j = 0; j < 33; j = j + 1) begin
            sl[0].u.u_stack.mem[j] = 8'h00; sl[1].u.u_stack.mem[j] = 8'h00;
        end
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h\n", s_i, s_mode, s_ccn,
                        s_ccen, s_pol, s_m, s_d, s_y, s_hold, s_uintr, s_mintr, s_intd, s_rst);
            if (n == 13) begin
                {I, MODE, CC_n, CCEN, POL, M, D_in, Y_in, HOLD, UINTR_n, MINTR_n, INTD, RST} =
                    {s_i, s_mode, s_ccn, s_ccen, s_pol, s_m, s_d, s_y, s_hold, s_uintr, s_mintr,
                     s_intd, s_rst};
                #5;
                $fwrite(ft, "%h %h %h %h %h %h", Y_out, Y_oe[0], D_out, D_oe[0], MINTA_n[0],
                        STKERR[0]);
                CP = 1; #5; CP = 0; #1;
                if (sl[0].u.u_sp.SP != sl[1].u.u_sp.SP)
                    $display("FAIL tb_am29112_cascade: stack pointers differ at %0t", $time);
                $fwrite(ft, " %h %h %h %h %h %h %h\n", {sl[1].u.u_pc.Q, sl[0].u.u_pc.Q}, sl[0].u.u_sp.SP,
                        {sl[1].u.u_cnt.CNT, sl[0].u.u_cnt.CNT}, {4'h0, sl[1].u.u_dw.DW, 4'h0, sl[0].u.u_dw.DW},
                        {sl[1].u.u_cr.CR, sl[0].u.u_cr.CR}, {sl[1].u.u_intvect.Q, sl[0].u.u_intvect.Q}, sl[0].u.u_int.idf);
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29112_cascade: ran %0d cycles", cycles);
        $finish;
    end
endmodule
