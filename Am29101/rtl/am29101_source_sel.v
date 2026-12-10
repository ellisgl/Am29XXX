`default_nettype none
// Am29C101 ALU data source selector (Table 1).
// R: A for codes 0-1, zero for 2-4, D for 5-7.
// S: Q for 0, 2, 6; B for 1, 3; A for 4, 5; zero for 7.
module am29101_source_sel (
    input  wire [2:0]  SRC,       // I2..I0
    input  wire [15:0] A,
    input  wire [15:0] B,
    input  wire [15:0] D,
    input  wire [15:0] Q,
    output wire [15:0] R,
    output reg  [15:0] S
);
    assign R = (SRC[2] & (SRC[1] | SRC[0])) ? D :
               (SRC[2] | SRC[1])            ? 16'h0 : A;
    always @* begin
        case (SRC)
            3'd1, 3'd3: S = B;
            3'd4, 3'd5: S = A;
            3'd7:       S = 16'h0;
            default:    S = Q;
        endcase
    end
endmodule
