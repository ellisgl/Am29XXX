`timescale 1ns/1ps
`default_nettype none
// Am2932 test: NS slices (1, or 4 for a 16-bit address) sharing I. The adder
// ripples CN4 -> CN and the incrementer CI4 -> CI.
//   +stim=<file>   lines: I D CN CI (hex)
//   +trace=<file>  see tools/am2932_model.py
module tb_am2932 #(parameter NS = 1);
    localparam W = 4 * NS;

    reg  [3:0]   I = 1;
    reg          CN = 0, CI = 0, CP = 0;
    reg  [W-1:0] D = 0;
    wire [W-1:0] Y;
    wire [NS-1:0] y_oe, full_n;
    wire [NS:0]  cn, ci;
    wire [W-1:0] pc_w, r_w;
    wire [17*W-1:0] ram_w;           // locations 1..17, location j at (j-1)*W

    assign cn[0] = CN;
    assign ci[0] = CI;

    genvar k, j;
    generate
        for (k = 0; k < NS; k = k + 1) begin : sl
            am2932 u (.CP(CP), .I(I), .D(D[4*k +: 4]), .CN(cn[k]), .CI(ci[k]),
                      .Y(Y[4*k +: 4]), .Y_oe(y_oe[k]), .CN4(cn[k+1]), .CI4(ci[k+1]),
                      .FULL_n(full_n[k]));
            assign pc_w[4*k +: 4] = u.u_core.u_pc.Q;
            assign r_w[4*k +: 4]  = u.u_core.u_r.R;
            for (j = 1; j <= 17; j = j + 1) begin : rw
                assign ram_w[(j-1)*W + 4*k +: 4] = u.u_core.u_stack.ram[j];
            end
            // No reset pin; start from zero to match the model.
            integer m;
            initial begin
                u.u_core.u_pc.Q = 0; u.u_core.u_r.R = 0; u.u_core.u_sp.SP = 0;
                for (m = 1; m <= 17; m = m + 1) u.u_core.u_stack.ram[m] = 0;
            end
        end
    endgenerate

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, w, cycles;
    reg [3:0]   s_i;
    reg [W-1:0] s_d;
    reg         s_cn, s_ci;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2932: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2932: cannot open files"); $finish; end

        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h\n", s_i, s_d, s_cn, s_ci);
            if (n == 4) begin
                {I, D, CN, CI} = {s_i, s_d, s_cn, s_ci};
                #5;
                if (y_oe != {NS{y_oe[0]}} || full_n != {NS{full_n[0]}})
                    $display("FAIL tb_am2932: slices disagree on OE/FULL at cycle %0d", cycles);
                $fwrite(ft, "%h %h %h %h %h", Y, y_oe[0], cn[NS], ci[NS], full_n[0]);
                CP = 1; #5; CP = 0; #1;
                $fwrite(ft, " %h %h %h", pc_w, r_w, sl[0].u.u_core.u_sp.SP);
                for (w = 0; w < 17; w = w + 1) $fwrite(ft, " %h", ram_w[w*W +: W]);
                $fwrite(ft, "\n");
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2932: %0d slice(s), ran %0d cycles", NS, cycles);
        $finish;
    end
endmodule
