`default_nettype none
// 64-bit funnel shifter: the most significant 32 bits of {HI, LO} shifted
// up by 0-31. The operands are placed for each format-2 instruction:
//   upshift by p        {X, 0} << p
//   downshift by k      {fill, X} << (32 - k)
//   rotate up by n      {X, X} << n;  rotate down by k  {X, X} << (32 - k)
//   EXTF-AB / -BA       the 64-bit rotate's low word
// For p = -k, POS[4:0] is already 32 - k (mod 32), so every shift amount
// is POS[4:0].
module am29332_funnel_shifter (
    input  wire [6:0]  OP,
    input  wire [31:0] A,
    input  wire [31:0] B,
    input  wire [5:0]  POS,
    output wire [31:0] F
);
    wire        neg = POS[5];
    wire        use_b = OP == 7'h61 || OP == 7'h63 || OP == 7'h65 || OP == 7'h7B;
    wire [31:0] x = use_b ? B : A;
    wire        sign_fill = (OP == 7'h60 || OP == 7'h61) && x[31];
    reg  [31:0] hi, lo;
    reg  [4:0]  n;
    always @* begin
        if (OP == 7'h64 || OP == 7'h65) begin          // NBROT: rotate up by P4-P0
            hi = x; lo = x; n = POS[4:0];
        end else if (OP == 7'h7C || OP == 7'h7D) begin  // 64-bit rotate, low word
            if (!POS[5]) begin                           // k = p (0-31)
                hi = (OP == 7'h7C) ? B : A; lo = (OP == 7'h7C) ? A : B; n = POS[4:0];
            end else begin                               // k = p + 64 (32-63)
                hi = (OP == 7'h7C) ? A : B; lo = (OP == 7'h7C) ? B : A; n = POS[4:0];
            end
        end else if (OP >= 7'h60 && OP <= 7'h63) begin  // N-bit shifts
            if (!neg) begin hi = x; lo = 32'd0; n = POS[4:0]; end
            else begin hi = {32{sign_fill}}; lo = x; n = POS[4:0]; end
        end else begin                                   // field operations
            if (!neg) begin hi = x; lo = 32'd0; n = POS[4:0]; end
            else begin hi = x; lo = x; n = POS[4:0]; end
        end
    end
    /* verilator lint_off UNUSEDSIGNAL */
    wire [63:0] sh = {hi, lo} << n;
    /* verilator lint_on UNUSEDSIGNAL */
    assign F = sh[63:32];
endmodule
