`default_nettype none
// Am2940 address counter with its input multiplexer: loads D or the address
// register, or counts (up, or down when CR2 is set) while ACI is LOW. ACO is
// LOW when ACI is LOW and the counter is at its terminal count (FF up, 00 down).
module am2940_address_counter (
    input  wire       CP,
    input  wire       LD_D,        // load D (LOAD ADDRESS)
    input  wire       LD_AR,       // load the address register (REINITIALIZE)
    input  wire       CNT,         // count enable from the decoder
    input  wire       DOWN,
    input  wire [7:0] D,
    input  wire [7:0] AR,
    input  wire       ACI_n,
    output reg  [7:0] AC,
    output wire       ACO_n
);
    wire term = DOWN ? (AC == 8'h00) : (AC == 8'hFF);
    assign ACO_n = !(!ACI_n && term);

    always @(posedge CP)
        if (LD_D)
            AC <= D;
        else if (LD_AR)
            AC <= AR;
        else if (CNT && !ACI_n)
            AC <= DOWN ? AC - 8'd1 : AC + 8'd1;
endmodule
