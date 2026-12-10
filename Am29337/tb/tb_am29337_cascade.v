`timescale 1ns/1ps
`default_nettype none
// Figure 1: a 32-bit bounds checker from two Am29337s. The comparison starts
// at the least significant slice (SIGNED tied LOW); its COL/COU drive CIL/CIU
// of the most significant slice, whose SIGNED, COL, COU and OOB are the
// array's.
//   +stim=<file>   D(32) ENL ENU CIL CIU SIGNED (hex)
//   +trace=<file>  COL COU OOB (most significant slice)
module tb_am29337_cascade;
    reg  [31:0] D = 0;
    reg         CP = 0, ENL = 0, ENU = 0, CIL = 0, CIU = 0, SIGNED = 0;
    wire        col0, cou0, oob0, COL, COU, OOB;

    am29337 u_lo (.CP(CP), .D(D[15:0]), .ENL(ENL), .ENU(ENU), .CIL(CIL), .CIU(CIU), .SIGNED(1'b0),
                  .COL(col0), .COU(cou0), .OOB(oob0));
    am29337 u_hi (.CP(CP), .D(D[31:16]), .ENL(ENL), .ENU(ENU), .CIL(col0), .CIU(cou0), .SIGNED(SIGNED),
                  .COL(COL), .COU(COU), .OOB(OOB));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [31:0] s_d;
    reg        s_enl, s_enu, s_cil, s_ciu, s_sg;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29337_cascade: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29337_cascade: cannot open files"); $finish; end
        u_lo.u_lower.Q = 0; u_lo.u_upper.Q = 0; u_hi.u_lower.Q = 0; u_hi.u_upper.Q = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h\n", s_d, s_enl, s_enu, s_cil, s_ciu, s_sg);
            if (n == 6) begin
                {D, ENL, ENU, CIL, CIU, SIGNED} = {s_d, s_enl, s_enu, s_cil, s_ciu, s_sg};
                #5;
                $fwrite(ft, "%h %h %h\n", COL, COU, OOB);
                CP = 1; #4; CP = 0; #1;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29337_cascade: ran %0d cycles", cycles);
        $finish;
    end
endmodule
