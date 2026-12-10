`default_nettype none
// Parity checker: even parity per byte of DA (PA) and DB (PB).
module am29332_parity_checker (
    input  wire [31:0] DA,
    input  wire [3:0]  PA,
    input  wire [31:0] DB,
    input  wire [3:0]  PB,
    output wire        PERR
);
    wire [3:0] ea = {^DA[31:24], ^DA[23:16], ^DA[15:8], ^DA[7:0]} ^ PA;
    wire [3:0] eb = {^DB[31:24], ^DB[23:16], ^DB[15:8], ^DB[7:0]} ^ PB;
    assign PERR = |ea || |eb;
endmodule
