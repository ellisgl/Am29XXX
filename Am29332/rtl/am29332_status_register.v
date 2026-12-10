`default_nettype none
// Status register: loads on the rising CP edge unless HOLD. STR is the
// register as read: bit 13 = (BOROW ? C : !C) | Z, 14 = N ^ V,
// 15 = (N ^ V) | Z, 23 LOW.
module am29332_status_register (
    input  wire        CP,
    input  wire        HOLD,
    input  wire        BOROW,
    input  wire [31:0] D,
    output reg  [31:0] ST,
    output wire [31:0] STR
);
    always @(posedge CP)
        if (!HOLD) ST <= D;
    assign STR = status_view(ST, BOROW);
    /* verilator lint_off UNUSEDSIGNAL */
    function automatic [31:0] status_view(input [31:0] s, input bor);
        reg b13, b14;
        begin
            b13 = (bor ? s[16] : !s[16]) | s[19];
            b14 = s[17] ^ s[18];
            status_view = {s[31:24], 1'b0, s[22:16], b14 | s[19], b14, b13, s[12:0]};
        end
    endfunction
    /* verilator lint_on UNUSEDSIGNAL */
endmodule
