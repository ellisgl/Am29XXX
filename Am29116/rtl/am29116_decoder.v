`default_nettype none
// Instruction decoder: turns a 16-bit Am29116 instruction into datapath
// controls. Purely combinational.
//
// Field names (datasheet Rev E, pages 10-25):
//   I[15]    B/W   0 = byte, 1 = word
//   I[14:13] quad
//   I[12:9]  "a"   opcode, source/dest, n, or mask, depending on format
//   I[8:5]   "b"   opcode or source/dest
//   I[4:0]   "c"   RAM address, non-RAM destination, or opcode
//
// The formats overlap, so the checks below go in a fixed order:
//   quad 00: b = 1100/1110/1111 is ROTR1, otherwise TOR1.
//   quad 01: b selects ROTR2, ROTC or ROTM.
//   quad 10: b = 11xx is BOR2 (any a); otherwise a selects SOR, TOR2,
//            SHFTR/CRC/SVSTR, or prioritize types 1-3. CRCF, CRCR and SVSTR
//            use the shift-opcode slots the shift table leaves out
//            (0011, 1001, 1010).
//   quad 11: b = 1101/1110/1111 is BOR1; b = 1100 is BONR or ROTNR (by c);
//            otherwise a selects SONR, TONR, SHFTNR/SVSTNR, or the status,
//            no-op and prioritize-non-RAM group.
//
// Anything not in the datasheet tables decodes as VALID = 0, which the core
// treats as "change nothing".
module am29116_decoder (
    input  wire [15:0] I,
    output reg         VALID,     // a defined instruction
    output reg         IMM,       // uses I as an operand: two-cycle immediate
    output reg         TEST,      // TEST instruction: CT selected by I[4:1]
    output reg         BYTE,      // byte mode
    output reg  [3:0]  SRC_R,
    output reg  [3:0]  SRC_S,
    output reg  [3:0]  SRC_U,
    output reg  [2:0]  FN,
    output reg  [3:0]  ALU_OP,
    output reg  [1:0]  CIN,
    output reg         SH_UP,     // single-bit shift direction
    output reg  [2:0]  FILL,      // single-bit shift fill
    output reg         WR_RAM,    // write the result to RAM[I[4:0]]
    output reg         WR_ACC,    // write the result to ACC
    output reg         WR_ST,     // load the status register from the result
    output reg         LD_FLAGS,  // load Z, C, N, OVR from the ALU
    output reg         Z_ZERO,    // force Z to 0 (bit set and load instructions)
    output reg         LD_LINK,   // load LINK (shift and CRC)
    output reg  [7:0]  ST_SET,    // status bits to set (SETST)
    output reg  [7:0]  ST_CLR     // status bits to clear (RSTST)
);
`include "am29116_defs.vh"

    wire [1:0] quad = I[14:13];
    wire [3:0] a    = I[12:9];
    wire [3:0] b    = I[8:5];
    wire [4:0] c    = I[4:0];

    // Bit-oriented operation kinds.
    localparam [2:0] BIT_TST = 3'd0, BIT_RST = 3'd1, BIT_SET = 3'd2,
                     BIT_A2N = 3'd3, BIT_S2N = 3'd4, BIT_LD  = 3'd5,
                     BIT_LDC = 3'd6;

    // ---------------------------------------------------------------- helpers
    // Single-operand opcode in a (1100 MOVE, 1101 COMP, 1110 INC, 1111 NEG),
    // applied to SRC_R with S = 0.
    task single_op;
        begin
            SRC_S    = SRC_ZERO;
            LD_FLAGS = 1'b1;
            case (a[1:0])
                2'b00: ALU_OP = ALU_PASS;                       // MOVE
                2'b01: ALU_OP = ALU_NOR;                        // COMP: ~(R | 0)
                2'b10: begin ALU_OP = ALU_ADD;  CIN = CIN_1; end // INC:  R + 0 + 1
                2'b11: begin ALU_OP = ALU_SUBR; CIN = CIN_1; end // NEG:  0 + ~R + 1
            endcase
        end
    endtask

    // Two-operand opcode in b. Codes above 1011 are undefined.
    task two_op;
        begin
            ALU_OP   = b;
            LD_FLAGS = 1'b1;
            case (b)
                4'b0000, 4'b0010:           CIN = CIN_1;   // SUBR, SUBS
                4'b0001, 4'b0011, 4'b0101:  CIN = CIN_QC;  // SUBRC, SUBSC, ADDC
                default:                    CIN = CIN_0;   // ADD, logic
            endcase
            if (b > 4'b1011)
                VALID = 1'b0;
        end
    endtask

    // Single-bit shift opcode in b, shifting SRC_U.
    task shift_op;
        begin
            FN       = FN_SHIFT;
            LD_FLAGS = 1'b1;
            LD_LINK  = 1'b1;
            case (b)
                4'b0000: begin SH_UP = 1'b1; FILL = FILL_0;    end  // SHUPZ
                4'b0001: begin SH_UP = 1'b1; FILL = FILL_1;    end  // SHUP1
                4'b0010: begin SH_UP = 1'b1; FILL = FILL_LINK; end  // SHUPL
                4'b0100: begin SH_UP = 1'b0; FILL = FILL_0;    end  // SHDNZ
                4'b0101: begin SH_UP = 1'b0; FILL = FILL_1;    end  // SHDN1
                4'b0110: begin SH_UP = 1'b0; FILL = FILL_LINK; end  // SHDNL
                4'b0111: begin SH_UP = 1'b0; FILL = FILL_QC;   end  // SHDNC
                4'b1000: begin SH_UP = 1'b0; FILL = FILL_NXV;  end  // SHDNOV
                default: VALID = 1'b0;
            endcase
        end
    endtask

    // Bit-oriented operation on SRC_R with bit n = I[12:9].
    task bit_op(input [2:0] kind);
        begin
            LD_FLAGS = 1'b1;
            case (kind)
                BIT_TST: begin ALU_OP = ALU_AND;  SRC_S = SRC_P2N;  end
                BIT_RST: begin ALU_OP = ALU_AND;  SRC_S = SRC_NP2N; end
                BIT_SET: begin ALU_OP = ALU_OR;   SRC_S = SRC_P2N;  Z_ZERO = 1'b1; end
                BIT_A2N: begin ALU_OP = ALU_ADD;  SRC_S = SRC_P2N;  CIN = CIN_0; end
                BIT_S2N: begin ALU_OP = ALU_SUBS; SRC_S = SRC_P2N;  CIN = CIN_1; end
                BIT_LD:  begin ALU_OP = ALU_PASS; SRC_R = SRC_P2N;  Z_ZERO = 1'b1; end
                BIT_LDC: begin ALU_OP = ALU_PASS; SRC_R = SRC_NP2N; Z_ZERO = 1'b1; end
                default: VALID = 1'b0;
            endcase
        end
    endtask

    // Non-RAM destination in c for SONR and TONR: NRY, NRA, NRS, NRAS.
    task nr_dest4;
        case (c)
            5'b00000: ;                                        // NRY: Y bus only
            5'b00001: WR_ACC = 1'b1;                           // NRA
            5'b00100: WR_ST  = 1'b1;                           // NRS
            5'b00101: begin WR_ACC = 1'b1; WR_ST = 1'b1; end   // NRAS
            default:  VALID = 1'b0;
        endcase
    endtask

    // Non-RAM destination in c for shifts, prioritize and save status: NRY, NRA.
    task nr_dest2;
        case (c)
            5'b00000: ;
            5'b00001: WR_ACC = 1'b1;
            default:  VALID = 1'b0;
        endcase
    endtask

    // Prioritize mask in a: 1000 ACC (PRA), 1010 zero (PRZ), 1011 I (PRI).
    task prio_mask;
        case (a)
            4'b1000: SRC_S = SRC_ACC;
            4'b1010: SRC_S = SRC_ZERO;
            4'b1011: begin SRC_S = SRC_I; IMM = 1'b1; end
            default: VALID = 1'b0;
        endcase
    endtask

    // Status bit group in c for SETST and RSTST.
    function [7:0] st_mask(input [4:0] code);
        case (code)
            5'b00011: st_mask = 8'b0000_1111;   // OVR, N, C, Z
            5'b00101: st_mask = 8'b0001_0000;   // LINK
            5'b00110: st_mask = 8'b0010_0000;   // Flag1
            5'b01001: st_mask = 8'b0100_0000;   // Flag2
            5'b01010: st_mask = 8'b1000_0000;   // Flag3
            default:  st_mask = 8'b0000_0000;
        endcase
    endfunction

    // ----------------------------------------------------------------- decode
    always @* begin
        VALID    = 1'b1;
        IMM      = 1'b0;
        TEST     = 1'b0;
        BYTE     = ~I[15];
        SRC_R    = SRC_ZERO;
        SRC_S    = SRC_ZERO;
        SRC_U    = SRC_ZERO;
        FN       = FN_ALU;
        ALU_OP   = ALU_PASS;
        CIN      = CIN_0;
        SH_UP    = 1'b0;
        FILL     = FILL_0;
        WR_RAM   = 1'b0;
        WR_ACC   = 1'b0;
        WR_ST    = 1'b0;
        LD_FLAGS = 1'b0;
        Z_ZERO   = 1'b0;
        LD_LINK  = 1'b0;
        ST_SET   = 8'h00;
        ST_CLR   = 8'h00;

        case (quad)
        // ================================================== quad 00: TOR1, ROTR1
        2'b00:
            if (b == 4'b1100 || b == 4'b1110 || b == 4'b1111) begin
                // ROTR1: rotate RAM by n = a
                FN = FN_ROT; SRC_U = SRC_RAM; LD_FLAGS = 1'b1;
                case (b)
                    4'b1100: WR_ACC = 1'b1;   // RTRA
                    4'b1110: ;                // RTRY
                    default: WR_RAM = 1'b1;   // RTRR
                endcase
            end else begin
                // TOR1: a = R, S, destination
                two_op;
                case (a)
                    4'b0000: begin SRC_R = SRC_RAM; SRC_S = SRC_ACC; WR_ACC = 1'b1; end // TORAA
                    4'b0010: begin SRC_R = SRC_RAM; SRC_S = SRC_I;   WR_ACC = 1'b1; IMM = 1'b1; end // TORIA
                    4'b0011: begin SRC_R = SRC_D;   SRC_S = SRC_RAM; WR_ACC = 1'b1; end // TODRA
                    4'b1000: begin SRC_R = SRC_RAM; SRC_S = SRC_ACC; end                // TORAY
                    4'b1010: begin SRC_R = SRC_RAM; SRC_S = SRC_I;   IMM = 1'b1; end    // TORIY
                    4'b1011: begin SRC_R = SRC_D;   SRC_S = SRC_RAM; end                // TODRY
                    4'b1100: begin SRC_R = SRC_RAM; SRC_S = SRC_ACC; WR_RAM = 1'b1; end // TORAR
                    4'b1110: begin SRC_R = SRC_RAM; SRC_S = SRC_I;   WR_RAM = 1'b1; IMM = 1'b1; end // TORIR
                    4'b1111: begin SRC_R = SRC_D;   SRC_S = SRC_RAM; WR_RAM = 1'b1; end // TODRR
                    default: VALID = 1'b0;
                endcase
            end

        // ======================================= quad 01: ROTR2, ROTC, ROTM
        2'b01: begin
            LD_FLAGS = 1'b1;
            case (b)
                // ROTR2: rotate by n, store in RAM
                4'b0000: begin FN = FN_ROT; SRC_U = SRC_ACC; WR_RAM = 1'b1; end  // RTAR
                4'b0001: begin FN = FN_ROT; SRC_U = SRC_D;   WR_RAM = 1'b1; end  // RTDR
                // ROTC: rotate U, compare with R under mask S; no write
                4'b0010: begin FN = FN_COMP; SRC_U = SRC_D;   SRC_R = SRC_ACC; SRC_S = SRC_I;   IMM = 1'b1; end // CDAI
                4'b0011: begin FN = FN_COMP; SRC_U = SRC_D;   SRC_R = SRC_RAM; SRC_S = SRC_I;   IMM = 1'b1; end // CDRI
                4'b0100: begin FN = FN_COMP; SRC_U = SRC_D;   SRC_R = SRC_RAM; SRC_S = SRC_ACC; end             // CDRA
                4'b0101: begin FN = FN_COMP; SRC_U = SRC_RAM; SRC_R = SRC_ACC; SRC_S = SRC_I;   IMM = 1'b1; end // CRAI
                // ROTM: rotate U, merge into R under mask S; result to R's location
                4'b0111: begin FN = FN_MERGE; SRC_U = SRC_D;   SRC_R = SRC_ACC; SRC_S = SRC_I;   WR_ACC = 1'b1; IMM = 1'b1; end // MDAI
                4'b1000: begin FN = FN_MERGE; SRC_U = SRC_D;   SRC_R = SRC_ACC; SRC_S = SRC_RAM; WR_ACC = 1'b1; end             // MDAR
                4'b1001: begin FN = FN_MERGE; SRC_U = SRC_D;   SRC_R = SRC_RAM; SRC_S = SRC_I;   WR_RAM = 1'b1; IMM = 1'b1; end // MDRI
                4'b1010: begin FN = FN_MERGE; SRC_U = SRC_D;   SRC_R = SRC_RAM; SRC_S = SRC_ACC; WR_RAM = 1'b1; end             // MDRA
                4'b1100: begin FN = FN_MERGE; SRC_U = SRC_ACC; SRC_R = SRC_RAM; SRC_S = SRC_I;   WR_RAM = 1'b1; IMM = 1'b1; end // MARI
                4'b1110: begin FN = FN_MERGE; SRC_U = SRC_RAM; SRC_R = SRC_ACC; SRC_S = SRC_I;   WR_ACC = 1'b1; IMM = 1'b1; end // MRAI
                default: VALID = 1'b0;
            endcase
        end

        // ============ quad 10: SOR, TOR2, SHFTR, BOR2, PRT1-3, CRC, SVSTR
        2'b10:
            if (b[3:2] == 2'b11) begin
                // BOR2: bit operations on RAM, n = a
                SRC_R  = SRC_RAM;
                WR_RAM = 1'b1;
                case (b[1:0])
                    2'b00: bit_op(BIT_LD);    // LD2NR
                    2'b01: bit_op(BIT_LDC);   // LDC2NR
                    2'b10: bit_op(BIT_A2N);   // A2NR
                    2'b11: bit_op(BIT_S2N);   // S2NR
                endcase
            end else case (a)
                4'b1100, 4'b1101, 4'b1110, 4'b1111: begin
                    // SOR: a = opcode, b = source/destination
                    single_op;
                    case (b)
                        4'b0000: begin SRC_R = SRC_RAM;  WR_ACC = 1'b1; end   // SORA
                        4'b0010: SRC_R = SRC_RAM;                             // SORY
                        4'b0011: begin SRC_R = SRC_RAM;  WR_ST  = 1'b1; end   // SORS
                        4'b0100: begin SRC_R = SRC_ACC;  WR_RAM = 1'b1; end   // SOAR
                        4'b0110: begin SRC_R = SRC_D;    WR_RAM = 1'b1; end   // SODR
                        4'b0111: begin SRC_R = SRC_I;    WR_RAM = 1'b1; IMM = 1'b1; end // SOIR
                        4'b1000: begin SRC_R = SRC_ZERO; WR_RAM = 1'b1; end   // SOZR
                        4'b1001: begin SRC_R = SRC_D0E;  WR_RAM = 1'b1; end   // SOZER
                        4'b1010: begin SRC_R = SRC_DSE;  WR_RAM = 1'b1; end   // SOSER
                        4'b1011: begin SRC_R = SRC_RAM;  WR_RAM = 1'b1; end   // SORR
                        default: VALID = 1'b0;
                    endcase
                end
                // TOR2: a = R, S; destination RAM
                4'b0001: begin two_op; SRC_R = SRC_D;   SRC_S = SRC_ACC; WR_RAM = 1'b1; end             // TODAR
                4'b0010: begin two_op; SRC_R = SRC_ACC; SRC_S = SRC_I;   WR_RAM = 1'b1; IMM = 1'b1; end // TOAIR
                4'b0101: begin two_op; SRC_R = SRC_D;   SRC_S = SRC_I;   WR_RAM = 1'b1; IMM = 1'b1; end // TODIR
                4'b0110:
                    if (b == 4'b0011 || b == 4'b1001) begin
                        // CRCF / CRCR: RAM = check sum, ACC = polynomial.
                        // Defined only with B/W = 1 (word).
                        if (!I[15]) VALID = 1'b0;
                        FN    = (b == 4'b0011) ? FN_CRCF : FN_CRCR;
                        SRC_R = SRC_RAM; SRC_S = SRC_ACC;
                        WR_RAM = 1'b1; LD_FLAGS = 1'b1; LD_LINK = 1'b1;
                    end else begin
                        shift_op; SRC_U = SRC_RAM; WR_RAM = 1'b1;          // SHRR
                    end
                4'b0111:
                    if (b == 4'b1010) begin
                        SRC_R = SRC_STATUS; WR_RAM = 1'b1;                 // SVSTR
                    end else begin
                        shift_op; SRC_U = SRC_D; WR_RAM = 1'b1;            // SHDR
                    end
                4'b1000, 4'b1010, 4'b1011: begin
                    FN = FN_PRIO; LD_FLAGS = 1'b1;
                    case (b)
                        // PRT1: a = destination, b = source, mask = RAM
                        4'b0111, 4'b1001: begin
                            SRC_R = (b == 4'b0111) ? SRC_ACC : SRC_D;      // PRT1A, PR1D
                            SRC_S = SRC_RAM;
                            case (a)
                                4'b1000: WR_ACC = 1'b1;                    // PR1A
                                4'b1010: ;                                 // PR1Y
                                default: WR_RAM = 1'b1;                    // PR1R
                            endcase
                        end
                        // PRT2: a = mask, b = destination, source = RAM
                        4'b0000: begin prio_mask; SRC_R = SRC_RAM; WR_ACC = 1'b1; end // PR2A
                        4'b0010: begin prio_mask; SRC_R = SRC_RAM; end                // PR2Y
                        // PRT3: a = mask, b = source, destination = RAM
                        4'b0011: begin prio_mask; SRC_R = SRC_RAM; WR_RAM = 1'b1; end // PR3R
                        4'b0100: begin prio_mask; SRC_R = SRC_ACC; WR_RAM = 1'b1; end // PR3A
                        4'b0110: begin prio_mask; SRC_R = SRC_D;   WR_RAM = 1'b1; end // PR3D
                        default: VALID = 1'b0;
                    endcase
                end
                default: VALID = 1'b0;
            endcase

        // ===== quad 11: SONR, TONR, SHFTNR, BOR1, BONR, ROTNR, PRTNR, status
        2'b11:
            if (b == 4'b1101 || b == 4'b1110 || b == 4'b1111) begin
                // BOR1: set, reset or test a RAM bit, n = a
                SRC_R = SRC_RAM;
                case (b)
                    4'b1101: begin bit_op(BIT_SET); WR_RAM = 1'b1; end   // SETNR
                    4'b1110: begin bit_op(BIT_RST); WR_RAM = 1'b1; end   // RSTNR
                    default: bit_op(BIT_TST);                            // TSTNR
                endcase
            end else if (b == 4'b1100) begin
                // ROTNR and BONR: c selects the operation, n = a
                case (c)
                    5'b11000: begin FN = FN_ROT; SRC_U = SRC_D;   LD_FLAGS = 1'b1; end                // RTDY
                    5'b11001: begin FN = FN_ROT; SRC_U = SRC_D;   LD_FLAGS = 1'b1; WR_ACC = 1'b1; end // RTDA
                    5'b11100: begin FN = FN_ROT; SRC_U = SRC_ACC; LD_FLAGS = 1'b1; end                // RTAY
                    5'b11101: begin FN = FN_ROT; SRC_U = SRC_ACC; LD_FLAGS = 1'b1; WR_ACC = 1'b1; end // RTAA
                    5'b00000: begin SRC_R = SRC_ACC; bit_op(BIT_TST); end                  // TSTNA
                    5'b00001: begin SRC_R = SRC_ACC; bit_op(BIT_RST); WR_ACC = 1'b1; end   // RSTNA
                    5'b00010: begin SRC_R = SRC_ACC; bit_op(BIT_SET); WR_ACC = 1'b1; end   // SETNA
                    5'b00100: begin SRC_R = SRC_ACC; bit_op(BIT_A2N); WR_ACC = 1'b1; end   // A2NA
                    5'b00101: begin SRC_R = SRC_ACC; bit_op(BIT_S2N); WR_ACC = 1'b1; end   // S2NA
                    5'b00110: begin bit_op(BIT_LD);  WR_ACC = 1'b1; end                    // LD2NA
                    5'b00111: begin bit_op(BIT_LDC); WR_ACC = 1'b1; end                    // LDC2NA
                    5'b10000: begin SRC_R = SRC_D; bit_op(BIT_TST); end                    // TSTND
                    5'b10001: begin SRC_R = SRC_D; bit_op(BIT_RST); end                    // RSTND (to Y)
                    5'b10010: begin SRC_R = SRC_D; bit_op(BIT_SET); end                    // SETND (to Y)
                    5'b10100: begin SRC_R = SRC_D; bit_op(BIT_A2N); end                    // A2NDY
                    5'b10101: begin SRC_R = SRC_D; bit_op(BIT_S2N); end                    // S2NDY
                    5'b10110: bit_op(BIT_LD);                                              // LD2NY
                    5'b10111: bit_op(BIT_LDC);                                             // LDC2NY
                    default:  VALID = 1'b0;
                endcase
            end else case (a)
                4'b1100, 4'b1101, 4'b1110, 4'b1111: begin
                    // SONR: a = opcode, b = source, c = destination
                    single_op;
                    case (b)
                        4'b0100: SRC_R = SRC_ACC;                     // SOA
                        4'b0110: SRC_R = SRC_D;                       // SOD
                        4'b0111: begin SRC_R = SRC_I; IMM = 1'b1; end // SOI
                        4'b1000: SRC_R = SRC_ZERO;                    // SOZ
                        4'b1001: SRC_R = SRC_D0E;                     // SOZE
                        4'b1010: SRC_R = SRC_DSE;                     // SOSE
                        default: VALID = 1'b0;
                    endcase
                    nr_dest4;
                end
                // TONR: a = R, S; c = destination
                4'b0001: begin two_op; SRC_R = SRC_D;   SRC_S = SRC_ACC; nr_dest4; end             // TODA
                4'b0010: begin two_op; SRC_R = SRC_ACC; SRC_S = SRC_I;   nr_dest4; IMM = 1'b1; end // TOAI
                4'b0101: begin two_op; SRC_R = SRC_D;   SRC_S = SRC_I;   nr_dest4; IMM = 1'b1; end // TODI
                4'b0110: begin shift_op; SRC_U = SRC_ACC; nr_dest2; end                            // SHA
                4'b0111:
                    if (b == 4'b1010) begin
                        SRC_R = SRC_STATUS; nr_dest2;                                              // SVSTNR
                    end else begin
                        shift_op; SRC_U = SRC_D; nr_dest2;                                         // SHD
                    end
                4'b1000, 4'b1001, 4'b1010, 4'b1011:
                    if (b == 4'b1010) begin
                        // Status group: a = 1000 NOOP, 1001 TEST, 1010 RSTST, 1011 SETST.
                        // All four are defined only with B/W = 0.
                        if (I[15]) VALID = 1'b0;
                        case (a)
                            4'b1000: if (c != 5'b00000) VALID = 1'b0;                   // NOOP
                            4'b1001: begin TEST = 1'b1;                                 // TEST
                                           // c = 0000x0 .. 10110: CT codes 0-11, c[0] = 0
                                           if (c[0] || c[4:1] > 4'd11) VALID = 1'b0; end
                            4'b1010: begin ST_CLR = st_mask(c); SRC_R = SRC_ZERO;       // RSTST
                                           if (st_mask(c) == 8'h00) VALID = 1'b0; end
                            default: begin ST_SET = st_mask(c); SRC_R = SRC_ONES;       // SETST
                                           if (st_mask(c) == 8'h00) VALID = 1'b0; end
                        endcase
                    end else if (a != 4'b1001 && (b == 4'b0100 || b == 4'b0110)) begin
                        // PRTNR: a = mask, b = source, c = destination
                        FN = FN_PRIO; LD_FLAGS = 1'b1;
                        prio_mask;
                        SRC_R = (b == 4'b0100) ? SRC_ACC : SRC_D;   // PRTA, PRTD
                        nr_dest2;
                    end else
                        VALID = 1'b0;
                default: VALID = 1'b0;
            endcase
        endcase

        // An undefined instruction changes nothing.
        if (!VALID) begin
            IMM = 1'b0; TEST = 1'b0;
            WR_RAM = 1'b0; WR_ACC = 1'b0; WR_ST = 1'b0;
            LD_FLAGS = 1'b0; LD_LINK = 1'b0; ST_SET = 8'h00; ST_CLR = 8'h00;
        end
    end
endmodule
