`default_nettype none
// Am29112 counter and its cascade lines. Normal mode: the LSS holds the
// lower counter and the MSS the upper. Extended mode: one 16-bit counter,
// the MSS decrementing on the LSS borrow (CIO). CZIO, driven by the MSS,
// carries the zero status of the counter the instruction tests.
module am29112_counter (
    input  wire       CP,
    input  wire       LSS,
    input  wire       EXT,
    input  wire       RUN,
    input  wire       SEL_UP,
    input  wire       DEC_REQ,
    input  wire       LD_LO,
    input  wire       LD_UP,
    input  wire       LD_TOS,
    input  wire [7:0] D,
    input  wire [7:0] TOS,
    input  wire       CIO_in,
    input  wire       CZIO_in,
    output reg  [7:0] CNT,
    output wire       ZERO_SEL,
    output wire       CIO_out,
    output wire       CZIO_out
);
    wire my_zero  = (CNT == 8'h00);
    assign ZERO_SEL = LSS ? (EXT ? CZIO_in : (SEL_UP ? CZIO_in : my_zero))
                          : (EXT ? (my_zero & CIO_in) : (SEL_UP ? my_zero : CIO_in));
    wire own_lo   = LSS | EXT;
    wire own_up   = ~LSS | EXT;
    wire dec_mine = EXT ? (LSS | CIO_in) : (SEL_UP ? ~LSS : LSS);
    wire do_dec   = RUN & DEC_REQ & ~ZERO_SEL & dec_mine;
    wire do_ld    = RUN & ((LD_LO & own_lo) | (LD_UP & own_up));

    assign CIO_out  = my_zero;
    assign CZIO_out = ZERO_SEL;

    always @(posedge CP)
        if (do_ld)       CNT <= LD_TOS ? TOS : D;
        else if (do_dec) CNT <= CNT - 8'h01;
endmodule
