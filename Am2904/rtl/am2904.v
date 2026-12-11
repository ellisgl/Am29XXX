`default_nettype none
// Am2904 status and shift control unit.
//
// Status vectors are 4 bits {OVR, N, C, Z}: bit 0 = Z, 1 = C, 2 = N, 3 = OVR
// (Y[0] = YZ, Y[1] = YC, Y[2] = YN, Y[3] = YOVR). Bidirectional pins are split
// into _in / _out / _oe: a pin is driven with *_out while *_oe is HIGH,
// otherwise the chip reads *_in. CT is always the selected test; CT_OE is
// its enable. The uSR and MSR load on the rising edge of CP; the rest is
// combinational. The submodules are the blocks of the datasheet block diagram.
module am2904 (
    input  wire        CP,
    input  wire [12:0] I,
    input  wire        CEu_n,
    input  wire        CEM_n,
    input  wire        EZ_n, EC_n, EN_n, EOVR_n,
    input  wire        IZ, IC, IN, IOVR,
    input  wire        CX,
    input  wire        OEY_n,
    input  wire        OECT_n,
    input  wire        SE_n,
    input  wire [3:0]  Y_in,
    output wire [3:0]  Y_out,
    output wire        Y_oe,
    output wire        CT,
    output wire        CT_OE,
    output wire        C0,
    input  wire        SIO0_in,
    output wire        SIO0_out,
    output wire        SIO0_oe,
    input  wire        SIOn_in,
    output wire        SIOn_out,
    output wire        SIOn_oe,
    input  wire        QIO0_in,
    output wire        QIO0_out,
    output wire        QIO0_oe,
    input  wire        QIOn_in,
    output wire        QIOn_out,
    output wire        QIOn_oe
);
    wire [3:0] st = {IOVR, IN, IC, IZ};
    wire [3:0] u, m;
    wire       sh_load, sh_mc;

    am2904_micro_sr u_usr (.CP(CP), .CEu_n(CEu_n), .I(I[5:0]), .ST(st), .M(m), .U(u));

    am2904_machine_sr u_msr (.CP(CP), .CEM_n(CEM_n), .E_n({EOVR_n, EN_n, EC_n, EZ_n}),
                             .I(I[5:0]), .ST(st), .U(u), .Y(Y_in),
                             .SH_LOAD(sh_load), .SH_MC(sh_mc), .M(m));

    am2904_cc_mux u_cc (.I(I[5:0]), .U(u), .M(m), .ST(st), .CT(CT));
    assign CT_OE = !OECT_n;

    am2904_shift_mux u_sh (.I(I[10:6]), .SE_n(SE_n), .MC(m[1]), .MN(m[2]), .IC(IC), .IN(IN),
                           .IOVR(IOVR), .SIO0_in(SIO0_in), .SIOn_in(SIOn_in),
                           .QIO0_in(QIO0_in), .QIOn_in(QIOn_in),
                           .SIO0_out(SIO0_out), .SIOn_out(SIOn_out),
                           .QIO0_out(QIO0_out), .QIOn_out(QIOn_out),
                           .SIO0_oe(SIO0_oe), .SIOn_oe(SIOn_oe),
                           .QIO0_oe(QIO0_oe), .QIOn_oe(QIOn_oe),
                           .MC_load(sh_load), .MC_d(sh_mc));

    am2904_carry_mux u_cin (.SEL(I[12:11]), .I5(I[5]), .I3(I[3]), .I2(I[2]), .I1(I[1]), .CX(CX), .UC(u[1]), .MC(m[1]), .C0(C0));

    am2904_y_mux u_y (.I(I[5:0]), .OEY_n(OEY_n), .U(u), .M(m), .ST(st), .Y(Y_out), .Y_oe(Y_oe));
endmodule
