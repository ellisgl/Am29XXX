`timescale 1ns/1ps
`default_nettype none
// One Am2904 against tools/am2904_model.py: per line, inputs applied, the
// outputs sampled, then a rising CP edge and the two status registers sampled.
//   +stim=<file>   I CEu_n CEM_n EZ_n EC_n EN_n EOVR_n IZ IC IN IOVR CX OEY_n OECT_n SE_n
//                  Y_in SIO0_in SIOn_in QIO0_in QIOn_in (hex)
//   +trace=<file>  Y_out Y_oe CT CT_OE C0 SIO0_out/oe SIOn_out/oe QIO0_out/oe QIOn_out/oe U M
module tb_am2904;
    reg  [12:0] I = 0;
    reg         CP = 0, CEu_n = 1, CEM_n = 1, EZ_n = 1, EC_n = 1, EN_n = 1, EOVR_n = 1;
    reg         IZ = 0, IC = 0, IN = 0, IOVR = 0, CX = 0, OEY_n = 1, OECT_n = 1, SE_n = 1;
    reg  [3:0]  Y_in = 0;
    reg         SIO0_in = 0, SIOn_in = 0, QIO0_in = 0, QIOn_in = 0;
    wire [3:0]  Y_out;
    wire        Y_oe, CT, CT_OE, C0;
    wire        SIO0_out, SIO0_oe, SIOn_out, SIOn_oe, QIO0_out, QIO0_oe, QIOn_out, QIOn_oe;

    am2904 u (.CP(CP), .I(I), .CEu_n(CEu_n), .CEM_n(CEM_n), .EZ_n(EZ_n), .EC_n(EC_n),
              .EN_n(EN_n), .EOVR_n(EOVR_n), .IZ(IZ), .IC(IC), .IN(IN), .IOVR(IOVR), .CX(CX),
              .OEY_n(OEY_n), .OECT_n(OECT_n), .SE_n(SE_n), .Y_in(Y_in), .Y_out(Y_out),
              .Y_oe(Y_oe), .CT(CT), .CT_OE(CT_OE), .C0(C0),
              .SIO0_in(SIO0_in), .SIO0_out(SIO0_out), .SIO0_oe(SIO0_oe),
              .SIOn_in(SIOn_in), .SIOn_out(SIOn_out), .SIOn_oe(SIOn_oe),
              .QIO0_in(QIO0_in), .QIO0_out(QIO0_out), .QIO0_oe(QIO0_oe),
              .QIOn_in(QIOn_in), .QIOn_out(QIOn_out), .QIOn_oe(QIOn_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [12:0] s_i;
    reg [3:0]  s_y;
    reg        s[0:17];

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2904: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2904: cannot open files"); $finish; end
        u.u_usr.U = 0; u.u_msr.M = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                        s_i, s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7], s[8], s[9], s[10],
                        s[11], s[12], s[13], s_y, s[14], s[15], s[16], s[17]);
            if (n == 20) begin
                I = s_i; Y_in = s_y;
                {CEu_n, CEM_n, EZ_n, EC_n, EN_n, EOVR_n, IZ, IC, IN, IOVR, CX, OEY_n, OECT_n, SE_n}
                    = {s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7], s[8], s[9], s[10], s[11],
                       s[12], s[13]};
                {SIO0_in, SIOn_in, QIO0_in, QIOn_in} = {s[14], s[15], s[16], s[17]};
                #5;
                $fwrite(ft, "%h %h %h %h %h %h %h %h %h %h %h %h %h", Y_out, Y_oe, CT, CT_OE, C0,
                        SIO0_out, SIO0_oe, SIOn_out, SIOn_oe, QIO0_out, QIO0_oe, QIOn_out, QIOn_oe);
                CP = 1; #4;
                $fwrite(ft, " %h %h\n", u.u_usr.U, u.u_msr.M);
                CP = 0; #1;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2904: ran %0d cycles", cycles);
        $finish;
    end
endmodule
