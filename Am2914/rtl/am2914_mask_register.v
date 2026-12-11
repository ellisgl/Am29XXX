`default_nettype none
// Am2914 mask register (1983 Figure 3). A mask bit HIGH inhibits its interrupt.
module am2914_mask_register (
    input  wire       CP,
    input  wire [2:0] ABC,
    input  wire [7:0] MB,           // the M bus
    output reg  [7:0] MK
);
    always @(posedge CP)
        case (ABC)
            3'b000:  MK <= 8'hFF;        // set
            3'b001:  MK <= 8'h00;        // clear
            3'b010:  MK <= MK & ~MB;     // bit clear
            3'b011:  MK <= MB;           // load
            3'b111:  MK <= MK | MB;      // bit set
            default: ;                   // hold
        endcase
endmodule
