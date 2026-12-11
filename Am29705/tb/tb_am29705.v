`timescale 1ns/1ps
`default_nettype none
// One Am29705 against tools/am29705_model.py: each line is one settled state
// of the inputs. The trace has the outputs and the whole RAM.
//   +stim=<file>   A B D WE1_n WE2_n LE ALO_n OEA_n OEB_n (hex)
//   +trace=<file>  YA YA_oe YB YB_oe | M0 .. M15
module tb_am29705;
    reg  [3:0] A = 0, B = 0, D = 0;
    reg        WE1_n = 1, WE2_n = 1, LE = 0, ALO_n = 1, OEA_n = 1, OEB_n = 1;
    wire [3:0] YA, YB;
    wire       YA_oe, YB_oe;

    am29705 u (.A(A), .B(B), .D(D), .WE1_n(WE1_n), .WE2_n(WE2_n), .LE(LE), .ALO_n(ALO_n),
               .OEA_n(OEA_n), .OEB_n(OEB_n), .YA(YA), .YA_oe(YA_oe), .YB(YB), .YB_oe(YB_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, w, cycles;
    reg [3:0] s_a, s_b, s_d;
    reg       s_we1, s_we2, s_le, s_alo, s_oea, s_oeb;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29705: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29705: cannot open files"); $finish; end
        for (w = 0; w < 16; w = w + 1) u.u_ram.mem[w] = 0;
        u.u_la.Q = 0; u.u_lb.Q = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h\n", s_a, s_b, s_d, s_we1, s_we2, s_le,
                        s_alo, s_oea, s_oeb);
            if (n == 9) begin
                // In the order the setup and hold times ask for: (1) end the
                // write and close the latches that close, (2) change the
                // addresses, data and the other controls, (3) start the write.
                {WE1_n, WE2_n} = 2'b11;
                if (!s_le) LE = 0;
                #2;
                {A, B, D, LE, ALO_n, OEA_n, OEB_n} = {s_a, s_b, s_d, s_le, s_alo, s_oea, s_oeb};
                #2;
                {WE1_n, WE2_n} = {s_we1, s_we2};
                #6;
                $fwrite(ft, "%h %h %h %h |", YA, YA_oe, YB, YB_oe);
                for (w = 0; w < 16; w = w + 1) $fwrite(ft, " %h", u.u_ram.mem[w]);
                $fwrite(ft, "\n");
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29705: ran %0d cycles", cycles);
        $finish;
    end
endmodule
