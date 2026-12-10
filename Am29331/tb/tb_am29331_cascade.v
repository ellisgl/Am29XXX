`timescale 1ns/1ps
`default_nettype none
// Master/slave configuration: two Am29331s in parallel, the slave's outputs
// (all but ERROR) turned into inputs on the master's buses. FAULT flips the
// slave's test inputs to make the two disagree; the slave must then raise
// ERROR. Checked against tools/am29331_model.py ccheck.
//   +stim=<file>   I S T M D A Y CIN_n FC RST_n INTR INTEN HOLD OED FAULT (hex)
//   +trace=<file>  master Y Y_oe D D_oe INTA_n INTA_oe AFULL AF_oe EQUAL EQ_oe ERROR,
//                  slave ERROR
module tb_am29331_cascade;
    reg         CP = 0, RST_n = 1, CIN_n = 0, FC = 0, INTR = 0, INTEN = 0, HOLD = 0, OED = 0;
    reg  [5:0]  I = 0;
    reg  [3:0]  S = 0;
    reg  [11:0] T = 0, FAULT = 0;
    reg  [15:0] M = 0, A = 0, Dx = 0, Yx = 0;
    wire [15:0] m_d, m_y, s_d, s_y;
    wire        m_doe, m_yoe, m_inta, m_intaoe, m_af, m_afoe, m_eq, m_eqoe, m_err;
    wire        s_doe, s_yoe, s_inta, s_intaoe, s_af, s_afoe, s_eq, s_eqoe, s_err;
    // The buses: driven by the master (the slave never drives), else by
    // other devices (pull-ups for INTA, LOW otherwise).
    wire [15:0] D_bus = m_doe ? m_d : Dx;
    wire [15:0] Y_bus = m_yoe ? m_y : Yx;
    wire        INTA_bus = m_intaoe ? m_inta : 1'b1;
    wire        AF_bus = m_afoe ? m_af : 1'b0;
    wire        EQ_bus = m_eqoe ? m_eq : 1'b0;

    am29331 u_m (.CP(CP), .RST_n(RST_n), .I(I), .S(S), .T(T), .M(M), .A(A),
                 .D_in(D_bus), .D_out(m_d), .D_oe(m_doe), .Y_in(Y_bus), .Y_out(m_y), .Y_oe(m_yoe),
                 .CIN_n(CIN_n), .FC(FC), .INTR(INTR), .INTEN(INTEN),
                 .INTA_n_in(INTA_bus), .INTA_n_out(m_inta), .INTA_n_oe(m_intaoe),
                 .HOLD(HOLD), .OED(OED), .SLAVE(1'b0),
                 .AFULL_in(AF_bus), .AFULL_out(m_af), .AFULL_oe(m_afoe),
                 .EQUAL_in(EQ_bus), .EQUAL_out(m_eq), .EQUAL_oe(m_eqoe), .ERROR(m_err));
    am29331 u_s (.CP(CP), .RST_n(RST_n), .I(I), .S(S), .T(T ^ FAULT), .M(M), .A(A),
                 .D_in(D_bus), .D_out(s_d), .D_oe(s_doe), .Y_in(Y_bus), .Y_out(s_y), .Y_oe(s_yoe),
                 .CIN_n(CIN_n), .FC(FC), .INTR(INTR), .INTEN(INTEN),
                 .INTA_n_in(INTA_bus), .INTA_n_out(s_inta), .INTA_n_oe(s_intaoe),
                 .HOLD(HOLD), .OED(OED), .SLAVE(1'b1),
                 .AFULL_in(AF_bus), .AFULL_out(s_af), .AFULL_oe(s_afoe),
                 .EQUAL_in(EQ_bus), .EQUAL_out(s_eq), .EQUAL_oe(s_eqoe), .ERROR(s_err));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [31:0] f [0:14];

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29331_cascade: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29331_cascade: cannot open files"); $finish; end
        u_m.u_ar.AR = 0; u_m.u_irar.Q = 0; u_m.u_counter.C = 0; u_m.u_sp.SP = 0;
        u_m.u_comp_reg.R = 0; u_m.u_comp_reg.ENABLED = 0; u_m.u_int.INT_PUSH = 0;
        u_s.u_ar.AR = 0; u_s.u_irar.Q = 0; u_s.u_counter.C = 0; u_s.u_sp.SP = 0;
        u_s.u_comp_reg.R = 0; u_s.u_comp_reg.ENABLED = 0; u_s.u_int.INT_PUSH = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                        f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], f[8], f[9],
                        f[10], f[11], f[12], f[13], f[14]);
            if (n == 15) begin
                I = f[0]; S = f[1]; T = f[2]; M = f[3]; Dx = f[4]; A = f[5]; Yx = f[6];
                CIN_n = f[7]; FC = f[8]; RST_n = f[9]; INTR = f[10]; INTEN = f[11]; HOLD = f[12];
                OED = f[13]; FAULT = f[14];
                #5;
                if (s_yoe || s_doe || s_intaoe || s_afoe || s_eqoe)
                    $display("FAIL tb_am29331_cascade: the slave drives a pin at line %0d", cycles + 1);
                $fwrite(ft, "%h %h %h %h %h %h %h %h %h %h %h %h\n", m_y, m_yoe, m_d, m_doe,
                        m_inta, m_intaoe, m_af, m_afoe, m_eq, m_eqoe, m_err, s_err);
                CP = 1; #5; CP = 0;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29331_cascade: ran %0d cycles", cycles);
        $finish;
    end
endmodule
