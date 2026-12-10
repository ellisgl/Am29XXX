`default_nettype none
// Am2911A four-bit microprogram sequencer slice (AMD 1985 Bipolar
// Microprocessor Logic and Interface databook, Am2909A/Am2911A, pp. 5-93..5-108;
// docs/Am2909A-2911A_1985-databook.pdf).
//
// "The Am2911A is an identical circuit to the Am2909A, except the four OR
// inputs are removed and the D and R inputs are tied together." So this is
// the Am2909 replica wired that way; build it with ../Am2909/rtl/am2909.v.
module am2911 (
    input  wire       CP,
    input  wire [1:0] S,       // {S1, S0}: 0 uPC, 1 AR, 2 STK0, 3 D
    input  wire       FE_n,    // file enable
    input  wire       PUP,     // HIGH push, LOW pop
    input  wire       RE_n,    // address register enable (loads from D)
    input  wire [3:0] D,       // direct input, also the address register input
    input  wire       ZERO_n,  // LOW forces Y to 0
    input  wire       OE_n,
    input  wire       CN,      // incrementer carry-in
    output wire [3:0] Y,
    output wire       Y_oe,
    output wire       CN4      // incrementer carry-out
);
    am2909 u_core (
        .CP(CP), .S(S), .FE_n(FE_n), .PUP(PUP), .RE_n(RE_n), .R(D), .D(D),
        .ORI(4'b0000), .ZERO_n(ZERO_n), .OE_n(OE_n), .CN(CN),
        .Y(Y), .Y_oe(Y_oe), .CN4(CN4)
    );
endmodule
