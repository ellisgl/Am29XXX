`timescale 1ns/1ps
`default_nettype none
// Am2930 test: NS slices (1, or 4 for a 16-bit address) sharing I, CC, IEN,
// RE and OE. The adder ripples CN4 -> CN and the incrementer CI4 -> CI.
//   +stim=<file>   lines: I CC_n IEN_n RE_n OE_n D CN CI (hex)
//   +trace=<file>  see tools/am2930_model.py
module tb_am2930 #(parameter NS = 1);
    localparam W = 4 * NS;

    reg  [4:0]   I = 0;
    reg          CC_n = 1, IEN_n = 1, RE_n = 1, OE_n = 0, CN = 0, CI = 0, CP = 0;
    reg  [W-1:0] D = 0;
    wire [W-1:0] Y;
    wire [NS-1:0] y_oe, gn, pn, empty_n, full_n;
    wire [NS:0]  cn, ci;
    wire [W-1:0] pc_w, r_w;
    wire [17*W-1:0] ram_w;           // locations 1..17, location j at (j-1)*W

    assign cn[0] = CN;
    assign ci[0] = CI;

    genvar k, j;
    generate
        for (k = 0; k < NS; k = k + 1) begin : sl
            am2930 u (.CP(CP), .I(I), .CC_n(CC_n), .IEN_n(IEN_n), .RE_n(RE_n), .OE_n(OE_n),
                      .D(D[4*k +: 4]), .CN(cn[k]), .CI(ci[k]),
                      .Y(Y[4*k +: 4]), .Y_oe(y_oe[k]), .CN4(cn[k+1]),
                      .G_n(gn[k]), .P_n(pn[k]), .CI4(ci[k+1]),
                      .EMPTY_n(empty_n[k]), .FULL_n(full_n[k]));
            assign pc_w[4*k +: 4] = u.u_pc.Q;
            assign r_w[4*k +: 4]  = u.u_r.R;
            for (j = 1; j <= 17; j = j + 1) begin : rw
                assign ram_w[(j-1)*W + 4*k +: 4] = u.u_stack.ram[j];
            end
            // No reset pin; start from zero to match the model.
            integer m;
            initial begin
                u.u_pc.Q = 0; u.u_r.R = 0; u.u_sp.SP = 0;
                for (m = 1; m <= 17; m = m + 1) u.u_stack.ram[m] = 0;
            end
        end
    endgenerate

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, w, cycles;
    reg [4:0]   s_i;
    reg [W-1:0] s_d;
    reg         s_cc, s_ien, s_re, s_oe, s_cn, s_ci;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2930: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2930: cannot open files"); $finish; end

        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h\n", s_i, s_cc, s_ien, s_re, s_oe, s_d, s_cn, s_ci);
            if (n == 8) begin
                {I, CC_n, IEN_n, RE_n, OE_n, D, CN, CI} = {s_i, s_cc, s_ien, s_re, s_oe, s_d, s_cn, s_ci};
                #5;
                if (y_oe != {NS{y_oe[0]}} || empty_n != {NS{empty_n[0]}} || full_n != {NS{full_n[0]}})
                    $display("FAIL tb_am2930: slices disagree on OE/EMPTY/FULL at cycle %0d", cycles);
                $fwrite(ft, "%h %h %h %h %h %h %h %h", Y, y_oe[0], cn[NS], gn, pn, ci[NS],
                        empty_n[0], full_n[0]);
                CP = 1; #5; CP = 0; #1;
                $fwrite(ft, " %h %h %h", pc_w, r_w, sl[0].u.u_sp.SP);
                for (w = 0; w < 17; w = w + 1) $fwrite(ft, " %h", ram_w[w*W +: W]);
                $fwrite(ft, "\n");
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2930: %0d slice(s), ran %0d cycles", NS, cycles);
        $finish;
    end
endmodule
