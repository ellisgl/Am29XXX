`default_nettype none
// Status output mux: each of C, Z, N, V, L shows the ALU value when RS is
// LOW, HOLD is not, and the instruction affects that flag; otherwise the
// register. Bus order {L, V, N, Z, C}.
module am29332_status_mux (
    input  wire        RS,
    input  wire        HOLD,
    input  wire [4:0]  FE,         // {L, Z, V, N, C} enables
    input  wire [20:16] ST,
    input  wire [20:16] SN,
    output wire [4:0]  FLAGS
);
    wire [4:0] reg_f = {ST[20], ST[18], ST[17], ST[19], ST[16]};
    wire [4:0] alu_f = {SN[20], SN[18], SN[17], SN[19], SN[16]};
    wire [4:0] aff   = {FE[4], FE[2], FE[1], FE[3], FE[0]};
    wire       live  = !RS && !HOLD;
    assign FLAGS = live ? ((alu_f & aff) | (reg_f & ~aff)) : reg_f;
endmodule
