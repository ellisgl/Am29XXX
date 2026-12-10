`default_nettype none
// Address mux: D, A, D:M, TOS or the incrementer; address 0 during reset.
module am29331_address_mux (
    input  wire [2:0]  YSEL,
    input  wire        RST,
    input  wire [15:0] INC,
    input  wire [15:0] D,
    input  wire [15:0] A,
    input  wire [15:0] DM,
    input  wire [15:0] TOS,
    output reg  [15:0] Y
);
    always @* begin
        if (RST) Y = 16'h0000;
        else case (YSEL)
            3'd1: Y = D;
            3'd2: Y = A;
            3'd3: Y = DM;
            3'd4: Y = TOS;
            default: Y = INC;
        endcase
    end
endmodule
