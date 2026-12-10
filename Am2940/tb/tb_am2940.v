`timescale 1ns/1ps
`default_nettype none
// Am2940 test: NS slices (1, or 2 for a 16-bit address) sharing I and OEA_n,
// with ACO_n -> ACI_n and WCO_n -> WCI_n rippled and DONE wired-AND (open
// collector). Each slice has its own DATA byte.
//   +stim=<file>   lines: I D_in OEA_n ACI_n WCI_n (hex)
//   +trace=<file>  see tools/am2940_model.py
module tb_am2940 #(parameter NS = 1);
    localparam W = 8 * NS;

    reg  [2:0]    I = 3'd1;
    reg  [W-1:0]  D_in = 0;
    reg           OEA_n = 0, ACI_n = 1, WCI_n = 1, CP = 0;
    wire [W-1:0]  D_out, A;
    wire [NS-1:0] d_oe, a_oe, done;
    wire [NS:0]   ac, wc;
    wire          DONE = &done;
    wire [W-1:0]  ac_w, ar_w, wc_w, wcr_w;
    wire [3*NS-1:0] cr_w;

    assign ac[0] = ACI_n;
    assign wc[0] = WCI_n;

    genvar k;
    generate
        for (k = 0; k < NS; k = k + 1) begin : sl
            am2940 u (.CP(CP), .I(I), .D_in(D_in[8*k +: 8]), .D_out(D_out[8*k +: 8]),
                      .D_oe(d_oe[k]), .A(A[8*k +: 8]), .A_oe(a_oe[k]), .OEA_n(OEA_n),
                      .ACI_n(ac[k]), .ACO_n(ac[k+1]), .WCI_n(wc[k]), .WCO_n(wc[k+1]),
                      .DONE_out(done[k]));
            assign ac_w[8*k +: 8]  = u.u_ac.AC;
            assign ar_w[8*k +: 8]  = u.u_ar.Q;
            assign wc_w[8*k +: 8]  = u.u_wc.WC;
            assign wcr_w[8*k +: 8] = u.u_wcr.Q;
            assign cr_w[3*k +: 3]  = u.u_cr.CR;
            // No reset on the chip; start from zero to match the model.
            initial begin u.u_cr.CR = 0; u.u_ac.AC = 0; u.u_ar.Q = 0; u.u_wc.WC = 0; u.u_wcr.Q = 0; end
        end
    endgenerate

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [2:0]   s_i;
    reg [W-1:0] s_d;
    reg         s_oea, s_aci, s_wci;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2940: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2940: cannot open files"); $finish; end
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h\n", s_i, s_d, s_oea, s_aci, s_wci);
            if (n == 5) begin
                {I, D_in, OEA_n, ACI_n, WCI_n} = {s_i, s_d, s_oea, s_aci, s_wci};
                #5;
                $fwrite(ft, "%h %h %h %h %h %h %h", D_out, d_oe[0], A, a_oe[0],
                        ac[NS], wc[NS], DONE);
                CP = 1; #5; CP = 0; #1;
                $fwrite(ft, " %h %h %h %h %h\n", cr_w, ac_w, ar_w, wc_w, wcr_w);
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2940: %0d slice(s), ran %0d cycles", NS, cycles);
        $finish;
    end
endmodule
