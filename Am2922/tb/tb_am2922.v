`timescale 1ns/1ps
`default_nettype none
// One Am2922 against tools/am2922_model.py: per line, inputs applied (CLR
// asynchronously), the outputs sampled, then a rising CP edge and the
// register sampled.
//   +stim=<file>   D A B C POL RE_n CLR_n ME_n OE_n (hex)
//   +trace=<file>  Y Y_oe Q ({POL, C, B, A}, after the edge)
module tb_am2922;
    reg  [7:0] D = 0;
    reg        CP = 0, A = 0, B = 0, C = 0, POL = 0, RE_n = 1, CLR_n = 1, ME_n = 1, OE_n = 1;
    wire       Y, Y_oe;

    am2922 u (.CP(CP), .D(D), .A(A), .B(B), .C(C), .POL(POL), .RE_n(RE_n), .CLR_n(CLR_n),
              .ME_n(ME_n), .OE_n(OE_n), .Y(Y), .Y_oe(Y_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [7:0] s_d;
    reg       s[0:7];

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2922: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2922: cannot open files"); $finish; end
        u.u_reg.Q_SEL = 0; u.u_reg.Q_POL = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h\n", s_d, s[0], s[1], s[2], s[3], s[4],
                        s[5], s[6], s[7]);
            if (n == 9) begin
                D = s_d;
                {A, B, C, POL, RE_n, CLR_n, ME_n, OE_n} =
                    {s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7]};
                #5;
                $fwrite(ft, "%h %h", Y, Y_oe);
                CP = 1; #4;
                $fwrite(ft, " %h\n", {u.u_reg.Q_POL, u.u_reg.Q_SEL});
                CP = 0; #1;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2922: ran %0d cycles", cycles);
        $finish;
    end
endmodule
