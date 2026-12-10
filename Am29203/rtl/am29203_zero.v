`default_nettype none
// Am29203 zero detect and the Z pin (Table 5). Z is open collector: Z_out LOW
// pulls the line LOW. Normally it is the zero detect of the Y pins; some
// special functions use Z to pass a bit between slices instead.
//
// One expression, not an always block with a default: in the functions where
// the ALU reads Z, Z_out must not pass through a transient zero detect value,
// or event-driven simulators loop on the glitch.
module am29203_zero (
    input  wire [3:0] DST,
    input  wire       SP_OK,
    input  wire       LSS,
    input  wire       MSS,
    input  wire [3:0] Y_PIN,
    input  wire [3:0] Q,
    input  wire [3:0] F,
    input  wire       S3,
    input  wire       SC,
    input  wire       OEY_n,
    output wire       Z_out
);
    // On the Am29203 Z is HIGH while OEY is HIGH.
    assign Z_out =
        OEY_n                                       ? 1'b1 :
        !SP_OK                                      ? !(|Y_PIN) :
        (DST == 4'h0 || DST == 4'h2 || DST == 4'h6) ? (!LSS || Q[0]) :
        (DST == 4'h5)                               ? (!MSS || S3) :
        (DST == 4'h8 || DST == 4'h9)                ? !(|Q) :
        (DST == 4'hA)                               ? !(|{Q, F}) :
        (DST == 4'hC || DST == 4'hE)                ? (!MSS || !SC) :
                                                      !(|Y_PIN);    // zero detect
endmodule
