`default_nettype none
// Am29540 programmable FFT address sequencer, 1985 data book. The bidirectional
// address port is split into A_in / A_out / A_oe. ODD is the ODD/EVEN
// (KNZ/KZ) pin. PSD_n is the PSD pin (LOW: pre-scrambled input data).
module am29540 (
    input  wire        CP,
    input  wire [3:0]  TL,
    input  wire        TSEL_n,
    input  wire        TSTRB_n,
    input  wire        RADIX4,
    input  wire        PSD_n,
    input  wire        DIT,
    input  wire        SEL_n,
    input  wire        STRB_n,
    input  wire [1:0]  I,
    input  wire [3:0]  AS,
    input  wire        OE_n,
    input  wire [15:0] A_in,
    output wire [15:0] A_out,
    output wire        A_oe,
    output wire        ODD,
    output wire        ITCOMP,
    output wire        FFTCOMP
);
    wire [3:0] tlq;
    wire [2:0] tyq;
    am29540_length_latch u_tl (.TSEL_n(TSEL_n), .TSTRB_n(TSTRB_n), .TL(TL), .Q(tlq));
    am29540_type_latch u_ty (.SEL_n(SEL_n), .STRB_n(STRB_n), .D({RADIX4, PSD_n, DIT}), .Q(tyq));
    am29540_core u_core (.CP(CP), .TLQ(tlq), .TYQ(tyq), .I(I), .AS(AS), .OE_n(OE_n), .A_in(A_in),
                         .A_out(A_out), .A_oe(A_oe), .ODD(ODD), .ITCOMP(ITCOMP),
                         .FFTCOMP(FFTCOMP));
endmodule
