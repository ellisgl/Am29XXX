`timescale 1ns/1ps
`default_nettype none
// Am2909 test: NS slices in a ripple chain (NS = 1 for one slice, 3 for the
// 12-bit sequencer of the datasheet's Figure 9). All slices share S, FE_n,
// PUP, RE_n, ZERO_n and OE_n; CN4 of each slice feeds CN of the next.
//   +stim=<file>   lines: S FE_n PUP RE_n R D ORI ZERO_n OE_n CN (hex)
//   +trace=<file>  see tools/am2909_model.py
module tb_am2909 #(parameter NS = 1);
    localparam W = 4 * NS;

    reg  [1:0]   S = 0;
    reg          FE_n = 1, PUP = 0, RE_n = 1, ZERO_n = 1, OE_n = 0, CN = 0, CP = 0;
    reg  [W-1:0] R = 0, D = 0, ORI = 0;
    wire [W-1:0] Y;
    wire [NS-1:0] y_oe;
    wire [NS:0]  c;

    assign c[0] = CN;

    // Gathered across the slices: uPC, AR and stack words STK0..STK3.
    wire [W-1:0] upc_w, ar_w, stk0, stk1, stk2, stk3;

    genvar k;
    generate
        for (k = 0; k < NS; k = k + 1) begin : sl
            am2909 u (.CP(CP), .S(S), .FE_n(FE_n), .PUP(PUP), .RE_n(RE_n),
                      .R(R[4*k +: 4]), .D(D[4*k +: 4]), .ORI(ORI[4*k +: 4]),
                      .ZERO_n(ZERO_n), .OE_n(OE_n), .CN(c[k]),
                      .Y(Y[4*k +: 4]), .Y_oe(y_oe[k]), .CN4(c[k+1]));
            assign upc_w[4*k +: 4] = u.u_upc.Q;
            assign ar_w[4*k +: 4]  = u.u_ar.Q;
            assign stk0[4*k +: 4]  = u.u_file.mem[u.u_sp.SP];
            assign stk1[4*k +: 4]  = u.u_file.mem[u.u_sp.SP - 2'd1];
            assign stk2[4*k +: 4]  = u.u_file.mem[u.u_sp.SP - 2'd2];
            assign stk3[4*k +: 4]  = u.u_file.mem[u.u_sp.SP - 2'd3];
            // No reset on the chip; start from zero to match the model.
            initial begin
                u.u_upc.Q = 0; u.u_ar.Q = 0; u.u_sp.SP = 0;
                u.u_file.mem[0] = 0; u.u_file.mem[1] = 0; u.u_file.mem[2] = 0; u.u_file.mem[3] = 0;
            end
        end
    endgenerate

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [1:0]   s_s;
    reg [W-1:0] s_r, s_d, s_or;
    reg         s_fe, s_pup, s_re, s_z, s_oe, s_cn;

    initial begin
        if (NS > 3) begin $display("FAIL tb_am2909: NS must be 1..3"); $finish; end
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2909: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2909: cannot open files"); $finish; end

        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h\n",
                        s_s, s_fe, s_pup, s_re, s_r, s_d, s_or, s_z, s_oe, s_cn);
            if (n == 10) begin
                {S, FE_n, PUP, RE_n, R, D, ORI, ZERO_n, OE_n, CN} =
                    {s_s, s_fe, s_pup, s_re, s_r, s_d, s_or, s_z, s_oe, s_cn};
                #5;
                $fwrite(ft, "%h %h %h", Y, y_oe[0], c[NS]);
                CP = 1; #5; CP = 0; #1;
                $fwrite(ft, " %h %h %h %h %h %h\n", upc_w, ar_w, stk0, stk1, stk2, stk3);
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2909: %0d slice(s), ran %0d cycles", NS, cycles);
        $finish;
    end
endmodule
