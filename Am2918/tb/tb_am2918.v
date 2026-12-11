`timescale 1ns/1ps
`default_nettype none
// One Am2918 against tools/am2918_model.py: per line, inputs applied, outputs
// sampled, a rising CP edge, Q sampled.
//   +stim=<file>   D OE_n (hex)
//   +trace=<file>  Q Y Y_oe Q(after the edge)
module tb_am2918;
    reg  [3:0] D = 0;
    reg        OE_n = 1, CP = 0;
    wire [3:0] Q, Y;
    wire       Y_oe;

    am2918 u (.CP(CP), .D(D), .OE_n(OE_n), .Q(Q), .Y(Y), .Y_oe(Y_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [3:0] s_d;
    reg       s_oe;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2918: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2918: cannot open files"); $finish; end
        u.u_reg.Q = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h\n", s_d, s_oe);
            if (n == 2) begin
                {D, OE_n} = {s_d, s_oe};
                #5;
                $fwrite(ft, "%h %h %h", Q, Y, Y_oe);
                CP = 1; #4;
                $fwrite(ft, " %h\n", Q);
                CP = 0; #1;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2918: ran %0d cycles", cycles);
        $finish;
    end
endmodule
