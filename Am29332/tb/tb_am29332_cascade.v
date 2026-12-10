`timescale 1ns/1ps
`default_nettype none
// Master/slave pair (data book "Master/Slave Mode"): both chips get the same
// inputs except FAULT, which flips bits of the slave's DA. The master drives
// Y, PY, the flags and PERR; the slave (SLAVE HIGH) reads them back and
// reports any difference on MSERR.
//   +stim=<file>   I DA DB PA PB P W BOROW MCIN MLINK MM RS HOLD OEY_n FAULT (hex)
//   +trace=<file>  Y Y_oe PY FLAGS FLAGS_oe PERR PERR_oe MSERR SLAVE_MSERR
module tb_am29332_cascade;
    reg         CP = 0, BOROW = 0, MCIN = 0, MLINK = 0, MM = 0, RS = 0, HOLD = 0, OEY_n = 0;
    reg  [8:0]  I = 0;
    reg  [31:0] DA = 0, DB = 0, FAULT = 0;
    reg  [3:0]  PA = 0, PB = 0;
    reg  [5:0]  P = 0;
    reg  [4:0]  W = 0;
    wire [31:0] mY, sY;
    wire [3:0]  mPY, sPY;
    wire [4:0]  mFL, sFL;
    wire        mY_oe, sY_oe, mFL_oe, sFL_oe, mPE, sPE, mPE_oe, sPE_oe, mERR, sERR;
    wire [31:0] Y_bus  = mY_oe ? mY : 32'd0;
    wire [3:0]  PY_bus = mY_oe ? mPY : 4'd0;
    wire [4:0]  FL_bus = mFL_oe ? mFL : 5'd0;
    wire        PE_bus = mPE_oe ? mPE : 1'b0;

    am29332 um (.CP(CP), .I(I), .DA(DA), .DB(DB), .PA(PA), .PB(PB), .P(P), .W(W), .BOROW(BOROW),
                .MCIN(MCIN), .MLINK(MLINK), .MM(MM), .RS(RS), .HOLD(HOLD), .OEY_n(OEY_n), .SLAVE(1'b0),
                .Y_out(mY), .Y_in(Y_bus), .Y_oe(mY_oe), .PY_out(mPY), .PY_in(PY_bus),
                .FLAGS_out(mFL), .FLAGS_in(FL_bus), .FLAGS_oe(mFL_oe),
                .PERR_out(mPE), .PERR_in(PE_bus), .PERR_oe(mPE_oe), .MSERR(mERR));
    am29332 us (.CP(CP), .I(I), .DA(DA ^ FAULT), .DB(DB), .PA(PA), .PB(PB), .P(P), .W(W), .BOROW(BOROW),
                .MCIN(MCIN), .MLINK(MLINK), .MM(MM), .RS(RS), .HOLD(HOLD), .OEY_n(OEY_n), .SLAVE(1'b1),
                .Y_out(sY), .Y_in(Y_bus), .Y_oe(sY_oe), .PY_out(sPY), .PY_in(PY_bus),
                .FLAGS_out(sFL), .FLAGS_in(FL_bus), .FLAGS_oe(sFL_oe),
                .PERR_out(sPE), .PERR_in(PE_bus), .PERR_oe(sPE_oe), .MSERR(sERR));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [31:0] f [0:14];

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29332_cascade: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29332_cascade: cannot open files"); $finish; end
        um.u_st.ST = 0; um.u_q.Q = 0; us.u_st.ST = 0; us.u_q.Q = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                        f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], f[8], f[9],
                        f[10], f[11], f[12], f[13], f[14]);
            if (n == 15) begin
                I = f[0]; DA = f[1]; DB = f[2]; PA = f[3]; PB = f[4]; P = f[5]; W = f[6];
                BOROW = f[7]; MCIN = f[8]; MLINK = f[9]; MM = f[10]; RS = f[11]; HOLD = f[12];
                OEY_n = f[13]; FAULT = f[14];
                #5;
                $fwrite(ft, "%h %h %h %h %h %h %h %h %h\n", mY, mY_oe, mPY, mFL, mFL_oe,
                        mPE, mPE_oe, mERR, sERR);
                CP = 1; #5; CP = 0;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29332_cascade: ran %0d cycles", cycles);
        $finish;
    end
endmodule
