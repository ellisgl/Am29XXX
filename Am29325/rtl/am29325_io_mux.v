`default_nettype none
// Input side of the I/O modes (Table 3, Figures 2-4). Temporary holding
// registers take the R and S buses on the falling CLK edge.
//   32-bit two-bus:    R and S from their buses at the rising edge
//   32-bit single-bus: S from the holding register (taken on the falling
//                      edge), R from the bus at the rising edge
//   16-bit two-bus:    16 LSBs from the holding registers (R0-R15, S0-S15
//                      at the falling edge), 16 MSBs from R16-R31, S16-S31
module am29325_io_mux (
    input  wire        CLK,
    input  wire        S16,
    input  wire        ONEBUS,
    input  wire [31:0] RBUS,
    input  wire [31:0] SBUS,
    output wire [31:0] RIN,
    output wire [31:0] SIN
);
    reg [15:0] tr;
    reg [31:0] ts;
    always @(negedge CLK) begin
        tr <= RBUS[15:0];
        ts <= SBUS;
    end
    assign RIN = S16 ? {RBUS[31:16], tr[15:0]} : RBUS;
    assign SIN = S16 ? {SBUS[31:16], ts[15:0]} : ONEBUS ? ts : SBUS;
endmodule
