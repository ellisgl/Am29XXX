`timescale 1ns/1ps
`default_nettype none
// One Am2921 against tools/am2921_model.py: per line, inputs applied and the
// outputs sampled.
//   +stim=<file>   A B C E1_n E2_n E3 E4 POL OE1_n OE2_n (hex)
//   +trace=<file>  Y Y_oe
module tb_am2921;
    reg  [9:0] in = 0;
    wire [7:0] Y;
    wire       Y_oe;

    am2921 u (.A(in[9]), .B(in[8]), .C(in[7]), .E1_n(in[6]), .E2_n(in[5]), .E3(in[4]),
              .E4(in[3]), .POL(in[2]), .OE1_n(in[1]), .OE2_n(in[0]), .Y(Y), .Y_oe(Y_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, lines;
    reg s0, s1, s2, s3, s4, s5, s6, s7, s8, s9;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2921: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2921: cannot open files"); $finish; end
        lines = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h\n", s9, s8, s7, s6, s5, s4, s3, s2, s1, s0);
            if (n == 10) begin
                in = {s9, s8, s7, s6, s5, s4, s3, s2, s1, s0};
                #5;
                $fwrite(ft, "%h %h\n", Y, Y_oe);
                lines = lines + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2921: ran %0d lines", lines);
        $finish;
    end
endmodule
