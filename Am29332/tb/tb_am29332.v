`timescale 1ns/1ps
`default_nettype none
// One Am29332 against tools/am29332_model.py, one clock per line. The pins
// are modelled here: a pin carries the chip's value while the chip drives
// it, else the value another device puts there; FORCE puts that value on a
// driven pin (contention). Outputs are sampled before the edge, the status
// and Q registers after it.
//   +stim=<file>   I DA DB PA PB P W BOROW MCIN MLINK MM RS HOLD OEY_n SLAVE FORCE
//                  Y_x PY_x ST_x PERR_x (hex)
//   +trace=<file>  Y Y_oe PY FLAGS FLAGS_oe PERR PERR_oe MSERR STATUS Q
module tb_am29332;
    reg         CP = 0, BOROW = 0, MCIN = 0, MLINK = 0, MM = 0, RS = 0, HOLD = 0, OEY_n = 0, SLAVE = 0;
    reg  [8:0]  I = 0;
    reg  [31:0] DA = 0, DB = 0, Yx = 0;
    reg  [3:0]  PA = 0, PB = 0, PYx = 0, FORCE = 0;
    reg  [5:0]  P = 0;
    reg  [4:0]  W = 0, STx = 0;
    reg         PERRx = 0;
    wire [31:0] Y_out;
    wire [3:0]  PY_out;
    wire [4:0]  FL_out;
    wire        Y_oe, FL_oe, PERR_out, PERR_oe, MSERR;
    wire [31:0] Y_pin  = (Y_oe && !FORCE[0]) ? Y_out : Yx;
    wire [3:0]  PY_pin = (Y_oe && !FORCE[1]) ? PY_out : PYx;
    wire [4:0]  FL_pin = (FL_oe && !FORCE[2]) ? FL_out : STx;
    wire        PERR_pin = (PERR_oe && !FORCE[3]) ? PERR_out : PERRx;

    am29332 u (.CP(CP), .I(I), .DA(DA), .DB(DB), .PA(PA), .PB(PB), .P(P), .W(W), .BOROW(BOROW),
               .MCIN(MCIN), .MLINK(MLINK), .MM(MM), .RS(RS), .HOLD(HOLD), .OEY_n(OEY_n), .SLAVE(SLAVE),
               .Y_out(Y_out), .Y_in(Y_pin), .Y_oe(Y_oe), .PY_out(PY_out), .PY_in(PY_pin),
               .FLAGS_out(FL_out), .FLAGS_in(FL_pin), .FLAGS_oe(FL_oe),
               .PERR_out(PERR_out), .PERR_in(PERR_pin), .PERR_oe(PERR_oe), .MSERR(MSERR));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [31:0] f [0:19];

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29332: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29332: cannot open files"); $finish; end
        u.u_st.ST = 0; u.u_q.Q = 0;           // the model starts from zero
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                        f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], f[8], f[9],
                        f[10], f[11], f[12], f[13], f[14], f[15], f[16], f[17], f[18], f[19]);
            if (n == 20) begin
                I = f[0]; DA = f[1]; DB = f[2]; PA = f[3]; PB = f[4]; P = f[5]; W = f[6];
                BOROW = f[7]; MCIN = f[8]; MLINK = f[9]; MM = f[10]; RS = f[11]; HOLD = f[12];
                OEY_n = f[13]; SLAVE = f[14]; FORCE = f[15]; Yx = f[16]; PYx = f[17]; STx = f[18];
                PERRx = f[19];
                #5;
                $fwrite(ft, "%h %h %h %h %h %h %h %h ", Y_out, Y_oe, PY_out, FL_out, FL_oe,
                        PERR_out, PERR_oe, MSERR);
                CP = 1; #1;
                $fwrite(ft, "%h %h\n", u.st, u.q);
                #4; CP = 0;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29332: ran %0d cycles", cycles);
        $finish;
    end
endmodule
