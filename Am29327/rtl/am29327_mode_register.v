// Am29C327 mode register M0-M20: the LOAD MODE REGISTER instruction (opcode
// 11111) loads the word on the R input bus on the rising CLK edge. It is not
// pipelined. (M21-M31 are reserved for factory test and not kept.)
module am29327_mode_register (
    input  wire        CLK,
    input  wire        load,
    /* verilator lint_off UNUSEDSIGNAL */
    input  wire [31:0] R,            // M21-M31 reserved
    /* verilator lint_on UNUSEDSIGNAL */
    output reg  [20:0] mode
);
    always @(posedge CLK)
        if (load)
            mode <= R[20:0];
endmodule
