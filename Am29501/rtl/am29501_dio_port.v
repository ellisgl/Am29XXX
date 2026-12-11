`default_nettype none
// Am29501 data I/O port (DIO) output select (Table 1): A2, A3, B2 or B3
// by I3-I2, enabled while I0 is LOW.
module am29501_dio_port (
    input  wire [1:0] SEL,
    input  wire       OE_n,
    input  wire [7:0] A2, A3, B2, B3,
    output reg  [7:0] DIO_out,
    output wire       DIO_oe
);
    always @* case (SEL)
        2'd0: DIO_out = A2;
        2'd1: DIO_out = A3;
        2'd2: DIO_out = B2;
        default: DIO_out = B3;
    endcase
    assign DIO_oe = !OE_n;
endmodule
