`default_nettype none
// Am29501 multiplier I/O port (MIO) output select (Table 2): a register, the
// ALU or the DIO port's data (DI) by I6-I4, enabled while I1 is LOW. S_MIO is
// the port as the S operand reads it: the pins, or what the chip drives,
// except the ALU (that loop reads the pins), so it never depends on the ALU.
module am29501_mio_port (
    input  wire [2:0] SEL,
    input  wire       OE_n,
    input  wire [7:0] A1, A2, A3, B1, B2, B3,
    input  wire [7:0] ALU,
    input  wire [7:0] DI,
    input  wire [7:0] MIO_in,
    output reg  [7:0] MIO_out,
    output reg  [7:0] S_MIO,
    output wire       MIO_oe
);
    always @* case (SEL)
        3'd0: MIO_out = A1;
        3'd1: MIO_out = A2;
        3'd2: MIO_out = A3;
        3'd3: MIO_out = B1;
        3'd4: MIO_out = B2;
        3'd5: MIO_out = B3;
        3'd6: MIO_out = ALU;
        default: MIO_out = DI;
    endcase
    always @* if (OE_n) S_MIO = MIO_in; else case (SEL)
        3'd0: S_MIO = A1;
        3'd1: S_MIO = A2;
        3'd2: S_MIO = A3;
        3'd3: S_MIO = B1;
        3'd4: S_MIO = B2;
        3'd5: S_MIO = B3;
        3'd6: S_MIO = MIO_in;
        default: S_MIO = DI;
    endcase
    assign MIO_oe = !OE_n;
endmodule
