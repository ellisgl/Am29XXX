`timescale 1ns/1ps
`default_nettype none
// One Am2920 against tools/am2920_model.py: per line, inputs applied, outputs
// sampled, a rising CP edge, the register sampled.
//   +stim=<file>   CLR_n E_n OE_n D (hex)
//   +trace=<file>  Y Y_oe Q(after the edge)
module tb_am2920;
    reg  [7:0] D = 0;
    reg        CLR_n = 1, E_n = 1, OE_n = 1, CP = 0;
    wire [7:0] Y;
    wire       Y_oe;

    am2920 u (.CP(CP), .CLR_n(CLR_n), .E_n(E_n), .OE_n(OE_n), .D(D), .Y(Y), .Y_oe(Y_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [7:0] s_d;
    reg       s_clr, s_e, s_oe;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2920: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2920: cannot open files"); $finish; end
        CLR_n = 0; #1; CLR_n = 1; #1;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h\n", s_clr, s_e, s_oe, s_d);
            if (n == 4) begin
                {CLR_n, E_n, OE_n, D} = {s_clr, s_e, s_oe, s_d};
                #5;
                $fwrite(ft, "%h %h", Y, Y_oe);
                CP = 1; #4;
                $fwrite(ft, " %h\n", u.q);
                CP = 0; #1;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2920: ran %0d cycles", cycles);
        $finish;
    end
endmodule
