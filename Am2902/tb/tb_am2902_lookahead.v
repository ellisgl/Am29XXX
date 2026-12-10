`timescale 1ns/1ps
`default_nettype none
// Four Am2901 slices as a 16-bit ALU with carries from an Am2902, wired as in
// the Am2902 datasheet application: slice k P_n/G_n -> Pi_n[k]/Gi_n[k];
// slice 0 takes CN, slices 1-3 take CNX, CNY, CNZ. Shift pins are linked
// between neighbouring slices as in Am2901/tb/tb_am2901_cascade.v.
//   +stim=<file>   lines: I A B D CN OE_n RAM0_in RAM15_in Q0_in Q15_in (hex)
//   +trace=<file>  see tools/am2902_model.py
module tb_am2902_lookahead;
    localparam N = 4;

    reg  [8:0]  I = 0;
    reg  [3:0]  A = 0, B = 0;
    reg  [15:0] D = 0;
    reg         CN = 0, OE_n = 0, CP = 0;
    reg         RAM0_ext = 0, RAM15_ext = 0, Q0_ext = 0, Q15_ext = 0;

    wire [N-1:0] c;               // carry into each slice
    wire [N-1:0] cn4;
    wire [15:0]  y;
    wire [N-1:0] y_oe, f3, fz, ovr, pn, gn;
    wire [N-1:0] r0_out, r0_oe, r3_out, r3_oe, q0_out, q0_oe, q3_out, q3_oe;
    wire [N-1:0] r0_in, r3_in, q0_in, q3_in;
    wire         la_g_n, la_p_n;

    am2902 u_la (.CN(CN), .Gi_n(gn), .Pi_n(pn),
                 .CNX(c[1]), .CNY(c[2]), .CNZ(c[3]), .G_n(la_g_n), .P_n(la_p_n));
    assign c[0] = CN;

    genvar k;
    generate
        for (k = 0; k < N; k = k + 1) begin : sl
            assign r0_in[k] = (k == 0)     ? RAM0_ext  : r3_out[k-1];
            assign q0_in[k] = (k == 0)     ? Q0_ext    : q3_out[k-1];
            assign r3_in[k] = (k == N - 1) ? RAM15_ext : r0_out[k+1];
            assign q3_in[k] = (k == N - 1) ? Q15_ext   : q0_out[k+1];

            am2901 u (.CP(CP), .I(I), .A(A), .B(B), .D(D[4*k +: 4]), .CN(c[k]),
                      .OE_n(OE_n), .Y(y[4*k +: 4]), .Y_OE(y_oe[k]), .F3(f3[k]),
                      .F_ZERO(fz[k]), .CN4(cn4[k]), .OVR(ovr[k]), .P_n(pn[k]), .G_n(gn[k]),
                      .RAM0_in(r0_in[k]), .RAM0_out(r0_out[k]), .RAM0_oe(r0_oe[k]),
                      .RAM3_in(r3_in[k]), .RAM3_out(r3_out[k]), .RAM3_oe(r3_oe[k]),
                      .Q0_in(q0_in[k]),   .Q0_out(q0_out[k]),   .Q0_oe(q0_oe[k]),
                      .Q3_in(q3_in[k]),   .Q3_out(q3_out[k]),   .Q3_oe(q3_oe[k]));
        end
    endgenerate

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, w, cycles;
    reg [8:0]  s_i;
    reg [3:0]  s_a, s_b;
    reg [15:0] s_d;
    reg        s_cn, s_oe, s_r0, s_r15, s_q0, s_q15;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2902_lookahead: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2902_lookahead: cannot open files"); $finish; end

        for (w = 0; w < 16; w = w + 1) begin
            sl[0].u.u_ram.mem[w] = 4'h0; sl[1].u.u_ram.mem[w] = 4'h0;
            sl[2].u.u_ram.mem[w] = 4'h0; sl[3].u.u_ram.mem[w] = 4'h0;
        end
        sl[0].u.u_q.Q = 4'h0; sl[1].u.u_q.Q = 4'h0; sl[2].u.u_q.Q = 4'h0; sl[3].u.u_q.Q = 4'h0;

        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h\n",
                        s_i, s_a, s_b, s_d, s_cn, s_oe, s_r0, s_r15, s_q0, s_q15);
            if (n == 10) begin
                {I, A, B, D, CN, OE_n, RAM0_ext, RAM15_ext, Q0_ext, Q15_ext} =
                    {s_i, s_a, s_b, s_d, s_cn, s_oe, s_r0, s_r15, s_q0, s_q15};
                #5;
                $fwrite(ft, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h",
                        y, &fz, cn4[N-1], ovr[N-1], f3[N-1],
                        r0_out[0], r0_oe[0], r3_out[N-1], r3_oe[N-1],
                        q0_out[0], q0_oe[0], q3_out[N-1], q3_oe[N-1],
                        la_g_n, la_p_n);
                CP = 1; #5; CP = 0; #1;
                $fwrite(ft, " %h", {sl[3].u.u_q.Q, sl[2].u.u_q.Q, sl[1].u.u_q.Q, sl[0].u.u_q.Q});
                for (w = 0; w < 16; w = w + 1)
                    $fwrite(ft, " %h", {sl[3].u.u_ram.mem[w], sl[2].u.u_ram.mem[w],
                                        sl[1].u.u_ram.mem[w], sl[0].u.u_ram.mem[w]});
                $fwrite(ft, "\n");
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2902_lookahead: ran %0d cycles", cycles);
        $finish;
    end
endmodule
