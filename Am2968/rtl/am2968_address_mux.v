`default_nettype none
// Am2968 address multiplexer (Address Output Function Table): the row counter
// (MC 00, or MC 01 with MSEL LOW), the column counter (MC 01, MSEL HIGH), the
// row or column latch by MSEL (MC 10 with CS LOW) or zero (MC 11, or MC 10
// with CS HIGH).
module am2968_address_mux (
    input  wire       CS_n,
    input  wire [1:0] MC,
    input  wire       MSEL,
    input  wire [8:0] ROW_L,
    input  wire [8:0] COL_L,
    input  wire [8:0] ROW_C,
    input  wire [8:0] COL_C,
    output reg  [8:0] Q
);
    always @*
        case (MC)
            2'b00: Q = ROW_C;
            2'b01: Q = MSEL ? COL_C : ROW_C;
            2'b10: Q = CS_n ? 9'd0 : MSEL ? COL_L : ROW_L;
            default: Q = 9'd0;
        endcase
endmodule
