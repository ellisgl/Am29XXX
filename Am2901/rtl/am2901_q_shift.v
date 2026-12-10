`default_nettype none
// Am2901 Q shift: the next Q register value. F (QREG), Q/2 (down, the MSB
// from Q3), 2Q (up, the LSB from Q0), or Q unchanged. Also drives the Q
// shift pins: Q0 carries Q0 on a down shift, Q3 carries Q3 on an up shift.
module am2901_q_shift (
    input  wire [3:0] F,
    input  wire [3:0] Q,
    input  wire        Q_LOAD_F,
    input  wire        Q_SHIFT,
    input  wire        SHIFT_DN,
    input  wire        SHIFT_UP,
    input  wire        Q0_in,
    input  wire        Q3_in,
    output wire [3:0] QNEXT,
    output wire        Q0_out,
    output wire        Q0_oe,
    output wire        Q3_out,
    output wire        Q3_oe
);
    assign QNEXT = Q_LOAD_F             ? F :
                   Q_SHIFT && SHIFT_DN  ? {Q3_in, Q[3:1]} :
                   Q_SHIFT && SHIFT_UP  ? {Q[2:0], Q0_in} : Q;
    assign Q0_out  = Q[0];
    assign Q0_oe   = SHIFT_DN;
    assign Q3_out = Q[3];
    assign Q3_oe  = SHIFT_UP;
endmodule
