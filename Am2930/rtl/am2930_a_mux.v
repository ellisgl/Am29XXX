`default_nettype none
// Am2930 A multiplexer: zero, PC, R or the top of stack S.
module am2930_a_mux (
    input  wire [1:0] A_SRC,
    input  wire [3:0] PC,
    input  wire [3:0] R,
    input  wire [3:0] S,
    output reg  [3:0] A
);
    always @* begin
        case (A_SRC)
            2'd0:    A = 4'h0;
            2'd1:    A = PC;
            2'd2:    A = R;
            default: A = S;
        endcase
    end
endmodule
