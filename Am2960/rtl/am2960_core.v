`default_nettype none
// Am2960 combinational logic, shared by the latch-based am2960 and the
// clocked am2960_clk (../Am2960_CLK): the logic blocks of the datasheet's
// EDC architecture (control logic, check bit generation, syndrome
// generation, error detection, error correction), written from the
// "Functional Equations" section. The latches are added by the top levels.
//
// d, c and dl are the outputs of the Data Input, Check Bit and Diagnostic
// latches. dol_in feeds the Data Output Latch. init clears the Data Input
// Latch. cl_open forces the Check Bit Latch transparent (CODE ID 011).
module am2960_core (
    input  wire [15:0] d,
    input  wire [6:0]  c,
    /* verilator lint_off UNUSEDSIGNAL */
    input  wire [15:0] dl,              // bit 15 is a don't-care (Table VI)
    /* verilator lint_on UNUSEDSIGNAL */
    input  wire [6:0]  CB,
    input  wire        GENERATE_n,
    input  wire        CORRECT,
    input  wire        PASS_THRU,
    input  wire [1:0]  DIAG_MODE,
    input  wire [2:0]  CODE_ID,
    output wire [6:0]  SC,
    output wire        ERROR_n,
    output wire        MULT_n,
    output wire [15:0] dol_in,
    output wire        init,
    output wire        cl_open
);
    wire [2:0]  id;
    wire [1:0]  dm;
    wire        corr, pass, gen;
    wire [6:0]  g, s;

    am2960_control_logic u_ctl (.DL(dl[14:8]), .GENERATE_n(GENERATE_n), .CORRECT(CORRECT),
                                .PASS_THRU(PASS_THRU), .DIAG_MODE(DIAG_MODE), .CODE_ID(CODE_ID),
                                .ID(id), .DM(dm), .CORR(corr), .PASS(pass), .GEN(gen),
                                .INIT(init), .CL_OPEN(cl_open));

    am2960_check_bit_gen u_cbg (.D(d), .ID(id), .CB(CB), .G(g));

    am2960_syndrome_gen u_syn (.G(g), .C(c), .DL(dl[7:0]), .CB(CB), .ID(id), .DM(dm),
                               .PASS(pass), .GEN(gen), .INIT(init), .SC(SC), .S(s));

    am2960_error_detect u_det (.S(s), .CB(CB), .ID(id), .FORCED(gen || init || pass),
                               .ERROR_n(ERROR_n), .MULT_n(MULT_n));

    am2960_error_correct u_cor (.D(d), .S(s), .CB(CB), .ID(id), .CORR(corr), .GEN(gen),
                                .PASS(pass), .INIT(init), .DOL_IN(dol_in));
endmodule
