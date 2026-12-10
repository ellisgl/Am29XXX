`timescale 1ns/1ps
`default_nettype none
// One Am29323 against tools/am29323_model.py.
//   +stim=<file>   lines: X Y PX PY ENXA_n ENXB_n ENYA_n ENYB_n ENI_n ENP_n ENT_n
//                  XSEL YSEL TCX TCY ACC0 ACC1 RND FTX FTY FTI FTP FA TSEL PSEL0
//                  PSEL1 OE_n SLAVE PEXT PPEXT REXT PFLT PPFLT RFLT (hex)
//   +trace=<file>  outputs before the rising edge of CLK, then the registers
// The P, PP and PRERR pins are resolved here: this chip's value XOR the
// fault mask while it drives them, otherwise the external value.
module tb_am29323;
    reg         CLK = 0;
    reg  [31:0] X = 0, Y = 0;
    reg  [3:0]  PX = 0, PY = 0;
    reg         ENXA_n = 1, ENXB_n = 1, ENYA_n = 1, ENYB_n = 1, ENI_n = 1, ENP_n = 1, ENT_n = 1;
    reg         XSEL = 0, YSEL = 0, TCX = 0, TCY = 0, ACC0 = 0, ACC1 = 0, RND = 0;
    reg         FTX = 0, FTY = 0, FTI = 0, FTP = 0, FA = 0, TSEL = 0, PSEL0 = 0, PSEL1 = 0;
    reg         OE_n = 1, SLAVE = 0;
    reg  [31:0] PEXT = 0, PFLT = 0;
    reg  [3:0]  PPEXT = 0, PPFLT = 0;
    reg         REXT = 0, RFLT = 0;
    wire [31:0] P_out;
    wire [3:0]  PP_out;
    wire        P_oe, PP_oe, PRERR_out, PRERR_oe, HDERR;

    wire [31:0] P_pin     = P_oe ? (P_out ^ PFLT) : PEXT;
    wire [3:0]  PP_pin    = PP_oe ? (PP_out ^ PPFLT) : PPEXT;
    wire        PRERR_pin = PRERR_oe ? (PRERR_out ^ RFLT) : REXT;

    am29323 u (.CLK(CLK), .X(X), .Y(Y), .PX(PX), .PY(PY),
               .ENXA_n(ENXA_n), .ENXB_n(ENXB_n), .ENYA_n(ENYA_n), .ENYB_n(ENYB_n),
               .ENI_n(ENI_n), .ENP_n(ENP_n), .ENT_n(ENT_n),
               .XSEL(XSEL), .YSEL(YSEL), .TCX(TCX), .TCY(TCY), .ACC0(ACC0), .ACC1(ACC1),
               .RND(RND), .FTX(FTX), .FTY(FTY), .FTI(FTI), .FTP(FTP), .FA(FA), .TSEL(TSEL),
               .PSEL0(PSEL0), .PSEL1(PSEL1), .OE_n(OE_n), .SLAVE(SLAVE),
               .P_in(P_pin), .P_out(P_out), .P_oe(P_oe),
               .PP_in(PP_pin), .PP_out(PP_out), .PP_oe(PP_oe),
               .PRERR_in(PRERR_pin), .PRERR_out(PRERR_out), .PRERR_oe(PRERR_oe),
               .HDERR(HDERR));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [31:0] s_x, s_y, s_pext, s_pflt;
    reg [3:0]  s_px, s_py, s_ppext, s_ppflt;
    reg        s_rext, s_rflt;
    reg        c[0:23];       // the 24 one-bit controls, in stimulus order
    integer    k;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29323: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29323: cannot open files"); $finish; end
        u.u_xa.Q = 0; u.u_xb.Q = 0; u.u_ya.Q = 0; u.u_yb.Q = 0;
        u.u_pr.Q = 0; u.u_t.Q = 0; u.u_ir.R = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h", s_x, s_y, s_px, s_py);
            for (k = 0; k < 24; k = k + 1) n = n + $fscanf(fs, " %h", c[k]);
            n = n + $fscanf(fs, " %h %h %h %h %h %h\n", s_pext, s_ppext, s_rext, s_pflt, s_ppflt, s_rflt);
            if (n == 34) begin
                X = s_x; Y = s_y; PX = s_px; PY = s_py;
                {ENXA_n, ENXB_n, ENYA_n, ENYB_n, ENI_n, ENP_n, ENT_n} =
                    {c[0], c[1], c[2], c[3], c[4], c[5], c[6]};
                {XSEL, YSEL, TCX, TCY, ACC0, ACC1, RND} = {c[7], c[8], c[9], c[10], c[11], c[12], c[13]};
                {FTX, FTY, FTI, FTP, FA, TSEL, PSEL0, PSEL1, OE_n, SLAVE} =
                    {c[14], c[15], c[16], c[17], c[18], c[19], c[20], c[21], c[22], c[23]};
                {PEXT, PPEXT, REXT, PFLT, PPFLT, RFLT} = {s_pext, s_ppext, s_rext, s_pflt, s_ppflt, s_rflt};
                #5;
                $fwrite(ft, "%h %h %h %h %h %h %h |", P_out, P_oe, PP_out, PP_oe,
                        PRERR_out, PRERR_oe, HDERR);
                CLK = 1; #5; CLK = 0; #1;
                $fwrite(ft, " %h %h %h %h %h %h %h\n", u.u_pr.Q, u.u_t.Q, u.u_xa.Q, u.u_xb.Q,
                        u.u_ya.Q, u.u_yb.Q, u.u_ir.R);
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29323: ran %0d cycles", cycles);
        $finish;
    end
endmodule
