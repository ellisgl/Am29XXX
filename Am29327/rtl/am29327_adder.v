// Am29C327 ALU floating-point adder. Adds two normalized operands
// (value = sig x 2^(E-111), sig[111] set) exactly enough for one final
// rounding: the smaller operand is aligned inside a 116-bit window with two
// guard bits and a sticky bit, and the sum is renormalized into a 128-bit frame
// (value = F x 2^(E-127), F[127] set).
module am29327_adder (
    input  wire               as,
    input  wire signed [13:0] ae,
    input  wire [111:0]       am,
    input  wire               az,
    input  wire               bs,
    input  wire signed [13:0] be,
    input  wire [111:0]       bm,
    input  wire               bz,
    output reg                s,
    output reg  signed [13:0] E,
    output reg  [127:0]       F,
    output reg                z         // exact zero (sign chosen by the caller)
);
    reg               swap, hs, ls;
    reg signed [13:0] he, d;
    reg [111:0]       hm, lm;
    reg [243:0]       ext;
    reg [115:0]       wa, wb;
    reg [116:0]       sum;
    reg [6:0]         sh, lz;
    reg               found;
    integer           i;

    always @* begin
        swap = (be > ae);
        hs = swap ? bs : as;   he = swap ? be : ae;   hm = swap ? bm : am;
        ls = swap ? as : bs;                          lm = swap ? am : bm;
        d  = swap ? be - ae : ae - be;
        sh = (d > 14'sd127) ? 7'd127 : d[6:0];
        ext = {1'b0, lm, 3'd0, 128'd0} >> sh;
        wa  = {1'b0, hm, 3'd0};
        wb  = {ext[243:129], ext[128] | (|ext[127:0])};
        sum = (hs ^ ls) ? {1'b0, wa} - {1'b0, wb} : {1'b0, wa} + {1'b0, wb};
        s   = hs;
        if (sum[116]) begin                          // |low| > |high| (equal exponents)
            sum = -sum;
            s   = ls;
        end
        lz    = 7'd0;
        found = 1'b0;
        for (i = 115; i >= 0; i = i - 1)
            if (!found && sum[i]) begin
                lz    = 7'd115 - i[6:0];
                found = 1'b1;
            end
        F = {sum[115:0] << lz, 12'd0};
        E = he + 14'sd1 - $signed({7'd0, lz});
        z = (sum[115:0] == 116'd0);
        if (az && !bz) begin
            s = bs;   E = be;   F = {bm, 16'd0};   z = 1'b0;
        end else if (bz && !az) begin
            s = as;   E = ae;   F = {am, 16'd0};   z = 1'b0;
        end else if (az && bz)
            z = 1'b1;
    end
endmodule
