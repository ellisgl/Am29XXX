`default_nettype none
// Position mux: the P pins or the status register's position (STATUS<5:0>).
module am29332_pos_mux (
    input  wire       SEL_REG,
    input  wire [5:0] P,
    input  wire [5:0] PR,
    output wire [5:0] POS
);
    assign POS = SEL_REG ? PR : P;
endmodule
