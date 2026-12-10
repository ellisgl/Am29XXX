`timescale 1ns/1ps
`default_nettype none
// One Am29337 against tools/am29337_model.py: per line, inputs applied, the
// outputs sampled, then a rising CP edge and the limit registers sampled.
//   +stim=<file>   D ENL ENU CIL CIU SIGNED (hex)
//   +trace=<file>  COL COU OOB L U
module tb_am29337;
    reg  [15:0] D = 0;
    reg         CP = 0, ENL = 0, ENU = 0, CIL = 0, CIU = 0, SIGNED = 0;
    wire        COL, COU, OOB;

    am29337 u (.CP(CP), .D(D), .ENL(ENL), .ENU(ENU), .CIL(CIL), .CIU(CIU), .SIGNED(SIGNED),
               .COL(COL), .COU(COU), .OOB(OOB));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [15:0] s_d;
    reg        s_enl, s_enu, s_cil, s_ciu, s_sg;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29337: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29337: cannot open files"); $finish; end
        u.u_lower.Q = 0; u.u_upper.Q = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h\n", s_d, s_enl, s_enu, s_cil, s_ciu, s_sg);
            if (n == 6) begin
                {D, ENL, ENU, CIL, CIU, SIGNED} = {s_d, s_enl, s_enu, s_cil, s_ciu, s_sg};
                #5;
                $fwrite(ft, "%h %h %h", COL, COU, OOB);
                CP = 1; #4;
                $fwrite(ft, " %h %h\n", u.u_lower.Q, u.u_upper.Q);
                CP = 0; #1;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29337: ran %0d cycles", cycles);
        $finish;
    end
endmodule
