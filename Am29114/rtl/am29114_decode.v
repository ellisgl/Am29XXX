`default_nettype none
// Am29114 instruction decode (Table 1). IEN HIGH ignores the instruction;
// CS HIGH ignores those that use the D bus (4-15).
module am29114_decode (
    input  wire       IEN_n,
    input  wire       CS_n,
    input  wire [3:0] I,
    output wire       MCLR,
    output wire       CHSR,
    output wire       CCIR,
    output wire [1:0] MK_OP,        // 00 none, 01 bit set, 10 bit clear, 11 load
    output wire [1:0] IS_OP,
    output wire [1:0] IR_OP,
    output wire       D_oe,
    output wire [1:0] RD_SEL        // 01 mask, 10 in-service, 11 interrupt register
);
    wire       en = !IEN_n;
    wire       dbus = en && !CS_n && I[3:2] != 2'b00;
    // in each group of four: bit set, bit clear, load, read
    wire [1:0] grp = I[3:2];
    wire [1:0] wr = (dbus && I[1:0] != 2'b11) ? I[1:0] + 2'd1 : 2'd0;
    assign MCLR   = en && I == 4'd0;
    assign CHSR   = en && I == 4'd1;
    assign CCIR   = en && I == 4'd2;
    assign MK_OP  = grp == 2'd1 ? wr : 2'd0;
    assign IS_OP  = grp == 2'd2 ? wr : 2'd0;
    assign IR_OP  = grp == 2'd3 ? wr : 2'd0;
    assign D_oe   = dbus && I[1:0] == 2'b11;
    assign RD_SEL = D_oe ? grp : 2'd0;
endmodule
