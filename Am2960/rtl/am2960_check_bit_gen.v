`default_nettype none
// Am2960 check bit generation logic: the partial parities PA..PG4 of the
// Data Input Latch and Table XV (check bits by CODE ID). CODE ID 011 folds in
// the CB inputs. Index [6:0] = SC6..SC0.
module am2960_check_bit_gen (
    input  wire [15:0] D,
    input  wire [2:0]  ID,
    input  wire [6:0]  CB,
    output reg  [6:0]  G
);
    wire pa  = D[0]^D[1]^D[2]^D[4]^D[6]^D[8]^D[10]^D[12];
    wire pb  = ^D[7:0];
    wire pc  = ^D[15:8];
    wire pd  = D[0]^D[3]^D[4]^D[7]^D[9]^D[10]^D[13]^D[15];
    wire pe  = D[0]^D[1]^D[5]^D[6]^D[7]^D[11]^D[12]^D[13];
    wire pf  = D[2]^D[3]^D[4]^D[5]^D[6]^D[7]^D[14]^D[15];
    wire pg1 = D[0]^D[4]^D[6]^D[7];
    wire pg2 = D[1]^D[2]^D[3]^D[5];
    wire pg3 = D[8]^D[9]^D[11]^D[14];
    wire pg4 = D[10]^D[12]^D[13]^D[15];

    always @* begin
        case (ID)
            3'b000:  G = {1'b1, pc, pf, ~pe, ~pd, pa, pg2^pg3};
            3'b010:  G = {pb,   pc, pf, ~pe, ~pd, pa, pg1^pg3};
            3'b011:  G = {pc,   pc, pf,  pe,  pd, pa, pg2^pg4} ^ CB;
            3'b100:  G = {pb,   pc, pf, ~pe, ~pd, pa, pg2^pg3};
            3'b101:  G = {pb,   pc, pf,  pe,  pd, pa, pg2^pg3};
            default: G = {pb,   pc, pf,  pe,  pd, pa, pg1^pg4};   // 110, 111
        endcase
    end

endmodule
