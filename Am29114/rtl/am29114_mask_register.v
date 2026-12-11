`default_nettype none
// Am29114 mask register: a set bit disables its request.
module am29114_mask_register (
    input  wire       CP,
    input  wire       CLR_ALL,
    input  wire [1:0] OP,           // 01 bit set, 10 bit clear, 11 load
    input  wire [7:0] D,
    output reg  [7:0] MK
);
    always @(posedge CP)
        if (CLR_ALL) MK <= 8'h00;
        else case (OP)
            2'd1: MK <= MK | D;
            2'd2: MK <= MK & ~D;
            2'd3: MK <= D;
            default: ;
        endcase
endmodule
