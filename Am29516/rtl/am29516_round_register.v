`default_nettype none
// Am29516 / Am29517 round control register: RND is entered whenever either
// input register is clocked. On the Am29516 the X and Y registers have their
// own clocks, so this is a flip-flop on each of two clocks (two flip-flops
// and a "last loaded" pick); the Am29517 ties both to CLK.
module am29516_round_register (
    input  wire CLKX,
    input  wire ENX,
    input  wire CLKY,
    input  wire ENY,
    input  wire RND,
    output wire Q
);
    reg qx, qy, tx, ty;             // tx == ty: Y was loaded last
    always @(posedge CLKX) if (ENX) begin qx <= RND; tx <= !ty; end
    always @(posedge CLKY) if (ENY) begin qy <= RND; ty <= tx; end
    assign Q = (tx == ty) ? qy : qx;
endmodule
