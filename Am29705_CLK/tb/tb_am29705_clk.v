`timescale 1ns/1ps
`default_nettype none
// One Am29705_CLK against the Am29705 model: each line is one CLK cycle (all
// inputs, then the rising edge). The trace, after the edge, has the outputs and the RAM.
//   +stim=<file>   A B D WE1_n WE2_n LE ALO_n OEA_n OEB_n (hex)
//   +trace=<file>  YA YA_oe YB YB_oe | M0 .. M15
module tb_am29705_clk;
    reg  [3:0] A = 0, B = 0, D = 0;
    reg        CLK = 0, WE1_n = 1, WE2_n = 1, LE = 0, ALO_n = 1, OEA_n = 1, OEB_n = 1;
    wire [3:0] YA, YB;
    wire       YA_oe, YB_oe;

    am29705_clk u (.CLK(CLK), .A(A), .B(B), .D(D), .WE1_n(WE1_n), .WE2_n(WE2_n), .LE(LE), .ALO_n(ALO_n),
               .OEA_n(OEA_n), .OEB_n(OEB_n), .YA(YA), .YA_oe(YA_oe), .YB(YB), .YB_oe(YB_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, w, cycles;
    reg [3:0] s_a, s_b, s_d;
    reg       s_we1, s_we2, s_le, s_alo, s_oea, s_oeb;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29705_clk: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29705_clk: cannot open files"); $finish; end
        for (w = 0; w < 16; w = w + 1) u.u_ram.mem[w] = 0;
        u.u_la.Q = 0; u.u_lb.Q = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h\n", s_a, s_b, s_d, s_we1, s_we2, s_le,
                        s_alo, s_oea, s_oeb);
            if (n == 9) begin
                {A, B, D, WE1_n, WE2_n, LE, ALO_n, OEA_n, OEB_n} =
                    {s_a, s_b, s_d, s_we1, s_we2, s_le, s_alo, s_oea, s_oeb};
                #4; CLK = 1; #1;
                $fwrite(ft, "%h %h %h %h |", YA, YA_oe, YB, YB_oe);
                for (w = 0; w < 16; w = w + 1) $fwrite(ft, " %h", u.u_ram.mem[w]);
                $fwrite(ft, "\n");
                #4; CLK = 0; #1;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29705_clk: ran %0d cycles", cycles);
        $finish;
    end
endmodule
