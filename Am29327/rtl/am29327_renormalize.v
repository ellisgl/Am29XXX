// Am29C327 ALU renormalize/round stage: rounds the exact result
// (value = F x 2^(E-127), F[127] set) once into the destination format and
// precision, with IEEE gradual or sudden underflow, IEEE traps (exponent
// wrapped by 192/1536), saturation, DEC reserved operands and IBM
// significance and underflow masks. Sets X, U, V and R.
module am29327_renormalize (
    input  wire               s,
    input  wire signed [13:0] E,
    input  wire [127:0]       F,
    input  wire               z,        // exact zero
    input  wire               zs,       // its sign (IEEE)
    input  wire [6:0]         ze,       // IBM exponent kept by a zero sum (M8)
    input  wire               ze_ok,
    input  wire [1:0]         fmt,
    input  wire               dbl,
    input  wire [2:0]         rm,
    input  wire               M4, M6, M7, M8, M9,
    output reg  [63:0]        r,        // result at its precision (low bits)
    output reg                fx, fu, fv, fr
);
    function up;
        input [2:0] rm_;
        input       s_, lsb, g, st;
        case (rm_)
            3'd0: up = g & (st | lsb);
            3'd1: up = s_ & (g | st);
            3'd2: up = !s_ & (g | st);
            3'd4: up = g;
            3'd5: up = g | st;
            default: up = 1'b0;
        endcase
    endfunction

    reg [6:0]         p, fb;
    reg [3:0]         eb;
    reg signed [13:0] emin, emax, bias, wrapb, xr, ef, k, be;
    reg [63:0]        sbit, emask, fmask, largest, kept, mant, mr, kept2, rd;
    reg [127:0]       rest, rest2;
    reg [255:0]       ext2;
    reg [130:0]       hx, rest3;
    reg [7:0]         sh2;
    reg               ieee, trap, g, st, inex, carry, g2, st2, inex2;
    reg signed [14:0] d2;

    always @* begin
        ieee  = (fmt == 2'd0);
        trap  = ieee && M6;
        sbit  = dbl ? {s, 63'd0} : {32'd0, s, 31'd0};
        wrapb = dbl ? 14'sd1536 : 14'sd192;
        case ({fmt, dbl})
            3'b000: begin p = 7'd24; fb = 7'd23; eb = 4'd8;  bias = 14'sd127;  emin = -14'sd126;  emax = 14'sd127;  end
            3'b001: begin p = 7'd53; fb = 7'd52; eb = 4'd11; bias = 14'sd1023; emin = -14'sd1022; emax = 14'sd1023; end
            3'b011: begin p = 7'd56; fb = 7'd55; eb = 4'd8;  bias = 14'sd129;  emin = -14'sd128;  emax = 14'sd126;  end
            3'b101: begin p = 7'd53; fb = 7'd52; eb = 4'd11; bias = 14'sd1025; emin = -14'sd1024; emax = 14'sd1022; end
            3'b010, 3'b100:
                    begin p = 7'd24; fb = 7'd23; eb = 4'd8;  bias = 14'sd129;  emin = -14'sd128;  emax = 14'sd126;  end
            3'b110: begin p = 7'd24; fb = 7'd24; eb = 4'd7;  bias = 14'sd64;   emin = 14'sd0;     emax = 14'sd0;    end
            default:begin p = 7'd56; fb = 7'd56; eb = 4'd7;  bias = 14'sd64;   emin = 14'sd0;     emax = 14'sd0;    end
        endcase
        emask   = (64'd1 << eb) - 64'd1;
        fmask   = (64'd1 << fb) - 64'd1;
        largest = sbit | ((emask - (ieee ? 64'd1 : 64'd0)) << fb) | fmask;
        fx = 1'b0;  fu = 1'b0;  fv = 1'b0;  fr = 1'b0;
        // binary formats: round with an unbounded exponent
        kept  = F[127:64] >> (7'd64 - p);
        rest  = F << p;
        g     = rest[127];
        st    = |rest[126:0];
        inex  = g | st;
        mr    = kept + {63'd0, up(rm, s, kept[0], g, st)};
        carry = mr[p[5:0]];
        xr    = E + {13'd0, carry};
        mant  = carry ? (64'd1 << (p - 7'd1)) : mr;
        // gradual underflow: round at the smallest normal exponent
        d2    = {emin[13], emin} - {E[13], E};
        sh2   = (d2 > 15'sd255) ? 8'd255 : d2[7:0];
        ext2  = {F, 128'd0} >> sh2;
        kept2 = ext2[255:192] >> (7'd64 - p);
        rest2 = ext2[255:128] << p;
        g2    = rest2[127];
        st2   = (|rest2[126:0]) | (|ext2[127:0]);
        inex2 = g2 | st2;
        rd    = kept2 + {63'd0, up(rm, s, kept2[0], g2, st2)};
        // IBM: align to a hexadecimal digit, round to fb bits
        k     = (E >>> 2) + 14'sd1;
        hx     = {F, 3'd0} >> (2'd3 - E[1:0]);
        rest3 = hx << fb;
        r     = 64'd0;
        be    = 14'sd0;
        ef    = 14'sd0;
        if (z) begin
            if (ieee)
                r = dbl ? {zs, 63'd0} : {32'd0, zs, 31'd0};
            else if (fmt == 2'd3 && ze_ok && M8)
                r = {57'd0, ze} << fb;
        end else if (fmt == 2'd3) begin
            kept  = hx[130:67] >> (7'd64 - fb);
            g     = rest3[130];
            st    = |rest3[129:0];
            mr    = kept + {63'd0, up(rm, s, kept[0], g, st)};
            carry = mr[fb[5:0]];
            mant  = carry ? (64'd1 << (fb - 7'd4)) : mr;
            be    = k + {13'd0, carry} + 14'sd64;
            fx    = g | st;
            if (be > 14'sd127) begin
                fv = 1'b1;
                if (M4) begin
                    fx = 1'b1;
                    r  = largest;
                end else
                    r = sbit | ({57'd0, be[6:0]} << fb) | mant;
            end else if (be < 14'sd0) begin
                fu = 1'b1;
                if (M9)
                    r = sbit | ({57'd0, be[6:0]} << fb) | mant;
                else
                    fx = 1'b1;
            end else
                r = sbit | ({57'd0, be[6:0]} << fb) | mant;
        end else if (xr > emax) begin
            fv = 1'b1;
            if (trap) begin
                fx = inex;
                ef = xr - wrapb + bias;
                r  = sbit | (({50'd0, ef} & emask) << fb) | (mant & fmask);
            end else begin
                fx = 1'b1;
                if (M4 || (ieee && (rm == 3'd3 || (rm == 3'd1 && !s) || (rm == 3'd2 && s))))
                    r = largest;
                else if (ieee)
                    r = sbit | (emask << fb);
                else begin
                    fr = 1'b1;
                    r  = sbit | (dbl ? {1'b1, 63'd0} : {32'd0, 1'b1, 31'd0});
                    r  = dbl ? {1'b1, 63'd0} : {32'd0, 1'b1, 31'd0};
                end
            end
        end else if (xr < emin) begin
            if (!ieee) begin
                fu = 1'b1;  fx = 1'b1;
            end else if (trap) begin
                fu = 1'b1;
                fx = inex;
                ef = xr + wrapb + bias;
                r  = sbit | (({50'd0, ef} & emask) << fb) | (mant & fmask);
            end else if (M7) begin
                fu = 1'b1;  fx = 1'b1;
                r  = sbit;
            end else begin
                fx = inex2;
                fu = inex2;
                r  = sbit | rd;
            end
        end else begin
            fx = inex;
            ef = xr + bias;
            r  = sbit | (({50'd0, ef} & emask) << fb) | (mant & fmask);
        end
    end
endmodule
