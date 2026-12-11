`timescale 1ns/1ps
`default_nettype none
// One Am29520 (or, with AM29521 defined, an Am29521) against
// tools/am29520_model.py: per line, inputs applied, outputs sampled, a
// rising CLK edge, registers sampled.
//   +stim=<file>   I D S OE_n (hex)
//   +trace=<file>  Y Y_oe A1 A2 B1 B2
`ifdef AM29521
`define DUT am29521
`define TB tb_am29521
`else
`define DUT am29520
`define TB tb_am29520
`endif
module `TB;
    reg  [1:0] I = 3, S = 0;
    reg  [7:0] D = 0;
    reg        OE_n = 1, CLK = 0;
    wire [7:0] Y;
    wire       Y_oe;

    `DUT u (.CLK(CLK), .I(I), .D(D), .S(S), .OE_n(OE_n), .Y(Y), .Y_oe(Y_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [1:0] s_i, s_s;
    reg [7:0] s_d;
    reg       s_oe;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL: cannot open files"); $finish; end
        u.u_reg.A1 = 0; u.u_reg.A2 = 0; u.u_reg.B1 = 0; u.u_reg.B2 = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h\n", s_i, s_d, s_s, s_oe);
            if (n == 4) begin
                {I, D, S, OE_n} = {s_i, s_d, s_s, s_oe};
                #5;
                $fwrite(ft, "%h %h", Y, Y_oe);
                CLK = 1; #4;
                $fwrite(ft, " %h %h %h %h\n", u.u_reg.A1, u.u_reg.A2, u.u_reg.B1, u.u_reg.B2);
                CLK = 0; #1;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("ran %0d cycles", cycles);
        $finish;
    end
endmodule
