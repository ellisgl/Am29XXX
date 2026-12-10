// Shared constants for the Am29116 replica.
//
/* verilator lint_off UNUSEDPARAM */
// ALU operation codes. The arithmetic and logic codes match the two-operand
// opcode field I[8:5] from the datasheet, so the decoder can pass that field
// straight through. The odd arithmetic codes (SUBRC, SUBSC, ADDC) are the
// "with carry" forms: the ALU treats them like the even code, and the decoder
// selects the carry input (QC instead of a constant).
localparam [3:0] ALU_SUBR  = 4'd0;   // S - R   (S + ~R + CIN)
localparam [3:0] ALU_SUBRC = 4'd1;
localparam [3:0] ALU_SUBS  = 4'd2;   // R - S   (R + ~S + CIN)
localparam [3:0] ALU_SUBSC = 4'd3;
localparam [3:0] ALU_ADD   = 4'd4;   // R + S + CIN
localparam [3:0] ALU_ADDC  = 4'd5;
localparam [3:0] ALU_AND   = 4'd6;
localparam [3:0] ALU_NAND  = 4'd7;
localparam [3:0] ALU_EXOR  = 4'd8;
localparam [3:0] ALU_NOR   = 4'd9;
localparam [3:0] ALU_OR    = 4'd10;
localparam [3:0] ALU_EXNOR = 4'd11;
localparam [3:0] ALU_PASS  = 4'd12;  // F = R (rotate, merge, shift, etc. results)

// Status register bit positions (datasheet Figure 13).
localparam ST_Z    = 0;
localparam ST_C    = 1;
localparam ST_N    = 2;
localparam ST_OVR  = 3;
localparam ST_LINK = 4;
localparam ST_F1   = 5;
localparam ST_F2   = 6;
localparam ST_F3   = 7;

// Operand sources selected by the decoder (R, S and U operands).
localparam [3:0] SRC_RAM    = 4'd0;   // RAM word at I[4:0]
localparam [3:0] SRC_ACC    = 4'd1;
localparam [3:0] SRC_D      = 4'd2;   // data latch
localparam [3:0] SRC_I      = 4'd3;   // I pins (immediate data, second cycle)
localparam [3:0] SRC_ZERO   = 4'd4;
localparam [3:0] SRC_D0E    = 4'd5;   // D(0E): {8'h00, D[7:0]}
localparam [3:0] SRC_DSE    = 4'd6;   // D(SE): {{8{D[7]}}, D[7:0]}
localparam [3:0] SRC_P2N    = 4'd7;   // 2^n, n = I[12:9]
localparam [3:0] SRC_NP2N   = 4'd8;   // ~2^n
localparam [3:0] SRC_STATUS = 4'd9;   // {8'h00, status}
localparam [3:0] SRC_ONES   = 4'd10;  // 16'hFFFF

// Function units. Everything except FN_ALU is computed outside the ALU and
// passed through it with ALU_PASS, so all instructions get their N and Z flags
// (and C = OVR = 0) the same way.
localparam [2:0] FN_ALU     = 3'd0;   // ALU_OP on R and S
localparam [2:0] FN_SHIFT   = 3'd1;   // single-bit shift of U
localparam [2:0] FN_ROT     = 3'd2;   // U rotated up by n
localparam [2:0] FN_MERGE   = 3'd3;   // (R & ~S) | (rot(U) & S)
localparam [2:0] FN_COMP    = 3'd4;   // (R ^ rot(U)) & ~S
localparam [2:0] FN_PRIO    = 3'd5;   // priority code of R & ~S
localparam [2:0] FN_CRCF    = 3'd6;   // CRC forward, R = RAM checksum, S = ACC polynomial
localparam [2:0] FN_CRCR    = 3'd7;   // CRC reverse

// ALU carry-in select.
localparam [1:0] CIN_0      = 2'd0;
localparam [1:0] CIN_1      = 2'd1;
localparam [1:0] CIN_QC     = 2'd2;   // stored carry

// Single-bit shift fill (the bit shifted into the vacant position).
localparam [2:0] FILL_0     = 3'd0;
localparam [2:0] FILL_1     = 3'd1;
localparam [2:0] FILL_LINK  = 3'd2;   // QLINK
localparam [2:0] FILL_QC    = 3'd3;   // down shifts only
localparam [2:0] FILL_NXV   = 3'd4;   // QN ^ QOVR, down shifts only
/* verilator lint_on UNUSEDPARAM */
