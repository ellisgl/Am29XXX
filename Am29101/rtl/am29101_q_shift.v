`default_nettype none
// Am29C101 Q shift: the next Q register value. F (QREG), Q/2 (down, the MSB
// from Q15), 2Q (up, the LSB from Q0), or Q unchanged. Also drives the Q
// shift pins: Q0 carries Q0 on a down shift, Q15 carries Q15 on an up shift.
module am29101_q_shift (
    input  wire [15:0] F,
    input  wire [15:0] Q,
    input  wire        Q_LOAD_F,
    input  wire        Q_SHIFT,
    input  wire        SHIFT_DN,
    input  wire        SHIFT_UP,
    input  wire        Q0_in,
    input  wire        Q15_in,
    output wire [15:0] QNEXT,
    output wire        Q0_out,
    output wire        Q0_oe,
    output wire        Q15_out,
    output wire        Q15_oe
);
    assign QNEXT = Q_LOAD_F             ? F :
                   Q_SHIFT && SHIFT_DN  ? {Q15_in, Q[15:1]} :
                   Q_SHIFT && SHIFT_UP  ? {Q[14:0], Q0_in} : Q;
    assign Q0_out  = Q[0];
    assign Q0_oe   = SHIFT_DN;
    assign Q15_out = Q[15];
    assign Q15_oe  = SHIFT_UP;
endmodule
