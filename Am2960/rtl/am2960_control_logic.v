`default_nettype none
// Am2960 control logic. CODE ID 001 = Internal Control Mode: the controls
// come from the Diagnostic Latch (Table VI: bits 8-10 CODE ID, 11-12 DIAG
// MODE, 13 CORRECT, 14 PASS THRU). GENERATE always comes from its pin.
module am2960_control_logic (
    input  wire [14:8] DL,
    input  wire        GENERATE_n,
    input  wire        CORRECT,
    input  wire        PASS_THRU,
    input  wire [1:0]  DIAG_MODE,
    input  wire [2:0]  CODE_ID,
    output wire [2:0]  ID,          // effective CODE ID
    output wire [1:0]  DM,          // effective DIAG MODE
    output wire        CORR,
    output wire        PASS,
    output wire        GEN,
    output wire        INIT,        // Initialize: clears the Data Input Latch
    output wire        CL_OPEN      // CODE ID 011: Check Bit Latch transparent
);
    wire internal = (CODE_ID == 3'b001);
    assign ID      = internal ? DL[10:8]  : CODE_ID;
    assign DM      = internal ? DL[12:11] : DIAG_MODE;
    assign CORR    = internal ? DL[13]    : CORRECT;
    assign PASS    = internal ? DL[14]    : PASS_THRU;
    assign INIT    = (DM == 2'b11) && !PASS;     // PASS THRU overrides (Table III)
    assign GEN     = !GENERATE_n;
    assign CL_OPEN = (ID == 3'b011);
endmodule
