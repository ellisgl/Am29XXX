`default_nettype none
// Am29114 comparator: a request passes when it is above the highest
// in-service level (or nothing is in service).
module am29114_comparator (
    input  wire       DET,
    input  wire [2:0] V,
    input  wire       ANY,
    input  wire [2:0] S,
    output wire       PASS
);
    assign PASS = DET && (!ANY || V > S);
endmodule
