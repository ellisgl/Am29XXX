// Am29C327 testbench: one stimulus line per CLK cycle (fields as in
// tools/am29327_model.py). CLK HIGH: controls and R1/S1; CLK falls; R2/S2;
// the pins are sampled with CLK LOW; CLK rises.
`timescale 1ns / 1ps
module tb_am29327;
    reg         CLK = 1'b1;
    reg  [31:0] R = 0, S = 0;
    reg         SDR = 0, SDS = 0, ENR_n = 1, ENS_n = 1, ENF_n = 1, ENRF_n = 1, ENI_n = 1;
    reg  [3:0]  PSEL = 0, QSEL = 0, TSEL = 0;
    reg  [2:0]  RM = 0, RFSEL = 0;
    reg  [13:0] I = 0;
    reg         SDF = 0, FSEL = 0, OEF_n = 1, OES_n = 1, SLAVE = 1;
    reg  [31:0] F_in = 0;
    reg  [6:0]  FL_in = 0;
    wire [31:0] F_out;
    wire [6:0]  FL_out;
    wire        F_oe, FL_oe, MSERR;

    am29327 dut (.CLK(CLK), .R(R), .S(S), .SDR(SDR), .SDS(SDS), .ENR_n(ENR_n), .ENS_n(ENS_n), .ENF_n(ENF_n),
                 .ENRF_n(ENRF_n), .ENI_n(ENI_n), .PSEL(PSEL), .QSEL(QSEL), .TSEL(TSEL), .RM(RM), .I(I), .SDF(SDF),
                 .RFSEL(RFSEL), .FSEL(FSEL), .OEF_n(OEF_n), .OES_n(OES_n), .SLAVE(SLAVE),
                 .F_out(F_out), .F_oe(F_oe), .F_in(F_in), .FL_out(FL_out), .FL_oe(FL_oe), .FL_in(FL_in),
                 .MSERR(MSERR));

    reg [31:0] eni, psel, qsel, tsel, rm, ii, sdf, enr, ens, enf, enrf, rfsel, fsel, oef, oes, slave,
               sdr, sds, force_, fx, flx, r1, s1, r2, s2;
    integer fs, ft, n;
    reg [1023:0] stim, trace;
    initial begin
        if (!$value$plusargs("stim=%s", stim)) stim = "build/stim.txt";
        if (!$value$plusargs("trace=%s", trace)) trace = "build/trace.txt";
        fs = $fopen(stim, "r");
        ft = $fopen(trace, "w");
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                        eni, psel, qsel, tsel, rm, ii, sdf, enr, ens, enf, enrf, rfsel, fsel, oef, oes, slave,
                        sdr, sds, force_, fx, flx, r1, s1, r2, s2);
            if (n == 25) begin
                ENI_n = eni[0];  PSEL = psel[3:0];  QSEL = qsel[3:0];  TSEL = tsel[3:0];  RM = rm[2:0];
                I = ii[13:0];  SDF = sdf[0];  ENR_n = enr[0];  ENS_n = ens[0];  ENF_n = enf[0];
                ENRF_n = enrf[0];  RFSEL = rfsel[2:0];  FSEL = fsel[0];  OEF_n = oef[0];  OES_n = oes[0];
                SLAVE = slave[0];  SDR = sdr[0];  SDS = sds[0];  R = r1;  S = s1;
                #10 CLK = 1'b0;
                #5  R = r2;  S = s2;
                #5  F_in  = force_[0] ? fx : (F_oe ? F_out : 32'd0);
                    FL_in = force_[1] ? flx[6:0] : (FL_oe ? FL_out : 7'd0);
                #5  $fwrite(ft, "%h %h %h %h %h\n", F_out, F_oe, FL_out, FL_oe, MSERR);
                #5  CLK = 1'b1;
                #5;
            end
        end
        $fclose(ft);
        $finish;
    end
endmodule
