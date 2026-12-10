`timescale 1ns/1ps
`default_nettype none
// Four Am29C101 slices as a 64-bit ALU with an Am2902 look-ahead carry
// generator (../Am2902). Checks the wiring a reuser needs: G_n/P_n into the
// Am2902, its CNX/CNY/CNZ into slices 1-3, RAM15/Q15 of each slice tied to
// RAM0/Q0 of the next, F_ZERO wire-ANDed.
//   +stim=<file>   lines: I A B D CN OE_n RAM0_in RAM63_in Q0_in Q63_in (hex)
//   +trace=<file>  as tb_am29101, 64 bits wide (tools/am29101_model.py ccheck)
module tb_am29101_cascade;
    localparam N = 4;

    reg  [8:0]  I = 0;
    reg  [3:0]  A = 0, B = 0;
    reg  [63:0] D = 0;
    reg         CN = 0, OE_n = 0, CP = 0;
    reg         RAM0_ext = 0, RAM63_ext = 0, Q0_ext = 0, Q63_ext = 0;

    wire [N-1:0] c;
    wire [63:0]  y;
    wire [N-1:0] y_oe, f15, fz, cn16, ovr, pn, gn;
    wire [N-1:0] r0_out, r0_oe, r15_out, r15_oe, q0_out, q0_oe, q15_out, q15_oe;
    wire [N-1:0] r0_in, r15_in, q0_in, q15_in;
    wire         la_g_n, la_p_n;

    assign c[0] = CN;
    am2902 u_la (.CN(CN), .Gi_n(gn), .Pi_n(pn), .CNX(c[1]), .CNY(c[2]), .CNZ(c[3]),
                 .G_n(la_g_n), .P_n(la_p_n));

    genvar k;
    generate
        for (k = 0; k < N; k = k + 1) begin : sl
            assign r0_in[k]  = (k == 0)     ? RAM0_ext  : r15_out[k-1];
            assign q0_in[k]  = (k == 0)     ? Q0_ext    : q15_out[k-1];
            assign r15_in[k] = (k == N - 1) ? RAM63_ext : r0_out[k+1];
            assign q15_in[k] = (k == N - 1) ? Q63_ext   : q0_out[k+1];

            am29101 u (.CP(CP), .I(I), .A(A), .B(B), .D(D[16*k +: 16]), .CN(c[k]),
                       .OE_n(OE_n), .Y(y[16*k +: 16]), .Y_OE(y_oe[k]), .F15(f15[k]),
                       .F_ZERO(fz[k]), .CN16(cn16[k]), .OVR(ovr[k]), .P_n(pn[k]), .G_n(gn[k]),
                       .RAM0_in(r0_in[k]),   .RAM0_out(r0_out[k]),   .RAM0_oe(r0_oe[k]),
                       .RAM15_in(r15_in[k]), .RAM15_out(r15_out[k]), .RAM15_oe(r15_oe[k]),
                       .Q0_in(q0_in[k]),     .Q0_out(q0_out[k]),     .Q0_oe(q0_oe[k]),
                       .Q15_in(q15_in[k]),   .Q15_out(q15_out[k]),   .Q15_oe(q15_oe[k]));
        end
    endgenerate

    // Both ends of a shift link must never drive at once.
    always @* begin
        if ((r15_oe[N-2:0] & r0_oe[N-1:1]) != 0 || (q15_oe[N-2:0] & q0_oe[N-1:1]) != 0)
            if ($time > 0) $display("FAIL tb_am29101_cascade: shift link driven from both ends at %0t", $time);
    end

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, w, cycles;
    reg [8:0]  s_i;
    reg [3:0]  s_a, s_b;
    reg [63:0] s_d;
    reg        s_cn, s_oe, s_r0, s_r63, s_q0, s_q63;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29101_cascade: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29101_cascade: cannot open files"); $finish; end
        for (w = 0; w < 16; w = w + 1) begin
            sl[0].u.u_ram.mem[w] = 16'h0; sl[1].u.u_ram.mem[w] = 16'h0;
            sl[2].u.u_ram.mem[w] = 16'h0; sl[3].u.u_ram.mem[w] = 16'h0;
        end
        sl[0].u.u_q.Q = 16'h0; sl[1].u.u_q.Q = 16'h0; sl[2].u.u_q.Q = 16'h0; sl[3].u.u_q.Q = 16'h0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h\n",
                        s_i, s_a, s_b, s_d, s_cn, s_oe, s_r0, s_r63, s_q0, s_q63);
            if (n == 10) begin
                {I, A, B, D, CN, OE_n, RAM0_ext, RAM63_ext, Q0_ext, Q63_ext} =
                    {s_i, s_a, s_b, s_d, s_cn, s_oe, s_r0, s_r63, s_q0, s_q63};
                #5;
                if (y_oe != {N{y_oe[0]}}) $display("FAIL tb_am29101_cascade: Y_OE differs between slices");
                $fwrite(ft, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h |",
                        y, y_oe[0], f15[N-1], &fz, cn16[N-1], ovr[N-1], la_p_n, la_g_n,
                        r0_out[0], r0_oe[0], r15_out[N-1], r15_oe[N-1],
                        q0_out[0], q0_oe[0], q15_out[N-1], q15_oe[N-1]);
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
        $display("tb_am29101_cascade: ran %0d cycles", cycles);
        $finish;
    end
endmodule
