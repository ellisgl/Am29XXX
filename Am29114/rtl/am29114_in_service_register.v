`default_nettype none
// Am29114 in-service register and its clear logic. CHSR clears the highest
// in-service bit; an acknowledge sets the vector's bit; BSSR/BCSR/LDSR win
// over both (Table 1 note 5). RESET and MCLR clear it.
module am29114_in_service_register (
    input  wire       CP,
    input  wire       CLR_ALL,
    input  wire       CHSR,
    input  wire [7:0] HS,
    input  wire       ACK,
    input  wire [2:0] VEC,
    input  wire [1:0] OP,
    input  wire [7:0] D,
    output reg  [7:0] IS
);
    wire [7:0] c1 = CHSR ? IS & ~HS : IS;
    wire [7:0] c2 = ACK ? c1 | (8'd1 << VEC) : c1;
    reg  [7:0] c3;
    always @* case (OP)
        2'd1: c3 = c2 | D;
        2'd2: c3 = c2 & ~D;
        2'd3: c3 = D;
        default: c3 = c2;
    endcase
    always @(posedge CP) IS <= CLR_ALL ? 8'h00 : c3;
endmodule
