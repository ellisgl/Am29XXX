`default_nettype none
// Am2914 interrupt request and group enable logic (1983 Figure 9): the
// interrupt request enable and status overflow flip-flops and the outputs.
module am2914_intr_request (
    input  wire       CP,
    input  wire       ID_n,
    input  wire       DET,
    input  wire       PASS,
    input  wire       GS_n,
    input  wire       S,            // LOW: read vector
    input  wire       H,
    input  wire [1:0] DE,
    input  wire [2:0] V,
    output wire       PASS_ALL,
    output wire       IR_n,
    output wire       RD_n,
    output wire       PD,
    output wire       V_oe,
    output wire       GAS_n,
    output reg        SO_n
);
    reg IRE;                                     // interrupt request enable flip-flop
    wire a = PASS & DET;                         // a request here passes priority
    assign PASS_ALL = a & ID_n;
    assign RD_n  = ID_n & GS_n & ~a;
    assign PD    = ~GS_n | a;
    assign IR_n  = ~(PASS_ALL & IRE);
    assign V_oe  = PASS_ALL & ~S;
    assign GAS_n = ~(V_oe & (&V));
    always @(posedge CP) begin
        case (DE)
            2'b00: IRE <= 1'b0;
            2'b01: IRE <= 1'b1;
            default: ;
        endcase
        if (H) SO_n <= GAS_n;
    end
endmodule
