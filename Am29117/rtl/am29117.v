`default_nettype none
// Am29117 16-bit bipolar microprocessor (AMD preliminary datasheet,
// docs/Am29117_datasheet.pdf).
//
// "Architecture and instruction set are identical to the Am29116's except for
// the I/O bus structure": data comes in on its own D port, through the data
// latch, and the Y port is output only. So this is the Am29116 core
// (../Am29116/rtl/am29116_core.v, every other block of Figure 1) plus the
// D-port data latch (am29117_dle.v).
//
// Three-state pins are split into plain ports:
//   Yout   the internal Y bus; drive the Y pins while Y_oe (= !OEy_n) is HIGH.
//   T      driven with Tout while OEt is HIGH, otherwise read into Tin.
module am29117 (
    input  wire [15:0] I,
    input  wire        IEN_n,
    input  wire        SRE_n,
    input  wire        DLE,
    input  wire        OEy_n,
    input  wire        OEt,
    input  wire        CP,
    input  wire [15:0] D,
    input  wire [3:0]  Tin,
    output wire [3:0]  Tout,
    output wire [15:0] Yout,
    output wire        Y_oe,
    output wire        CT
);
    wire [15:0] d_q;

    am29117_dle u_dle (.CP(CP), .DLE(DLE), .D(D), .Q(d_q));

    am29116_core u_core (.I(I), .IEN_n(IEN_n), .SRE_n(SRE_n), .OEt(OEt), .CP(CP),
                         .Tin(Tin), .DLATCH(d_q), .Tout(Tout), .YBUS(Yout), .CT(CT));

    assign Y_oe = ~OEy_n;
endmodule
