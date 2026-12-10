`default_nettype none
// Am29C660 control logic (Tables 1-3): CODE ID, DIAG MODE and CORRECT from
// the pins, or from Diagnostic Latch bits 8-12 in Internal Control Mode
// (CODE ID 01, Table 6); then the operating mode. DIAG MODE 11 is Pass-Thru
// (CORRECT LOW) or Initialize (CORRECT HIGH); otherwise GENERATE LOW gives
// Generate (Diagnostic Generate with DIAG MODE 01) and HIGH gives Detect
// (Diagnostic Detect with DIAG MODE 10), correcting when CORRECT is HIGH.
module am29c660_control_logic (
    input  wire [1:0] CODE_ID,
    input  wire [1:0] DIAG_MODE,
    input  wire       CORRECT,
    input  wire       GENERATE_n,
    input  wire [4:0] DL_CTRL,      // Diagnostic Latch bits 12-8
    output wire [1:0] ID,           // 00 32-bit, 10 lower 64, 11 upper 64
    output wire       GEN,          // Generate or Initialize: SC = check bits
    output wire       DGEN,         // Diagnostic Generate
    output wire       DET,          // Detect, Diagnostic Detect (and /Correct)
    output wire       USE_DL,       // check bits from the Diagnostic Latch
    output wire       PASS,
    output wire       INIT,
    output wire       CORR          // correct single-bit errors
);
    wire       internal = CODE_ID == 2'b01;
    wire [1:0] cid  = internal ? DL_CTRL[1:0] : CODE_ID;
    wire [1:0] dm   = internal ? DL_CTRL[3:2] : DIAG_MODE;
    wire       c_en = internal ? DL_CTRL[4]   : CORRECT;

    assign ID     = (cid == 2'b01) ? 2'b00 : cid;      // 01 from the latch: as 00
    assign PASS   = dm == 2'b11 && !c_en;
    assign INIT   = dm == 2'b11 && c_en;
    assign DGEN   = dm == 2'b01 && !GENERATE_n;
    assign GEN    = (dm != 2'b11 && dm != 2'b01 && !GENERATE_n) || INIT;
    assign DET    = dm != 2'b11 && GENERATE_n;
    assign USE_DL = DGEN || (DET && dm == 2'b10);
    assign CORR   = DET && c_en;
endmodule
