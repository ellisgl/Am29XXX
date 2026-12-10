`timescale 1ns/1ps
`default_nettype none
// Single-slice test: drives am2901 from a stimulus file and writes a trace of
// its outputs and internal state for tools/am2901_model.py to check.
//   +stim=<file>   lines: I A B D CN OE_n RAM0_in RAM3_in Q0_in Q3_in (hex)
//   +trace=<file>  see tools/am2901_model.py
module tb_am2901;
    reg  [8:0] I = 0;
    reg  [3:0] A = 0, B = 0, D = 0;
    reg        CN = 0, OE_n = 0, CP = 0;
    reg        RAM0_in = 0, RAM3_in = 0, Q0_in = 0, Q3_in = 0;
    wire [3:0] Y;
    wire       Y_OE, F3, F_ZERO, CN4, OVR, P_n, G_n;
    wire       RAM0_out, RAM0_oe, RAM3_out, RAM3_oe, Q0_out, Q0_oe, Q3_out, Q3_oe;

    am2901 dut (.CP(CP), .I(I), .A(A), .B(B), .D(D), .CN(CN), .OE_n(OE_n),
                .Y(Y), .Y_OE(Y_OE), .F3(F3), .F_ZERO(F_ZERO), .CN4(CN4), .OVR(OVR),
                .P_n(P_n), .G_n(G_n),
                .RAM0_in(RAM0_in), .RAM0_out(RAM0_out), .RAM0_oe(RAM0_oe),
                .RAM3_in(RAM3_in), .RAM3_out(RAM3_out), .RAM3_oe(RAM3_oe),
                .Q0_in(Q0_in), .Q0_out(Q0_out), .Q0_oe(Q0_oe),
                .Q3_in(Q3_in), .Q3_out(Q3_out), .Q3_oe(Q3_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, k, cycles;
    reg [8:0] s_i;
    reg [3:0] s_a, s_b, s_d;
    reg       s_cn, s_oe, s_r0, s_r3, s_q0, s_q3;
    reg [15:0] pre;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2901: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2901: cannot open files"); $finish; end

        // The chip has no reset; start from all-zero state to match the model.
        for (k = 0; k < 16; k = k + 1) dut.u_ram.mem[k] = 4'h0;
        dut.u_q.Q = 4'h0;

        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h\n",
                        s_i, s_a, s_b, s_d, s_cn, s_oe, s_r0, s_r3, s_q0, s_q3);
            if (n == 10) begin
                {I, A, B, D, CN, OE_n, RAM0_in, RAM3_in, Q0_in, Q3_in} =
                    {s_i, s_a, s_b, s_d, s_cn, s_oe, s_r0, s_r3, s_q0, s_q3};
                #5;
                $fwrite(ft, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h",
                        Y, Y_OE, F3, F_ZERO, CN4, OVR, P_n, G_n,
                        RAM0_out, RAM0_oe, RAM3_out, RAM3_oe, Q0_out, Q0_oe, Q3_out, Q3_oe);
                CP = 1; #5; CP = 0; #1;
                $fwrite(ft, " %h", dut.u_q.Q);
                for (k = 0; k < 16; k = k + 1) $fwrite(ft, " %h", dut.u_ram.mem[k]);
                $fwrite(ft, "\n");
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2901: ran %0d cycles", cycles);
        $finish;
    end
endmodule
