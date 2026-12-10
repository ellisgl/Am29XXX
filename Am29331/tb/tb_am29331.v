`timescale 1ns/1ps
`default_nettype none
// One Am29331 against tools/am29331_model.py, one clock per line. The pins
// are modelled here: a pin carries the chip's value while the chip drives
// it, else the value another device puts there; FORCE puts that value on a
// driven pin (contention). Outputs are sampled before the edge, the
// internal state (AR, counter, SP, TOS) after it.
//   +stim=<file>   I S T M D A Y CIN_n FC RST_n INTR INTEN HOLD OED SLAVE FORCE
//                  INTA_x AF_x EQ_x (hex)
//   +trace=<file>  Y Y_oe D D_oe INTA_n INTA_oe AFULL AF_oe EQUAL EQ_oe ERROR AR C SP TOS
module tb_am29331;
    reg         CP = 0, RST_n = 1, CIN_n = 0, FC = 0, INTR = 0, INTEN = 0, HOLD = 0, OED = 0, SLAVE = 0;
    reg  [5:0]  I = 0;
    reg  [3:0]  S = 0;
    reg  [11:0] T = 0;
    reg  [15:0] M = 0, A = 0, Dx = 0, Yx = 0;
    reg  [4:0]  FORCE = 0;
    reg         INTAx = 1, AFx = 0, EQx = 0;
    wire [15:0] D_out, Y_out;
    wire        D_oe, Y_oe, INTA_out, INTA_oe, AF_out, AF_oe, EQ_out, EQ_oe, ERROR;
    wire [15:0] D_pin = (D_oe && !FORCE[1]) ? D_out : Dx;
    wire [15:0] Y_pin = (Y_oe && !FORCE[0]) ? Y_out : Yx;
    wire        INTA_pin = (INTA_oe && !FORCE[2]) ? INTA_out : INTAx;
    wire        AF_pin = (AF_oe && !FORCE[3]) ? AF_out : AFx;
    wire        EQ_pin = (EQ_oe && !FORCE[4]) ? EQ_out : EQx;

    am29331 u (.CP(CP), .RST_n(RST_n), .I(I), .S(S), .T(T), .M(M), .A(A),
               .D_in(D_pin), .D_out(D_out), .D_oe(D_oe), .Y_in(Y_pin), .Y_out(Y_out), .Y_oe(Y_oe),
               .CIN_n(CIN_n), .FC(FC), .INTR(INTR), .INTEN(INTEN),
               .INTA_n_in(INTA_pin), .INTA_n_out(INTA_out), .INTA_n_oe(INTA_oe),
               .HOLD(HOLD), .OED(OED), .SLAVE(SLAVE),
               .AFULL_in(AF_pin), .AFULL_out(AF_out), .AFULL_oe(AF_oe),
               .EQUAL_in(EQ_pin), .EQUAL_out(EQ_out), .EQUAL_oe(EQ_oe), .ERROR(ERROR));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [31:0] f [0:18];

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29331: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29331: cannot open files"); $finish; end
        // The model starts from zero state with an empty stack.
        u.u_ar.AR = 0; u.u_irar.Q = 0; u.u_counter.C = 0; u.u_sp.SP = 0;
        u.u_comp_reg.R = 0; u.u_comp_reg.ENABLED = 0; u.u_int.INT_PUSH = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                        f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], f[8], f[9],
                        f[10], f[11], f[12], f[13], f[14], f[15], f[16], f[17], f[18]);
            if (n == 19) begin
                I = f[0]; S = f[1]; T = f[2]; M = f[3]; Dx = f[4]; A = f[5]; Yx = f[6];
                CIN_n = f[7]; FC = f[8]; RST_n = f[9]; INTR = f[10]; INTEN = f[11]; HOLD = f[12];
                OED = f[13]; SLAVE = f[14]; FORCE = f[15]; INTAx = f[16]; AFx = f[17]; EQx = f[18];
                #5;
                $fwrite(ft, "%h %h %h %h %h %h %h %h %h %h %h ", Y_out, Y_oe, D_out, D_oe,
                        INTA_out, INTA_oe, AF_out, AF_oe, EQ_out, EQ_oe, ERROR);
                CP = 1; #1;
                $fwrite(ft, "%h %h %h %h\n", u.ar, u.cnt, u.sp, u.tos);
                #4; CP = 0;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29331: ran %0d cycles", cycles);
        $finish;
    end
endmodule
