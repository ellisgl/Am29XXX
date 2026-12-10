`default_nettype none
// Am29112 condition logic (Figure 4, Table 2): PASS = (CCEN OR NOT CC) XOR POL.
module am29112_condition (
    input  wire CC_n,
    input  wire CCEN,
    input  wire POL,
    output wire PASS
);
    assign PASS = (CCEN | ~CC_n) ^ POL;
endmodule
