`default_nettype none
// Am29203 ALU shifter (Tables 3 and 4): F, F/2 or 2F onto the internal Y bus,
// with the SIO0/SIO3 shift pins. SIO0 carries the parity of F and SIO3 in the
// functions that do not shift.
module am29203_alu_shifter (
    input  wire [3:0] DST,
    input  wire       SPECIAL,
    input  wire       MSS,
    input  wire [3:0] F,
    input  wire       R3,
    input  wire       S3,
    input  wire       C3,
    input  wire       C4,
    input  wire       SIO0_in,
    input  wire       SIO3_in,
    output reg  [3:0] Y,
    output reg        SIO0_out,
    output reg        SIO0_oe,
    output reg        SIO3_out,
    output reg        SIO3_oe
);
    wire ovr    = C3 ^ C4;
    wire parity = ^{F, SIO3_in};

    always @* begin
        Y        = F;
        SIO0_out = F[0];  SIO0_oe = 1'b0;
        SIO3_out = F[3];  SIO3_oe = 1'b0;
        if (SPECIAL) begin
            case (DST)
                4'h0, 4'h2, 4'h6: begin           // multiply: log F/2 -> Y
                    Y       = {F[3], F[3:1]};
                    if (!MSS)          Y[3] = SIO3_in;
                    else if (DST == 0) Y[3] = C4;              // Note 1
                    else               Y[3] = F[3] ^ ovr;      // Note 2
                    SIO0_oe = 1'b1;                            // F0 out
                end
                4'h1: begin                          // BCD to binary: log F/2 -> Y
                    Y       = {SIO3_in, F[3:1]};
                    SIO0_oe = 1'b1;                            // F0 out
                end
                4'h9: begin                          // binary to BCD: log 2F -> Y
                    Y       = {F[2:0], SIO0_in};
                    SIO3_oe = 1'b1;                            // F3 out
                end
                4'h3, 4'h7: begin                    // decrement, BCD divide by two
                    SIO0_out = parity; SIO0_oe = 1'b1;
                end
                4'hB, 4'hD, 4'hF: begin              // BCD add / subtract: SIO3 LOW
                    SIO3_out = 1'b0; SIO3_oe = 1'b1;
                end
                4'h4: begin                          // increment: F -> Y
                    SIO0_out = parity; SIO0_oe = 1'b1;
                end
                4'h5: begin                          // sign/magnitude: F -> Y
                    if (MSS) Y[3] = S3 ^ F[3];                 // Note 3
                    SIO0_out = parity; SIO0_oe = 1'b1;
                end
                4'h8, 4'hE: begin                    // normalize / divide correction: F -> Y
                    SIO3_oe = 1'b1;                            // F3 out
                end
                4'hA, 4'hC: begin                    // first divide / divide: log 2F -> Y
                    Y       = {F[2:0], SIO0_in};
                    SIO3_oe = 1'b1;
                    if (MSS) SIO3_out = (DST == 4'hA) ? (R3 ^ F[3]) : !(R3 ^ F[3]);
                end
                default: ;
            endcase
        end else begin
            case (DST)
                4'h0, 4'h2: begin                    // arithmetic F/2 -> Y
                    Y       = MSS ? {F[3], SIO3_in, F[2:1]} : {SIO3_in, F[3:1]};
                    SIO0_oe = 1'b1;
                end
                4'h1, 4'h3: begin                    // logical F/2 -> Y
                    Y       = {SIO3_in, F[3:1]};
                    SIO0_oe = 1'b1;
                end
                4'h4, 4'h5, 4'h6, 4'h7: begin        // F -> Y, parity on SIO0
                    SIO0_out = parity; SIO0_oe = 1'b1;
                end
                4'h8, 4'hA: begin                    // arithmetic 2F -> Y
                    Y       = MSS ? {F[3], F[1:0], SIO0_in} : {F[2:0], SIO0_in};
                    SIO3_oe = 1'b1;
                    if (MSS) SIO3_out = F[2];
                end
                4'h9, 4'hB: begin                    // logical 2F -> Y
                    Y       = {F[2:0], SIO0_in};
                    SIO3_oe = 1'b1;
                end
                4'hE: begin                          // SIO0 -> Y0..Y3 (sign extend)
                    Y        = {4{SIO0_in}};
                    SIO3_out = SIO0_in; SIO3_oe = 1'b1;
                end
                default: begin                       // C, D, F: F -> Y
                    SIO3_oe = 1'b1;
                end
            endcase
        end
    end
endmodule
