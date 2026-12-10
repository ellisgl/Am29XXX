`default_nettype none
// Registers R and S: load on the rising CLK edge when their enables are LOW.
// FT0 HIGH makes them transparent; the data book requires I4 LOW then, so
// the transparent R is read from the R bus.
module am29325_input_regs (
    input  wire        CLK,
    input  wire        ENR_n,
    input  wire        ENS_n,
    input  wire        FT0,
    input  wire [31:0] RD,
    input  wire [31:0] SD,
    input  wire [31:0] RBUS,
    input  wire [31:0] SBUS,
    output wire [31:0] R,
    output wire [31:0] S
);
    reg [31:0] rr, rs;
    always @(posedge CLK) begin
        if (!ENR_n) rr <= RD;
        if (!ENS_n) rs <= SD;
    end
    assign R = FT0 ? RBUS : rr;
    assign S = FT0 ? SBUS : rs;
endmodule
