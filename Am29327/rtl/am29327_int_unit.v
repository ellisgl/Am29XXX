// Am29C327 ALU integer operations: P, P+T, P*Q, compare, max/min, logical,
// shifts and funnel shift, in 32 or 64 bits (S/DF), with their sign-change
// fields and flags. Operands are sign-extended from their own precision.
module am29327_int_unit (
    /* verilator lint_off UNUSEDSIGNAL */
    input  wire [13:0]  I,            // (I5 is decoded by the caller)
    /* verilator lint_on UNUSEDSIGNAL */
    input  wire [2:0]   rm,
    input  wire         dbl,          // 64-bit result
    input  wire         M11, M12, M13,
    input  wire [63:0]  P, Q, T,      // sign-extended operand values
    input  wire [127:0] prod,         // |P| x |Q| (or the unsigned product)
    input  wire         pneg,         // the product is negative
    output reg  [63:0]  w,            // result word (32-bit results in both halves)
    output reg  [6:0]   fl            // SIGN, FLAG6 .. FLAG1
);
    // v with sign-change code c: 0 v, 1 -v, 2 |v|, 3 -|v|
    function signed [67:0] chs;
        input signed [67:0] v;
        input [1:0]         c;
        case (c)
            2'd0: chs = v;
            2'd1: chs = -v;
            2'd2: chs = v[67] ? -v : v;
            default: chs = v[67] ? v : -v;
        endcase
    endfunction

    function fits;                    // v in n-bit two's complement
        input signed [67:0] v;
        input               d;
        fits = d ? (v >= -(68'sd1 <<< 63) && v < (68'sd1 <<< 63))
                 : (v >= -(68'sd1 <<< 31) && v < (68'sd1 <<< 31));
    endfunction

    wire [4:0] op = I[4:0];
    wire [1:0] sp = I[13:12], sq = I[11:10], st = I[9:8], sf = I[7:6];

    reg signed [67:0]  pv, qv, tv, v;
    /* verilator lint_off UNUSEDSIGNAL */
    reg signed [67:0]  ref_;         // only its sign is used
    reg [64:0]         csum;         // only the carry is used
    reg [255:0]        fun;
    reg signed [67:0]  pa, ta;       // only the low 64 bits are added
    /* verilator lint_on UNUSEDSIGNAL */
    reg [63:0]         res, a, c, an, cn;
    reg                ca, cc, vf, cf, takep, up, g, sticky, ovf, isd;
    reg [128:0]        mag, rest;
    reg [128:0]        mq;
    reg [6:0]          sh;
    reg [7:0]          fsh;
    reg [127:0]        cat;
    reg signed [130:0] wide;
    reg signed [67:0]  qn;

    always @* begin
        pv = {{4{P[63]}}, P};
        qv = {{4{Q[63]}}, Q};
        tv = {{4{T[63]}}, T};
        vf = 1'b0;  cf = 1'b0;  takep = 1'b0;
        res = 64'd0;
        v   = 68'sd0;
        fl  = 7'd0;
        a = 64'd0;  c = 64'd0;  an = 64'd0;  cn = 64'd0;  ca = 1'b0;  cc = 1'b0;  csum = 65'd0;
        mag = 129'd0;  rest = 129'd0;  mq = 129'd0;  up = 1'b0;  g = 1'b0;  sticky = 1'b0;  ovf = 1'b0;
        pa = 68'sd0;  ta = 68'sd0;
        sh = 7'd0;  fsh = 8'd0;  cat = 128'd0;  fun = 256'd0;  wide = 131'sd0;  qn = 68'sd0;  ref_ = 68'sd0;
        isd = dbl;
        case (op)
        5'd0: begin
            v = chs(pv, sp);
            ref_ = (sq == 2'd2) ? pv : tv;
            if (sq[1])
                v = ref_[67] ? chs(v, 2'd3) : chs(v, 2'd2);
            else
                v = chs(v, sf);
            vf   = !fits(v, isd);
            res = v[63:0];
        end
        5'd1, 5'd3: begin
            // carry: the n-bit sum of the two (possibly complemented) terms
            pa = sp[1] ? chs(pv, 2'd2) : pv;
            ta = st[1] ? chs(tv, 2'd2) : tv;
            a  = pa[63:0];
            c  = ta[63:0];
            ca = sp[0];
            cc = st[0];
            an = ca ? ~a : a;
            cn = cc ? ~c : c;
            if (isd) begin
                csum = {1'b0, an} + {1'b0, cn} + {64'd0, ca} + {64'd0, cc};
                cf    = csum[64];
            end else begin
                csum = {33'd0, an[31:0]} + {33'd0, cn[31:0]} + {64'd0, ca} + {64'd0, cc};
                cf    = csum[32];
            end
            v = chs(pv, sp) + chs(tv, st);
            if (op == 5'd1)
                v = chs(v, sf);
            vf   = !fits(v, isd);
            res = v[63:0];
        end
        5'd2: begin
            mag = {prod, 1'b0} >> !M12;                  // format adjust: shift left one
            if (M13) begin                               // most-significant half, rounded
                rest = isd ? mag << 65 : mag << 97;      // bits below the half
                mq   = isd ? mag >> 64 : mag >> 32;
                g    = rest[128];
                sticky = |rest[127:0];
                case (rm)
                    3'd0: up = g & (sticky | mq[0]);
                    3'd1: up = pneg & (g | sticky);
                    3'd2: up = !pneg & (g | sticky);
                    3'd4: up = g;
                    3'd5: up = g | sticky;
                    default: up = 1'b0;
                endcase
                mq = mq + {128'd0, up};
            end else
                mq = mag;
            // range: signed n bits (M11) or unsigned n bits
            if (M11)
                ovf = pneg ? (mq > (isd ? {65'd0, 64'h8000000000000000} : {97'd0, 32'h80000000}))
                           : (mq > (isd ? {65'd0, 64'h7FFFFFFFFFFFFFFF} : {97'd0, 32'h7FFFFFFF}));
            else
                ovf = (pneg && mq != 129'd0) || (isd ? |mq[128:64] : |mq[128:32]);
            vf   = ovf;
            res = pneg ? (~mq[63:0] + 64'd1) : mq[63:0];
        end
        5'd4, 5'd5: begin
            takep = (chs(pv, sp) >= -chs(tv, st));
            if (op == 5'd4)
                v = takep ? chs(pv, sp) : -chs(tv, st);
            else
                v = takep ? -chs(pv, sp) : chs(tv, st);
            ref_ = (sq == 2'd2) ? pv : tv;
            if (sq[1])
                v = ref_[67] ? chs(v, 2'd3) : chs(v, 2'd2);
            else
                v = chs(v, sf);
            res = v[63:0];
        end
        5'd16: res = P | T;
        5'd17: res = P & T;
        5'd18: res = P ^ T;
        5'd19, 5'd20: begin
            a  = isd ? P : {32'd0, P[31:0]};
            qn = -qv;
            if (!qv[67]) begin
                sh  = (qv > (isd ? 68'sd64 : 68'sd32)) ? (isd ? 7'd64 : 7'd32) : qv[6:0];
                res = a << sh;
                if (!isd)
                    res = {32'd0, res[31:0]};
                wide = isd ? $signed({{67{P[63]}}, P}) <<< sh : $signed({{99{P[31]}}, P[31:0]}) <<< sh;
                if (op == 5'd20)
                    vf = isd ? (wide != $signed({{67{res[63]}}, res})) : (wide != $signed({{99{res[31]}}, res[31:0]}));
            end else begin
                sh = (qn > (isd ? 68'sd64 : 68'sd32)) ? (isd ? 7'd64 : 7'd32) : qn[6:0];
                if (op == 5'd19)
                    res = a >> sh;
                else if (isd)
                    res = $signed(P) >>> sh;
                else
                    res = {32'd0, 32'($signed(P[31:0]) >>> sh)};
            end
        end
        5'd21: begin
            cat = isd ? {P, T} : {64'd0, P[31:0], T[31:0]};
            qn  = -qv;
            if (!qv[67]) begin
                fsh = (qv > (isd ? 68'sd128 : 68'sd64)) ? (isd ? 8'd128 : 8'd64) : qv[7:0];
                fun = {128'd0, cat} << fsh;
                res = isd ? fun[127:64] : {32'd0, fun[63:32]};
            end else begin
                fsh = (qn > (isd ? 68'sd128 : 68'sd64)) ? (isd ? 8'd128 : 8'd64) : qn[7:0];
                fun = {128'd0, cat} >> fsh;
                res = isd ? fun[63:0] : {32'd0, fun[31:0]};
            end
        end
        default: res = 64'd0;
        endcase
        if (!isd)
            res = {32'd0, res[31:0]};
        w = isd ? res : {res[31:0], res[31:0]};
        if (op <= 5'd5 || (op >= 5'd16 && op <= 5'd21)) begin
            fl[6] = isd ? res[63] : res[31];
            fl[5] = (res == 64'd0);
        end
        case (op)
            5'd0, 5'd2, 5'd20: fl[2] = vf;
            5'd1: begin fl[2] = vf; fl[0] = cf; end
            5'd3: begin
                fl[5] = (chs(pv, sp) == -chs(tv, st));
                fl[4] = (chs(pv, sp) > -chs(tv, st));
                fl[3] = (chs(pv, sp) < -chs(tv, st));
                fl[2] = vf;
                fl[0] = cf;
            end
            5'd4, 5'd5: fl[3] = !takep;
            default: ;
        endcase
    end
endmodule
