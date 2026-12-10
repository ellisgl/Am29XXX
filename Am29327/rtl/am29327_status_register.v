// Am29C327 status register: SIGN and FLAG6-FLAG1 of the ALU result, loaded on
// every rising CLK edge; transparent when M18 is HIGH.
module am29327_status_register (
    input  wire       CLK,
    input  wire       M18,
    input  wire [6:0] d,
    output wire [6:0] q
);
    reg [6:0] st;
    always @(posedge CLK)
        st <= d;
    assign q = M18 ? d : st;
endmodule
