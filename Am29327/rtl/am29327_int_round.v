// Am29C327 ALU rounding to an integer (convert/scale to integer, round to
// integral value): |value| = sig x 2^(E-55) rounded by RM to the integer m.
module am29327_int_round (
    input  wire               s,
    input  wire signed [13:0] E,
    input  wire [55:0]        sig,
    input  wire [2:0]         rm,
    output reg  [64:0]        m,
    output reg                inexact,
    output reg                big       // |value| >= 2^64
);
    /* verilator lint_off UNUSEDSIGNAL */
    reg [255:0] ext;              // bits 255-192 are always zero
    /* verilator lint_on UNUSEDSIGNAL */
    reg [7:0]   sh;
    reg         g, st, up;

    always @* begin
        big = (E > 14'sd63);
        // bit 127 of {M, 72'b0} has weight 2^E; shift the binary point to bit 128
        if (E < -14'sd128)
            sh = 8'd255;
        else
            sh = 8'd127 - E[7:0];
        ext = {sig, 72'd0, 128'd0} >> sh;
        g   = ext[127];
        st  = |ext[126:0];
        case (rm)
            3'd0: up = g & (st | ext[128]);     // nearest, ties to even
            3'd1: up = s & (g | st);            // toward -infinity
            3'd2: up = !s & (g | st);           // toward +infinity
            3'd4: up = g;                       // nearest, ties away from zero
            3'd5: up = g | st;                  // away from zero
            default: up = 1'b0;                 // toward zero
        endcase
        m       = {1'b0, ext[191:128]} + {64'd0, up};
        inexact = g | st;
    end
endmodule
