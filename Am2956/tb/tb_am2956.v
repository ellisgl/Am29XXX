`timescale 1ns/1ps
`default_nettype none
// The Am2956, or with DUT=am2957 the Am2957; with CLOCKED, their _CLK parts.
// Against tools/am2956_model.py. Latch parts: per line, a closing G is
// lowered first, then D applied, then an opening G raised; the settled
// outputs and latches sampled. CLOCKED: inputs applied, outputs sampled, a
// rising CLK edge, the register sampled.
//   +stim=<file>   G OE_n D (hex)
//   +trace=<file>  Y Y_oe Q
`ifndef DUT
`define DUT am2956
`endif
module tb_am2956;
    reg  [7:0] D = 0;
    reg        G = 0, OE_n = 1, CLK = 0;
    wire [7:0] Y;
    wire       Y_oe;

    `DUT u (
`ifdef CLOCKED
        .CLK(CLK),
`endif
        .G(G), .OE_n(OE_n), .D(D), .Y(Y), .Y_oe(Y_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, lines;
    reg [7:0] s_d;
    reg       s_g, s_oe;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2956: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2956: cannot open files"); $finish; end
`ifdef CLOCKED
        u.u_reg.Q = 0;
`else
        G = 1; #1; G = 0; #1;
`endif
        lines = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h\n", s_g, s_oe, s_d);
            if (n == 3) begin
`ifdef CLOCKED
                {G, OE_n, D} = {s_g, s_oe, s_d};
                #5;
                $fwrite(ft, "%h %h", Y, Y_oe);
                CLK = 1; #4;
                $fwrite(ft, " %h\n", u.q);
                CLK = 0; #1;
`else
                G = G & s_g; #1;
                {OE_n, D} = {s_oe, s_d}; #1;
                G = s_g; #3;
                $fwrite(ft, "%h %h %h\n", Y, Y_oe, u.q);
`endif
                lines = lines + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2956: ran %0d lines", lines);
        $finish;
    end
endmodule
