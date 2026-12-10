// Am29C327 ALU operand unpacking: one floating-point operand in the selected
// format (IEEE, DEC D, DEC G, IBM) and its own precision is classified and
// normalized to value = M x 2^(E-55) with M[55] set. A single-precision
// operand is the most-significant word of its 64-bit register.
module am29327_unpack (
    input  wire [63:0]        w,
    input  wire               dbl,      // operand is double precision
    input  wire [1:0]         fmt,      // 0 IEEE, 1 DEC D, 2 DEC G, 3 IBM
    output reg  [2:0]         cls,      // 0 zero, 1 number, 2 infinity, 3 NAN, 4 DEC reserved
    output wire               sign,
    output reg  signed [13:0] E,
    output reg  [55:0]        M,
    output reg                snan,     // signalling NAN
    output reg  [51:0]        nanf,     // NAN fraction, double-precision aligned
    output reg  signed [13:0] texp,     // true exponent (field - bias)
    output wire [6:0]         ibme,     // IBM exponent field
    output wire [63:0]        ow        // the operand word at its own precision
);
    assign sign = w[63];
    assign ibme = w[62:56];
    assign ow   = dbl ? w : {32'd0, w[63:32]};

    reg [55:0]        raw;
    reg signed [13:0] eb;
    reg               norm;     // raw needs normalizing (denormal, IBM)
    reg [5:0]         lz;
    reg               found;
    integer           i;

    always @* begin
        cls  = 3'd1;
        snan = 1'b0;
        nanf = 52'd0;
        raw  = 56'd0;
        eb   = 14'sd0;
        norm = 1'b0;
        texp = 14'sd0;
        case (fmt)
        2'd0: if (!dbl) begin                                      // IEEE single
            texp = $signed({6'd0, w[62:55]}) - 14'sd127;
            if (w[62:55] == 8'hFF) begin
                cls  = (w[54:32] == 23'd0) ? 3'd2 : 3'd3;
                snan = ~w[54];
                nanf = {w[54:32], 29'd0};
            end else if (w[62:55] == 8'd0) begin
                if (w[54:32] == 23'd0) cls = 3'd0;
                raw  = {1'b0, w[54:32], 32'd0};
                eb   = -14'sd126;
                norm = 1'b1;
            end else begin
                raw = {1'b1, w[54:32], 32'd0};
                eb  = texp;
            end
        end else begin                                              // IEEE double
            texp = $signed({3'd0, w[62:52]}) - 14'sd1023;
            if (w[62:52] == 11'h7FF) begin
                cls  = (w[51:0] == 52'd0) ? 3'd2 : 3'd3;
                snan = ~w[51];
                nanf = w[51:0];
            end else if (w[62:52] == 11'd0) begin
                if (w[51:0] == 52'd0) cls = 3'd0;
                raw  = {1'b0, w[51:0], 3'd0};
                eb   = -14'sd1022;
                norm = 1'b1;
            end else begin
                raw = {1'b1, w[51:0], 3'd0};
                eb  = texp;
            end
        end
        2'd1, 2'd2: begin                                           // DEC F, D, G
            if (!dbl || fmt == 2'd1) begin
                texp = $signed({6'd0, w[62:55]}) - 14'sd128;
                raw  = dbl ? {1'b1, w[54:0]} : {1'b1, w[54:32], 32'd0};
                if (w[62:55] == 8'd0) cls = w[63] ? 3'd4 : 3'd0;
            end else begin
                texp = $signed({3'd0, w[62:52]}) - 14'sd1024;
                raw  = {1'b1, w[51:0], 3'd0};
                if (w[62:52] == 11'd0) cls = w[63] ? 3'd4 : 3'd0;
            end
            eb = texp - 14'sd1;
        end
        default: begin                                              // IBM
            texp = $signed({7'd0, w[62:56]}) - 14'sd64;
            raw  = dbl ? w[55:0] : {w[55:32], 32'd0};
            if (raw == 56'd0) cls = 3'd0;
            eb   = (texp <<< 2) - 14'sd1;
            norm = 1'b1;
        end
        endcase
        lz    = 6'd0;
        found = !norm;
        for (i = 55; i >= 0; i = i - 1)
            if (!found && raw[i]) begin
                lz    = 6'd55 - i[5:0];
                found = 1'b1;
            end
        M = raw << lz;
        E = eb - $signed({8'd0, lz});
    end
endmodule
