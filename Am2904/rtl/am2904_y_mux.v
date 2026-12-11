`default_nettype none
// Am2904 Y output multiplexer, Table 3. For I5-0 = 00 the Y pins are an input
// (the MSR loads from them) whatever OEY is.
module am2904_y_mux (
    input  wire [5:0] I,
    input  wire       OEY_n,
    input  wire [3:0] U, M, ST,
    output wire [3:0] Y,
    output wire       Y_oe
);
    assign Y    = !I[5] ? U : !I[4] ? M : ST;
    assign Y_oe = !OEY_n && I != 6'o00;
endmodule
