`default_nettype none
// Am29540 address offset registers (Figure 2B): RESET clears both; RESET/LOAD
// loads the address port into the RVI offset when AS3 and AS2 are HIGH, else
// into the complex-data offset. Only data addresses use them.
module am29540_offset_register (
    input  wire        CP,
    input  wire [1:0]  I,
    input  wire [1:0]  AS_HI,       // AS3 AS2
    input  wire [15:0] PORT,
    output reg  [15:0] OFFC,
    output reg  [15:0] OFFR
);
    always @(posedge CP)
        case (I)
            2'b01: begin OFFC <= 16'h0000; OFFR <= 16'h0000; end
            2'b10: if (&AS_HI) OFFR <= PORT; else OFFC <= PORT;
            default: ;
        endcase
endmodule
