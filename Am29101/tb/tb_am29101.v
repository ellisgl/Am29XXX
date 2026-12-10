`timescale 1ns/1ps
`default_nettype none
// One Am29C101 against tools/am29101_model.py.
//   +stim=<file>   lines: I A B D CN OE_n RAM0_in RAM15_in Q0_in Q15_in (hex)
//   +trace=<file>  outputs before the rising edge of CP, then Q and the RAM after
module tb_am29101;
    reg  [8:0]  I = 0;
    reg  [3:0]  A = 0, B = 0;
    reg  [15:0] D = 0;
    reg         CN = 0, OE_n = 0, CP = 0;
    reg         RAM0_in = 0, RAM15_in = 0, Q0_in = 0, Q15_in = 0;
    wire [15:0] Y;
    wire        Y_OE, F15, F_ZERO, CN16, OVR, P_n, G_n;
    wire        RAM0_out, RAM0_oe, RAM15_out, RAM15_oe, Q0_out, Q0_oe, Q15_out, Q15_oe;

    am29101 u (.CP(CP), .I(I), .A(A), .B(B), .D(D), .CN(CN), .OE_n(OE_n),
               .Y(Y), .Y_OE(Y_OE), .F15(F15), .F_ZERO(F_ZERO), .CN16(CN16), .OVR(OVR),
               .P_n(P_n), .G_n(G_n),
               .RAM0_in(RAM0_in), .RAM0_out(RAM0_out), .RAM0_oe(RAM0_oe),
               .RAM15_in(RAM15_in), .RAM15_out(RAM15_out), .RAM15_oe(RAM15_oe),
               .Q0_in(Q0_in), .Q0_out(Q0_out), .Q0_oe(Q0_oe),
               .Q15_in(Q15_in), .Q15_out(Q15_out), .Q15_oe(Q15_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, w, cycles;
    reg [8:0]  s_i;
    reg [3:0]  s_a, s_b;
    reg [15:0] s_d;
    reg        s_cn, s_oe, s_r0, s_r15, s_q0, s_q15;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29101: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29101: cannot open files"); $finish; end
        for (w = 0; w < 16; w = w + 1) u.u_ram.mem[w] = 16'h0;
        u.u_q.Q = 16'h0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h\n",
                        s_i, s_a, s_b, s_d, s_cn, s_oe, s_r0, s_r15, s_q0, s_q15);
            if (n == 10) begin
                {I, A, B, D, CN, OE_n, RAM0_in, RAM15_in, Q0_in, Q15_in} =
                    {s_i, s_a, s_b, s_d, s_cn, s_oe, s_r0, s_r15, s_q0, s_q15};
                #5;
                $fwrite(ft, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h |",
                        Y, Y_OE, F15, F_ZERO, CN16, OVR, P_n, G_n,
                        RAM0_out, RAM0_oe, RAM15_out, RAM15_oe, Q0_out, Q0_oe, Q15_out, Q15_oe);
                CP = 1; #5; CP = 0; #1;
                $fwrite(ft, " %h", u.u_q.Q);
                for (w = 0; w < 16; w = w + 1) $fwrite(ft, " %h", u.u_ram.mem[w]);
                $fwrite(ft, "\n");
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29101: ran %0d cycles", cycles);
        $finish;
    end
endmodule
