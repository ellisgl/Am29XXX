`default_nettype none
// ALU and priority encoder. Per instruction (Instruction Manual, chapter 2)
// it forms R (up to 34 bits: w + 2 for the Booth steps), and tells the
// up/down shifter how to place R on Y and what fills the unselected bytes,
// the Q shifter what to do with Q, and the status mux which flags change.
//   YM:  0 pass, 1 down 1 (fill YF at the MSB), 2 up 1 (fill YF), 3 down 2
//   US:  unselected bytes from 0 B, 1 A, 2 Q, 3 status, 4 zero,
//        5 sign of the result, 6 none (Y is the full 32-bit R)
//   QM:  0 hold, 1 load R, 2 down 1 (fill QF[0]), 3 up 1 (fill QF[0]),
//        4 down 2 (fill QF), 5 bit 0 <- QF[0]
//   FE:  flag enables {S, M, L, Z, V, N, C}
//   ZM:  0 Z = (Y & ZSEL) == 0, 1 Z = ZV;  NM: 0 Y[MSB], 1 Y[31], 2 NV
module am29332_alu (
    input  wire [6:0]  OP,
    input  wire [1:0]  BWC,
    input  wire [31:0] BM,
    input  wire [4:0]  MSB,
    input  wire [31:0] A,
    input  wire [31:0] B,
    input  wire [31:0] Q,
    input  wire [31:0] STR,        // status register as read
    input  wire        CIN,        // macro/micro carry
    input  wire        LIN,        // macro/micro link
    input  wire        BOROW,
    input  wire [5:0]  POS,
    input  wire [31:0] FUN,        // funnel shifter output
    input  wire [31:0] FM,         // field mask at POS[4:0]
    input  wire [31:0] FM0,        // field mask at bit 0
    output reg  [33:0] R,
    output reg  [1:0]  YM,
    output reg         YF,
    output reg         YFULL,      // shift over 32 bits, no byte merge
    output reg  [2:0]  US,
    output reg  [2:0]  QM,
    output reg  [1:0]  QF,
    output reg  [6:0]  FE,
    output reg         FC, FV, FL, FMF, FS,
    output reg         ZM, ZV,
    output reg  [31:0] ZSEL,
    output reg  [1:0]  NM,
    output reg         NV,
    output reg         NCE,
    output reg  [7:0]  NCV,
    output reg         PRE,
    output reg  [4:0]  PRV,
    output reg         LDST,       // LDSTAT: selected bytes of R into status
    output reg  [1:0]  STB         // 1 set, 2 reset status bit POS[4:0]
);
    localparam C_ = 0, N_ = 1, V_ = 2, Z_ = 3, L_ = 4, M_ = 5, S_ = 6;

    wire nflag = STR[17], zflag = STR[19], mflag = STR[21], sflag = STR[22];
    wire [7:0] ncr = STR[31:24];
    wire [2:0] msn = {BWC, 1'b0} - 3'd1;      // 00 (4 bytes) gives 7        // most significant nibble

    // the field operand: A (or B) placed by the funnel shifter
    wire [31:0] xs   = FUN;
    wire [31:0] fsel = POS[5] ? FM0 : FM;

    reg  [31:0] x, aa, bb, corr, mask;
    reg  [32:0] sum;
    reg  [33:0] astar, bstar, fsum;
    reg         ci, sub, cmsb, cout, qb, esgn, fsgn;
    reg  [4:0]  prio;
    reg  [2:0]  boothsel;
    integer     k;

    // w-bit add of the masked operands; carry out of bit MSB, overflow
    task automatic addw(input [31:0] a1, input [31:0] b1, input c1);
        begin
            sum  = {1'b0, a1 & BM} + {1'b0, b1 & BM} + {32'd0, c1};
            cout = sum[MSB + 1];
            cmsb = a1[MSB] ^ b1[MSB] ^ sum[{1'b0, MSB}];
        end
    endtask

    // Appendix A nibble carries (add) over the full 32-bit operands
    function automatic [7:0] ncarry(input [31:0] a1, input [31:0] b1, input c1);
        reg [4:0] ab, t;
        reg       c, d, dp;
        integer   i;
        begin
            c = c1; dp = 1'b0;
            for (i = 0; i < 8; i = i + 1) begin
                ab = {1'b0, a1[4*i +: 4]} + {1'b0, b1[4*i +: 4]};
                t  = ab + {4'd0, c};
                d  = (t > 5'd9) || (ab == 5'd9 && dp && !c);
                ncarry[i] = d;
                dp = d;
                c  = t[4];
            end
        end
    endfunction

    // nibble borrows: complement of each binary inter-nibble carry
    function automatic [7:0] nborrow(input [31:0] a1, input [31:0] b1, input c1);
        /* verilator lint_off UNUSEDSIGNAL */
        reg [4:0] t;
        /* verilator lint_on UNUSEDSIGNAL */
        reg       c;
        integer   i;
        begin
            c = c1;
            for (i = 0; i < 8; i = i + 1) begin
                t = {1'b0, a1[4*i +: 4]} + {1'b0, b1[4*i +: 4]} + {4'd0, c};
                c = t[4];
                nborrow[i] = !c;
            end
        end
    endfunction

    // sign-extend the w-bit value v to 34 bits
    function automatic [33:0] sx34(input [31:0] v, input [4:0] m);
        begin
            sx34 = {2'b00, v & BM};
            if (v[m]) sx34 = sx34 | ~{2'b00, BM};
        end
    endfunction

    always @* begin
        R = 34'd0; YM = 2'd0; YF = 1'b0; YFULL = 1'b0; US = 3'd0; QM = 3'd0; QF = 2'd0;
        FE = 7'd0; FC = 1'b0; FV = 1'b0; FL = 1'b0; FMF = 1'b0; FS = 1'b0;
        ZM = 1'b0; ZV = 1'b0; ZSEL = BM; NM = 2'd0; NV = 1'b0;
        NCE = 1'b0; NCV = 8'd0; PRE = 1'b0; PRV = 5'd0; LDST = 1'b0; STB = 2'd0;
        x = 32'd0; aa = 32'd0; bb = 32'd0; ci = 1'b0; sub = 1'b0; corr = 32'd0; mask = 32'd0;
        sum = 33'd0; cout = 1'b0; cmsb = 1'b0; astar = 34'd0; bstar = 34'd0; fsum = 34'd0;
        qb = 1'b0; esgn = 1'b0; fsgn = 1'b0; prio = 5'd0; boothsel = 3'd0;
        case (OP)
            // ---- data movement ------------------------------------------
            7'h00, 7'h01: begin                         // ZERO-EXT
                R = {2'b00, OP[0] ? B : A}; US = 3'd4; FE[Z_] = 1; FE[N_] = 1;
            end
            7'h02, 7'h03: begin                         // SIGN-EXT
                R = {2'b00, OP[0] ? B : A}; US = 3'd5; FE[Z_] = 1; FE[N_] = 1;
                ZSEL = 32'hFFFFFFFF; NM = 2'd1;
            end
            7'h04: R = {2'b00, STR};                    // PASS-STAT
            7'h05: R = {2'b00, Q};                      // PASS-Q
            7'h06, 7'h07: begin                         // LOADQ
                R = {2'b00, OP[0] ? B : A}; US = 3'd2; QM = 3'd1; FE[Z_] = 1; FE[N_] = 1;
            end
            7'h0E: begin R = {2'b00, A}; US = 3'd0; FE[Z_] = 1; FE[N_] = 1; end   // MERGEA-B
            7'h0F: begin R = {2'b00, B}; US = 3'd1; FE[Z_] = 1; FE[N_] = 1; end   // MERGEB-A
            7'h1C, 7'h1D: begin                         // LDSTAT
                R = {2'b00, OP[0] ? B : A}; US = 3'd3; LDST = 1'b1;
                if (BWC == 2'd0 || BWC == 2'd3) FE[4:0] = 5'b11111;
            end
            // ---- logical -------------------------------------------------
            7'h08: begin R = {2'b00, ~A}; US = 3'd1; FE[Z_] = 1; FE[N_] = 1; end
            7'h09: begin R = {2'b00, ~B}; US = 3'd0; FE[Z_] = 1; FE[N_] = 1; end
            7'h3C: begin R = 34'd0; FE[Z_] = 1; FE[N_] = 1; ZM = 1; ZV = 1; NM = 2'd2; NV = 0; end
            7'h3D: begin R = {34{nflag}}; FE[Z_] = 1; ZM = 1; ZV = !nflag; end
            7'h3E: begin R = {2'b00, A | B}; FE[Z_] = 1; FE[N_] = 1; end
            7'h3F: begin R = {2'b00, A ^ B}; FE[Z_] = 1; FE[N_] = 1; end
            7'h40: begin R = {2'b00, A & B}; FE[Z_] = 1; FE[N_] = 1; end
            7'h41: begin R = {2'b00, ~(A ^ B)}; FE[Z_] = 1; FE[N_] = 1; end
            // ---- prioritize ----------------------------------------------
            7'h0C, 7'h0D: begin
                x = (OP[0] ? B : A) & BM;
                prio = 5'd0;
                if (x != 32'd0 && !x[MSB])
                    for (k = 0; k < 32; k = k + 1)
                        if (x[k] && k < MSB) prio = MSB - k[4:0];
                R = {29'd0, prio}; US = 3'd4;
                FE[Z_] = 1; ZM = 1; ZV = x == 32'd0;
                PRE = 1'b1; PRV = prio;
            end
            // ---- arithmetic ----------------------------------------------
            7'h0A, 7'h0B, 7'h10, 7'h11, 7'h12, 7'h13, 7'h14, 7'h15, 7'h16, 7'h17,
            7'h18, 7'h19, 7'h1A, 7'h1B, 7'h42, 7'h43, 7'h44, 7'h45, 7'h46, 7'h47: begin
                if (OP == 7'h0A || OP == 7'h0B) begin           // NEG
                    x = OP[0] ? B : A; aa = 32'd0; bb = ~x; ci = 1'b1; sub = 1'b1;
                    US = OP[0] ? 3'd0 : 3'd1;
                end else if (OP <= 7'h1B) begin                 // INCR / DECR
                    x = OP[0] ? B : A;
                    corr = (OP[3:2] == 2'b00) ? 32'd1 : (OP[3:2] == 2'b01) ? 32'd2 : 32'd4;
                    aa = x;
                    if (OP[1]) begin bb = corr; ci = 1'b0; end
                    else begin bb = ~corr; ci = 1'b1; sub = 1'b1; end
                    US = OP[0] ? 3'd0 : 3'd1;
                end else begin
                    case (OP)
                        7'h42: begin aa = A; bb = B; ci = 1'b0; end
                        7'h43: begin aa = A; bb = B; ci = CIN; end
                        7'h44: begin aa = A; bb = ~B; ci = 1'b1; sub = 1'b1; end
                        7'h45: begin aa = A; bb = ~B; ci = CIN ^ BOROW; sub = 1'b1; end
                        7'h46: begin aa = B; bb = ~A; ci = 1'b1; sub = 1'b1; end
                        default: begin aa = B; bb = ~A; ci = CIN ^ BOROW; sub = 1'b1; end
                    endcase
                end
                addw(aa, bb, ci);
                R = {1'b0, sum};
                FE[C_] = 1; FE[V_] = 1; FE[Z_] = 1; FE[N_] = 1;
                FC = (OP == 7'h42 || OP == 7'h43) ? cout : cout ^ BOROW;
                FV = cmsb ^ cout;
                NCE = 1'b1;
                NCV = sub ? nborrow(aa, bb, ci) : ncarry(aa, bb, ci);
            end
            7'h48, 7'h49, 7'h4A, 7'h4B: begin                   // SUM-CORR / DIFF-CORR
                x = (OP[0]) ? B : A;
                for (k = 0; k < 8; k = k + 1)
                    corr[4*k +: 4] = ncr[k] ? 4'd6 : 4'd0;
                if (!OP[1]) begin addw(x, corr, 1'b0); FC = ncr[msn]; end
                else begin addw(x, ~corr, 1'b1); FC = !(ncr[msn] ^ BOROW); end
                R = {1'b0, sum};
                US = OP[0] ? 3'd0 : 3'd1;
                FE[C_] = 1; FE[V_] = 1; FE[Z_] = 1; FE[N_] = 1;
                FV = ncr[msn] ^ ncr[msn - 3'd1];
            end
            // ---- single-bit shifts ---------------------------------------
            7'h20, 7'h21, 7'h22, 7'h23, 7'h24, 7'h25, 7'h26, 7'h27,
            7'h28, 7'h29, 7'h2A, 7'h2B, 7'h2C, 7'h2D, 7'h2E, 7'h2F: begin
                x = OP[0] ? B : A;
                R = {2'b00, x}; YM = 2'd1; US = OP[0] ? 3'd0 : 3'd1;
                case (OP[3:2])
                    2'd0: YF = 1'b0;
                    2'd1: YF = 1'b1;
                    2'd2: YF = LIN;
                    default: YF = nflag;
                endcase
                FE[Z_] = 1; FE[N_] = 1; FE[L_] = 1;
                if (OP[3:2] == 2'd0) begin NM = 2'd2; NV = 1'b0; end
                if (OP[3:2] == 2'd1) begin NM = 2'd2; NV = 1'b1; end
                if (OP[1]) begin QM = 3'd2; QF = {1'b0, x[0]}; FL = Q[0]; end
                else FL = x[0];
            end
            7'h30, 7'h31, 7'h32, 7'h33, 7'h34, 7'h35, 7'h36, 7'h37,
            7'h38, 7'h39, 7'h3A, 7'h3B: begin
                x = OP[0] ? B : A;
                R = {2'b00, x}; YM = 2'd2; US = OP[0] ? 3'd0 : 3'd1;
                case (OP[3:2])
                    2'd0: fsgn = 1'b0;
                    2'd1: fsgn = 1'b1;
                    default: fsgn = LIN;
                endcase
                if (OP[1]) begin YF = Q[MSB]; QM = 3'd3; QF = {1'b0, fsgn}; end
                else YF = fsgn;
                FE[Z_] = 1; FE[N_] = 1; FE[L_] = 1; FE[V_] = 1;
                FL = x[MSB]; FV = x[MSB] ^ x[MSB - 1];
            end
            // ---- multiply ------------------------------------------------
            7'h5B, 7'h5C, 7'h5E, 7'h5F: begin
                astar = (OP == 7'h5E || OP == 7'h5F) ? sx34(A, MSB) : {2'b00, A & BM};
                if (OP == 7'h5B || OP == 7'h5F) begin
                    bstar = 34'd0;
                    case (Q[1:0])
                        2'b00: fsum = 34'd0;
                        2'b01: fsum = astar;
                        2'b10: fsum = 34'd0 - (astar << 1);
                        default: fsum = 34'd0 - astar;
                    endcase
                end else begin
                    bstar = sx34(B, MSB);
                    boothsel = {Q[1:0], mflag};
                    case (boothsel)
                        3'b001, 3'b010: fsum = bstar + astar;
                        3'b101, 3'b110: fsum = bstar - astar;
                        3'b011: fsum = bstar + (astar << 1);
                        3'b100: fsum = bstar - (astar << 1);
                        default: fsum = bstar;
                    endcase
                end
                R = fsum; YM = 2'd3; US = 3'd0;
                QM = 3'd4; QF = fsum[1:0];
                FE[M_] = 1; FMF = Q[1];
            end
            7'h5D: begin                                          // UMULLAST
                if (mflag) begin addw(A, B, 1'b0); R = {1'b0, sum}; end
                else R = {2'b00, B};
                FE[Z_] = 1;
            end
            // ---- divide --------------------------------------------------
            7'h4E, 7'h4F: begin                                   // S/UDIVFIRST
                R = {2'b00, B}; YM = 2'd2; YF = Q[MSB];
                FE[Z_] = 1; FE[N_] = 1; FE[L_] = 1; FE[M_] = 1; FE[S_] = 1;
                FL = B[MSB];
                QM = 3'd3;
                if (OP == 7'h4E) begin
                    qb = !(A[MSB] ^ B[MSB]);
                    QF = {1'b0, qb}; FMF = qb; FS = B[MSB];
                end else begin
                    QF = 2'd0; FMF = 1'b1; FS = 1'b0;
                end
            end
            7'h50, 7'h51, 7'h54, 7'h55, 7'h53, 7'h57: begin       // w-bit divide steps
                addw(B, mflag ? ~A : A, (OP == 7'h53 || OP == 7'h57) ? CIN : mflag);
                fsgn = sum[{1'b0, MSB}];
                esgn = sflag ^ mflag ^ cout;
                FE[C_] = 1; FC = cout; FE[Z_] = 1;
                R = {1'b0, sum};
                case (OP)
                    7'h50: begin                                  // SDIVSTEP
                        qb = !(A[MSB] ^ fsgn);
                        YM = 2'd2; YF = Q[MSB]; QM = 3'd3; QF = {1'b0, qb};
                        FE[M_] = 1; FMF = qb; FE[L_] = 1; FL = fsgn; FE[N_] = 1;
                    end
                    7'h51: begin                                  // SDIVLAST1
                        QM = 3'd3; QF = 2'd1;
                        FE[M_] = 1; FMF = !(fsgn ^ A[MSB]); FE[N_] = 1;
                    end
                    7'h54: begin                                  // UDIVSTEP
                        qb = !esgn;
                        YM = 2'd2; YF = Q[MSB]; QM = 3'd3; QF = {1'b0, qb};
                        FE[M_] = 1; FMF = qb; FE[L_] = 1; FL = fsgn; FE[S_] = 1; FS = fsgn;
                    end
                    7'h55: begin                                  // UDIVLAST
                        qb = !esgn;
                        QM = 3'd3; QF = {1'b0, qb};
                        FE[M_] = 1; FMF = qb; FE[S_] = 1; FS = 1'b0;
                        FE[N_] = 1; NM = 2'd2; NV = esgn;
                    end
                    7'h53: begin                                  // MPSDIVSTEP3
                        qb = !(A[MSB] ^ fsgn);
                        YM = 2'd2; YF = LIN; QM = 3'd5; QF = {1'b0, qb};
                        FE[M_] = 1; FMF = qb; FE[L_] = 1; FL = fsgn;
                    end
                    default: begin                                // MPUDIVSTP3
                        qb = !esgn;
                        YM = 2'd2; YF = LIN; QM = 3'd5; QF = {1'b0, qb};
                        FE[M_] = 1; FMF = qb; FE[L_] = 1; FL = fsgn; FE[S_] = 1; FS = fsgn;
                    end
                endcase
            end
            7'h52, 7'h56: begin                                   // MPDIVSTEP1 / 2
                sum = {1'b0, B} + {1'b0, mflag ? ~A : A} + {32'd0, (OP == 7'h56) ? CIN : mflag};
                R = {1'b0, sum}; YM = 2'd2; YFULL = 1'b1; US = 3'd6;
                YF = (OP == 7'h52) ? Q[MSB] : LIN;
                if (OP == 7'h52) begin QM = 3'd3; QF = 2'd0; end
                FE[C_] = 1; FC = sum[32]; FE[L_] = 1; FL = sum[31]; FE[Z_] = 1;
                ZSEL = 32'hFFFFFFFF;
            end
            7'h5A: begin                                          // SDIVLAST2
                if (Q[MSB] ^ sflag) addw(B, ~A, 1'b1);
                else addw(B, A, 1'b0);
                R = {1'b0, sum};
                FE[Z_] = 1; ZM = 1; ZV = sflag && ((sum[31:0] & BM) == 32'd0);
            end
            7'h58: begin                                          // REMCORR
                if (zflag ^ nflag ^ sflag) begin
                    if (!mflag) addw(B, A, 1'b0); else addw(B, ~A, 1'b1);
                end else addw(B, 32'd0, 1'b0);
                R = {1'b0, sum}; FE[C_] = 1; FC = cout;
            end
            7'h59: begin                                          // QUOCORR
                if (zflag ^ nflag ^ sflag) begin
                    if (!mflag) addw(B, 32'hFFFFFFFF, 1'b0); else addw(B, 32'd1, 1'b0);
                end else addw(B, 32'd0, 1'b0);
                R = {1'b0, sum}; FE[C_] = 1; FC = cout; FE[V_] = 1; FV = cmsb ^ cout;
            end
            // ---- format 2 ------------------------------------------------
            7'h60, 7'h61, 7'h62, 7'h63, 7'h64, 7'h65: begin       // N-bit shifts, rotates
                R = {2'b00, FUN}; US = 3'd6;
                FE[Z_] = 1; FE[N_] = 1; ZSEL = 32'hFFFFFFFF; NM = 2'd1;
            end
            7'h66, 7'h67, 7'h7E: begin                            // EXTBIT
                x = (OP == 7'h66) ? A : (OP == 7'h67) ? B : STR;
                R = {33'd0, x[POS[4:0]] ^ POS[5]}; US = 3'd6;
                FE[Z_] = 1; ZSEL = 32'hFFFFFFFF; FE[L_] = 1; FL = R[0];
            end
            7'h68, 7'h69, 7'h6A, 7'h6B: begin                     // SETBIT / RSTBIT
                x = OP[0] ? B : A;
                mask = 32'd1 << POS[4:0];
                R = {2'b00, OP[1] ? (x & ~mask) : (x | mask)}; US = 3'd6;
                FE[Z_] = 1; ZM = 1; ZV = OP[1]; FE[N_] = 1; NM = 2'd1;
            end
            7'h6C, 7'h6D: begin                                   // SETBIT-/RSTBIT-STAT
                STB = OP[0] ? 2'd2 : 2'd1; US = 3'd6;               // Y is the new status
            end
            7'h6E, 7'h6F, 7'h71, 7'h73, 7'h75, 7'h77, 7'h79: begin   // aligned fields
                case (OP)
                    7'h6E: x = ~B;
                    7'h6F: x = B;
                    7'h71: x = ~A;
                    7'h73: x = A;
                    7'h75: x = A | B;
                    7'h77: x = A ^ B;
                    default: x = A & B;
                endcase
                R = {2'b00, (x & FM) | (B & ~FM)}; US = 3'd6;
                FE[Z_] = 1; FE[N_] = 1; ZSEL = FM; NM = 2'd1;
            end
            7'h70, 7'h72, 7'h74, 7'h76, 7'h78, 7'h7A, 7'h7B: begin   // non-aligned fields
                case (OP)
                    7'h70: x = ~xs;
                    7'h74: x = xs | B;
                    7'h76: x = xs ^ B;
                    7'h78: x = xs & B;
                    default: x = xs;
                endcase
                mask = (OP == 7'h7A || OP == 7'h7B) ? 32'd0 : B;
                R = {2'b00, (x & fsel) | (mask & ~fsel)}; US = 3'd6;
                FE[Z_] = 1; FE[N_] = 1; ZSEL = fsel; NM = 2'd1;
            end
            7'h7C, 7'h7D: begin                                   // EXTF-AB / -BA
                R = {2'b00, FUN & FM0}; US = 3'd6;
                FE[Z_] = 1; FE[N_] = 1; ZSEL = 32'hFFFFFFFF; NM = 2'd1;
            end
            7'h7F: begin                                          // PASS-MASK
                R = {2'b00, POS[5] ? ~FM : FM}; US = 3'd6;
            end
            default: R = {2'b00, B};                              // undefined opcodes
        endcase
    end
endmodule
