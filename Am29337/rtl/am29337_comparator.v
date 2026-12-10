`default_nettype none
// Am29337 comparator (Table 1): CO = A < B, or A <= B when CI is HIGH, i.e.
// A < B with a carry in from the less significant slice. Signed (two's
// complement) when SIGNED is HIGH, unsigned when LOW. The lower comparator
// has A = lower limit, B = D; the upper one A = D, B = upper limit.
module am29337_comparator (
    input  wire [15:0] A,
    input  wire [15:0] B,
    input  wire        CI,
    input  wire        SIGNED,
    output wire        CO
);
    // Flipping both sign bits turns a signed comparison into an unsigned one.
    wire [15:0] ua = {A[15] ^ SIGNED, A[14:0]};
    wire [15:0] ub = {B[15] ^ SIGNED, B[14:0]};
    assign CO = (ua < ub) || (ua == ub && CI);
endmodule
