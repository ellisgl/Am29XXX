`default_nettype none
// Am29114 interrupt register and its clear logic. Pulse mode keeps a request
// until it is cleared; level mode loads the lines each cycle. CCIR clears the
// bit of the highest in-service request; BSIR/BCIR/LDIR change it from the D
// bus; an acknowledge clears the vector's bit and wins over the instruction
// (Table 1 note 6). RESET and MCLR clear it.
module am29114_intr_register (
    input  wire       CP,
    input  wire       IM,
    input  wire [7:0] REQ,
    input  wire       CLR_ALL,      // RESET or MCLR
    input  wire       CCIR,
    input  wire [7:0] HS,           // highest in-service bit (one hot, or 0)
    input  wire [1:0] OP,           // 01 bit set, 10 bit clear, 11 load
    input  wire [7:0] D,
    input  wire       ACK,
    input  wire [2:0] VEC,
    output reg  [7:0] IR
);
    wire [7:0] base = REQ | (IM ? 8'h00 : IR);
    wire [7:0] c1 = CCIR ? base & ~HS : base;
    reg  [7:0] c2;
    always @* case (OP)
        2'd1: c2 = c1 | D;
        2'd2: c2 = c1 & ~D;
        2'd3: c2 = D;
        default: c2 = c1;
    endcase
    wire [7:0] c3 = ACK ? c2 & ~(8'd1 << VEC) : c2;
    always @(posedge CP) IR <= CLR_ALL ? 8'h00 : c3;
endmodule
