`default_nettype none
// Counter mux: hold, D, A, TOS (pop) or C - 1.
module am29331_counter_mux (
    input  wire [2:0]  CSEL,
    input  wire [15:0] C,
    input  wire [15:0] D,
    input  wire [15:0] A,
    input  wire [15:0] TOS,
    output reg  [15:0] CN
);
    always @* begin
        case (CSEL)
            3'd1: CN = D;
            3'd2: CN = A;
            3'd3: CN = TOS;
            3'd4: CN = C - 16'd1;
            default: CN = C;
        endcase
    end
endmodule
