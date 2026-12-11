`timescale 1ns/1ps
`default_nettype none
// One Am2958 against tools/am2958_model.py: per line, inputs applied and the
// outputs sampled.
//   +stim=<file>   G1_n G2_n A1 A2 (hex)
//   +trace=<file>  Y1 Y1_oe Y2 Y2_oe
module tb_am2958;
    reg        G1_n = 1, G2_n = 1;
    reg  [3:0] A1 = 0, A2 = 0;
    wire [3:0] Y1, Y2;
    wire       Y1_oe, Y2_oe;

    am2958 u (.G1_n(G1_n), .G2_n(G2_n), .A1(A1), .A2(A2), .Y1(Y1), .Y1_oe(Y1_oe), .Y2(Y2), .Y2_oe(Y2_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, lines;
    reg       s_g1, s_g2;
    reg [3:0] s_a1, s_a2;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2958: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2958: cannot open files"); $finish; end
        lines = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h\n", s_g1, s_g2, s_a1, s_a2);
            if (n == 4) begin
                {G1_n, G2_n, A1, A2} = {s_g1, s_g2, s_a1, s_a2};
                #5;
                $fwrite(ft, "%h %h %h %h\n", Y1, Y1_oe, Y2, Y2_oe);
                lines = lines + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2958: ran %0d lines", lines);
        $finish;
    end
endmodule
