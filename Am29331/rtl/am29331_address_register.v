`default_nettype none
// Address register and incrementer: AR holds the current address (from
// the interrupt mux); INC = AR + 1, or AR while CIN_n is HIGH.
module am29331_address_register (
    input  wire        CP,
    input  wire        EN,
    input  wire        CIN_n,
    input  wire [15:0] D,
    output reg  [15:0] AR,
    output wire [15:0] INC
);
    assign INC = AR + {15'd0, !CIN_n};
    always @(posedge CP)
        if (EN) AR <= D;
endmodule
