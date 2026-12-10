`default_nettype none
// Register F and the flag status register: load on the rising CLK edge when
// ENF is LOW; FT1 HIGH makes both transparent.
module am29325_output_regs (
    input  wire        CLK,
    input  wire        ENF_n,
    input  wire        FT1,
    input  wire [31:0] FALU,
    input  wire [5:0]  FLALU,
    output reg  [31:0] FREG,
    output wire [31:0] FOUT,
    output wire [5:0]  FLOUT
);
    reg [5:0] flreg;
    always @(posedge CLK)
        if (!ENF_n) begin
            FREG  <= FALU;
            flreg <= FLALU;
        end
    assign FOUT  = FT1 ? FALU : FREG;
    assign FLOUT = FT1 ? FLALU : flreg;
endmodule
