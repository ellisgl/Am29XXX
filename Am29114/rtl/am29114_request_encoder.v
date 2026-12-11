`default_nettype none
// Am29114 mask gate, interrupt detector and request priority encoder.
module am29114_request_encoder (
    input  wire [7:0] IR,
    input  wire [7:0] MK,
    output wire       DET,
    output reg  [2:0] V
);
    wire [7:0] act = IR & ~MK;
    integer k;
    assign DET = |act;
    always @* begin
        V = 3'd0;
        for (k = 0; k < 8; k = k + 1)
            if (act[k]) V = k[2:0];
    end
endmodule
