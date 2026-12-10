// Am29C327 ALU result stage: picks the special word or the rounded value,
// applies the output sign-change block (Table 2-4) and assembles the seven
// status bits (Table 6: SIGN, FLAG6 .. FLAG1).
module am29327_result (
    input  wire        fin,            // final word from the operation stage
    input  wire [63:0] fw,
    input  wire [6:0]  ffl,
    input  wire        spec,
    input  wire [63:0] sw,
    input  wire [63:0] pr,             // rounded value
    input  wire        pfx, pfu, pfv, pfr,
    input  wire        fx, fv, fr, fi,
    input  wire [3:0]  cmp,
    input  wire        W,
    input  wire [4:0]  op,
    input  wire        isint,
    input  wire [1:0]  fmt,            // primary format (flag organization)
    input  wire [1:0]  rfmt,           // result format
    input  wire        dbl,
    input  wire [1:0]  sf, sq,
    input  wire        sgnP, sgnT,     // operand signs before any change
    output reg  [63:0] Y,
    output reg  [6:0]  fl
);
    reg [63:0] r;
    reg        x, u, v, rr, s0, ns, zero, resv;
    reg [4:0]  row;                    // X U V R I reported

    always @* begin
        r  = spec ? sw : pr;
        x  = fx | (!spec & pfx);
        u  = !spec & pfu;
        v  = fv | (!spec & pfv);
        rr = fr | (!spec & pfr);
        if (!isint && (op == 5'd4 || op == 5'd5)) begin   // max/min discard rounding flags
            x = fx;  u = 1'b0;  v = fv;  rr = fr;
        end
        s0 = dbl ? r[63] : r[31];
        if ((op == 5'd0 || op == 5'd4 || op == 5'd5) && sq[1])
            ns = sq[0] ? sgnT : sgnP;
        else
            ns = (sf == 2'd0) ? s0 : (sf == 2'd1) ? !s0 : sf[0];
        case (rfmt)
            2'd0: begin zero = dbl ? (r[62:0] == 63'd0) : (r[30:0] == 31'd0); resv = 1'b0; end
            2'd1: begin zero = (dbl ? r[62:55] == 8'd0 : r[30:23] == 8'd0) && !s0; resv = (dbl ? r[62:55] == 8'd0 : r[30:23] == 8'd0) && s0; end
            2'd2: begin zero = (dbl ? r[62:52] == 11'd0 : r[30:23] == 8'd0) && !s0; resv = (dbl ? r[62:52] == 11'd0 : r[30:23] == 8'd0) && s0; end
            default: begin zero = dbl ? (r[55:0] == 56'd0) : (r[23:0] == 24'd0); resv = 1'b0; end
        endcase
        if (!isint && !resv && !(rfmt != 2'd0 && zero)) begin
            if (dbl) r[63] = ns;
            else     r[31] = ns;
        end
        // zero class of the final word
        case (rfmt)
            2'd0:    zero = dbl ? (r[62:0] == 63'd0) : (r[30:0] == 31'd0);
            2'd1:    zero = (dbl ? r[62:55] == 8'd0 : r[30:23] == 8'd0) && !(dbl ? r[63] : r[31]);
            2'd2:    zero = (dbl ? r[62:52] == 11'd0 : r[30:23] == 8'd0) && !(dbl ? r[63] : r[31]);
            default: zero = dbl ? (r[55:0] == 56'd0) : (r[23:0] == 24'd0);
        endcase
        case ({fmt, op[3:0]})
            {2'd0, 4'd0}, {2'd0, 4'd1}, {2'd0, 4'd2}, {2'd0, 4'd11}, {2'd0, 4'd12}: row = 5'b11111;
            {2'd0, 4'd8}, {2'd0, 4'd10}: row = 5'b01111;
            {2'd0, 4'd9}: row = 5'b10111;
            {2'd1, 4'd0}: row = 5'b10110;
            {2'd2, 4'd0}, {2'd1, 4'd1}, {2'd1, 4'd2}, {2'd2, 4'd1}, {2'd2, 4'd2}: row = 5'b11110;
            {2'd1, 4'd8}, {2'd2, 4'd8}: row = 5'b01110;
            {2'd1, 4'd9}, {2'd2, 4'd9}: row = 5'b10110;
            {2'd1, 4'd10}, {2'd2, 4'd10}: row = 5'b01111;
            {2'd1, 4'd11}, {2'd2, 4'd11}, {2'd1, 4'd12}, {2'd2, 4'd12}, {2'd3, 4'd12}: row = 5'b11111;
            {2'd3, 4'd0}, {2'd3, 4'd9}: row = 5'b10100;
            {2'd3, 4'd1}, {2'd3, 4'd2}: row = 5'b11100;
            {2'd3, 4'd8}: row = 5'b01100;
            {2'd3, 4'd10}: row = 5'b00101;
            {2'd3, 4'd11}: row = 5'b11110;
            default: row = 5'b00000;
        endcase
        fl = 7'd0;
        if (fin) begin
            Y  = fw;
            fl = ffl;
        end else begin
            Y = dbl ? r : {r[31:0], r[31:0]};
            fl[6] = dbl ? r[63] : r[31];
            if (isint) begin                              // integer to floating-point
                fl[5] = zero;
                fl[4] = x;
                if (op == 5'd7) begin
                    fl[3] = u;  fl[2] = v;  fl[1] = rr;
                end
            end else if (op == 5'd3) begin
                fl[5:3] = cmp[3:1];
                if (fmt != 2'd3) begin fl[2] = cmp[0]; fl[1] = rr; end
                if (fmt == 2'd0) fl[0] = fi;
            end else if (op == 5'd4 || op == 5'd5) begin
                fl[5] = zero;
                fl[3] = W;
                if (fmt != 2'd3) fl[1] = rr;
                if (fmt == 2'd0) fl[0] = fi;
            end else begin
                fl[5] = zero;
                fl[4:0] = row & {x, u, v, rr, fi};
            end
        end
    end
endmodule
