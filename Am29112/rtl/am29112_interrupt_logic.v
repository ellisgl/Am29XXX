`default_nettype none
// Am29112 interrupt logic: the interrupt disable flip-flop, the maskable
// acknowledge (MINTA) with the CR(2) postdelay, the vector cycle, the
// return-address push and the unmaskable request.
module am29112_interrupt_logic (
    input  wire       CP,
    input  wire       RST,
    input  wire       RUN,
    input  wire       MINTR_n,
    input  wire       UINTR_n,
    input  wire       INTD,
    input  wire       CR0,          // inhibit the acknowledge when the stack is nearly full
    input  wire       CR2,          // 1 = no postdelay
    input  wire [5:0] SP,
    input  wire       EN_INT,
    input  wire       DIS_INT,
    input  wire       INT_RESET,    // JZ
    output wire       MINTA_n,
    output wire       VEC,          // the cycle that takes the vector from Y
    output wire       UINT,         // unmaskable interrupt cycle
    output wire       IRESET,
    output reg        PUSH_PEND     // push INTRTN this cycle
);
    reg idf, mack, mack_d, uint_r;

    // CR(2) = 1: no postdelay, the vector is taken in the MINTA cycle.
    assign VEC    = CR2 ? mack : mack_d;
    assign UINT   = uint_r & ~VEC & ~RST;
    assign IRESET = RUN & INT_RESET;
    assign MINTA_n = ~mack;

    wire       idf_next = UINT ? 1'b1 : (RUN & EN_INT) ? 1'b0 : (RUN & DIS_INT) ? 1'b1 : idf;
    wire [6:0] space    = 7'd33 - {1'b0, SP};

    always @(posedge CP) begin
        if (RST) begin
            idf <= 1'b1; mack <= 1'b0; mack_d <= 1'b0; PUSH_PEND <= 1'b0; uint_r <= 1'b0;
        end else begin
            idf       <= idf_next;
            mack      <= ~MINTR_n & ~INTD & ~idf_next & ~IRESET
                         & (~CR0 | (space >= 7'd5));
            mack_d    <= mack & ~IRESET;
            PUSH_PEND <= VEC & ~IRESET;
            uint_r    <= ~IRESET & (~UINTR_n | (uint_r & VEC));
        end
    end
endmodule
