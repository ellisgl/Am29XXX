`default_nettype none
// Am29116 16-bit bipolar microprocessor: top level.
//
// The two bidirectional buses are split into separate in and out ports,
// because tristate pins belong at the FPGA pad level. A board wrapper drives
// the pins from them:
//   Y pins: driven with Yout while OEy_n is LOW, otherwise read into Yin.
//   T pins: driven with Tout while OEt is HIGH, otherwise read into Tin.
//
// The processor is rtl/am29116_core.v (shared with the Am29117); this level
// adds the data latch on the Y bus (rtl/am29116_dle.v).
module am29116 (
    input  wire [15:0] I,
    input  wire        IEN_n,
    input  wire        SRE_n,
    input  wire        DLE,
    input  wire        OEy_n,
    input  wire        OEt,
    input  wire        CP,
    input  wire [3:0]  Tin,
    input  wire [15:0] Yin,
    output wire [3:0]  Tout,
    output wire [15:0] Yout,
    output wire        CT
);
    wire [15:0] d_q;

    am29116_core u_core (.I(I), .IEN_n(IEN_n), .SRE_n(SRE_n), .OEt(OEt), .CP(CP),
                         .Tin(Tin), .DLATCH(d_q), .Tout(Tout), .YBUS(Yout), .CT(CT));

    // While the chip drives the Y pins, the data latch captures the chip's own
    // output rather than reading the pins back (see rtl/am29116_dle.v).
    am29116_dle u_dle (.CP(CP), .DLE(DLE), .D(Yin), .OWN(!OEy_n), .D_OWN(Yout), .Q(d_q));
endmodule
