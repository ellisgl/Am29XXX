`default_nettype none
// Am29203 Q shifter: the next Q register value (hold, Q/2, 2Q or F) and the
// QIO0/QIO3 shift pins.
module am29203_q_shifter (
    input  wire [1:0] QOP,         // 0 hold, 1 Q/2, 2 2Q, 3 F -> Q
    input  wire       QIO0_DRIVE,  // special 1 with I4 HIGH: Q held, Q0 still out
    input  wire [3:0] F,
    input  wire [3:0] Q,
    input  wire       QIO0_in,
    input  wire       QIO3_in,
    output reg  [3:0] QNEXT,
    output wire       QIO0_out,
    output wire       QIO0_oe,
    output wire       QIO3_out,
    output wire       QIO3_oe
);
    always @* begin
        case (QOP)
            2'd1:    QNEXT = {QIO3_in, Q[3:1]};
            2'd2:    QNEXT = {Q[2:0], QIO0_in};
            2'd3:    QNEXT = F;
            default: QNEXT = Q;
        endcase
    end
    assign QIO0_out = Q[0];
    assign QIO3_out = Q[3];
    assign QIO0_oe  = (QOP == 2'd1) || QIO0_DRIVE;
    assign QIO3_oe  = (QOP == 2'd2);
endmodule
