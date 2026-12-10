`default_nettype none
// Am29C660 logic between the latches, shared by the latch-based am29c660 and
// the clocked am29c660_clk (../Am29C660_CLK): control logic, check bit
// generation, the check bit / decode / output multiplexers, syndrome
// generation, error detection, bit-in-error decode and correction logic.
module am29c660_core (
    input  wire [31:0] dil,           // latch outputs
    input  wire [7:0]  cl,
    /* verilator lint_off UNUSEDSIGNAL */
    input  wire [31:0] dl,            // bits 13-31 are don't-cares (Table 6)
    /* verilator lint_on UNUSEDSIGNAL */
    input  wire [7:0]  CB,
    input  wire [1:0]  CODE_ID,
    input  wire [1:0]  DIAG_MODE,
    input  wire        CORRECT,
    input  wire        GENERATE_n,
    output wire [7:0]  SC,
    output wire        ERROR_n,
    output wire        MULT_n,
    output wire [31:0] dol_in,
    output wire        init
);
    wire [1:0]  id;
    wire        gen, dgen, det, use_dl, pass, corr;
    wire [7:0]  g, m, s, x;
    wire [31:0] flip;

    am29c660_control_logic u_ctl (.CODE_ID(CODE_ID), .DIAG_MODE(DIAG_MODE), .CORRECT(CORRECT),
        .GENERATE_n(GENERATE_n), .DL_CTRL(dl[12:8]), .ID(id), .GEN(gen), .DGEN(dgen), .DET(det),
        .USE_DL(use_dl), .PASS(pass), .INIT(init), .CORR(corr));

    am29c660_check_bit_gen u_cbg (.D(dil), .ID(id), .G(g));
    am29c660_check_mux u_cmux (.CL(cl), .DL(dl[7:0]), .USE_DL(use_dl), .ID(id), .M(m));
    am29c660_syndrome_gen u_syn (.G(g), .M(m), .GEN(gen), .ID(id), .S(s));
    am29c660_output_mux u_omux (.S(s), .CL(cl), .DL(dl[7:0]), .PASS(pass), .DGEN(dgen), .ID(id), .SC(SC));
    am29c660_error_detect u_err (.S(s), .ID(id), .DET(det), .ERROR_n(ERROR_n), .MULT_n(MULT_n));
    am29c660_decode_mux u_dmux (.S(s), .CB(CB), .ID(id), .X(x));
    am29c660_bit_in_error_decode u_bied (.X(x), .ID(id), .FLIP(flip));
    am29c660_correction_logic u_corr (.D(dil), .FLIP(flip), .CORR(corr), .DOL_IN(dol_in));
endmodule
