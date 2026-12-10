// Am29C327 ALU operation stage: applies the input sign changes and performs
// the core operation on the unpacked operands, giving either a final word
// (integer results, MOVE, LOAD MODE, floating-point to integer), a special
// floating-point word (NAN, infinity, reserved operand ...) or an exact value
// for the renormalize/round stage.
module am29327_operation (
    /* verilator lint_off UNUSEDSIGNAL */
    input  wire [13:0]        I,            // (I7-I6 are used by the result stage)
    /* verilator lint_on UNUSEDSIGNAL */
    input  wire [2:0]         rm,
    input  wire               sdf,
    input  wire [1:0]         fmt, alt,
    input  wire               M4, M5,
    // unpacked operands (T in the source format of the operation)
    input  wire [2:0]         pc, qc, tc,
    input  wire               ps, qs, ts,
    input  wire signed [13:0] pe, qe, te,
    /* verilator lint_off UNUSEDSIGNAL */
    input  wire [55:0]        pm, qm, tm,   // (Q's significand is used through prod)
    /* verilator lint_on UNUSEDSIGNAL */
    input  wire               psn, qsn, tsn,
    input  wire [51:0]        pnf, qnf, tnf,
    input  wire signed [13:0] qtexp,
    input  wire [6:0]         pibme, tibme,
    input  wire [63:0]        pow, qow, tow,
    input  wire               pdbl, qdbl, tdbl,
    input  wire [111:0]       prod,         // pm x qm
    input  wire [63:0]        iw,           // integer unit
    input  wire [6:0]         ifl,
    // to the renormalize/round stage
    output reg                fin,          // final word fw / ffl
    output reg  [63:0]        fw,
    output reg  [6:0]         ffl,
    output reg                spec,         // special word sw (result precision)
    output reg  [63:0]        sw,
    output reg                vs,           // exact value: sign, exponent, frame
    output reg  signed [13:0] vE,
    output reg  [127:0]       vF,
    output reg                vz, vzs,
    output reg  [6:0]         vze,
    output reg                vze_ok,
    output reg                fx, fv, fr, fi, // flags found here
    output reg  [3:0]         cmp,          // =, >, <, unordered
    output reg                W,
    output reg  [1:0]         rfmt          // result format
);
    wire [4:0] op    = I[4:0];
    wire       isint = I[5];
    wire [1:0] sp = I[13:12], sq = I[11:10], st = I[9:8];
    wire       dbl   = !sdf;

    function chs1;
        input       s;
        input [1:0] c;
        chs1 = (c == 2'd0) ? s : (c == 2'd1) ? !s : c[0];
    endfunction

    // sign-changed operand signs (DEC reserved operands keep theirs)
    wire gp = (pc == 3'd4) ? ps : chs1(ps, sp);
    wire gq = (qc == 3'd4) ? qs : chs1(qs, sq);
    wire gt = (tc == 3'd4) ? ts : chs1(ts, st);

    wire [63:0] defnan = dbl ? 64'h7FF8000000000000 : 64'h000000007FC00000;
    wire [63:0] resv   = dbl ? 64'h8000000000000000 : 64'h0000000080000000;

    function [63:0] infw;
        input s, d;
        infw = d ? {s, 11'h7FF, 52'd0} : {32'd0, s, 8'hFF, 23'd0};
    endfunction
    function [63:0] nanw;
        input        s, d;
        input [51:0] f;
        nanw = d ? {s, 11'h7FF, f | 52'h8000000000000} : {32'd0, s, 8'hFF, f[51:29] | 23'h400000};
    endfunction
    function [63:0] bigw;              // largest DEC / IBM magnitude
        input s, d;
        bigw = d ? {s, 63'h7FFFFFFFFFFFFFFF} : {32'd0, s, 31'h7FFFFFFF};
    endfunction

    // the adder: P + T, P - T (compare), (P x Q) + T
    wire [111:0]       psig = prod[111] ? prod : {prod[110:0], 1'b0};
    wire signed [13:0] pqe  = pe + qe + {13'd0, prod[111]};
    wire               pz   = (pc == 3'd0) || (qc == 3'd0);
    wire               pqs  = gp ^ gq;
    wire               mac  = (op == 5'd8);
    wire               as_s;
    wire signed [13:0] as_e;
    wire [127:0]       as_f;
    wire               as_z;
    am29327_adder u_adder (
        .as(mac ? pqs : gp), .ae(mac ? pqe : pe), .am(mac ? psig : {pm, 56'd0}), .az(mac ? pz : (pc == 3'd0)),
        .bs(gt), .be(te), .bm({tm, 56'd0}), .bz(tc == 3'd0),
        .s(as_s), .E(as_e), .F(as_f), .z(as_z));

    // rounding to an integer (T, scaled by the true exponent of Q)
    wire               qibm = (fmt == 2'd3);
    wire signed [13:0] kq   = qibm ? (qtexp <<< 2) : qtexp;
    wire signed [13:0] ie   = te + ((op == 5'd7) ? kq : 14'sd0);
    wire [64:0]        im;
    wire               iinex, ibig;
    am29327_int_round u_int_round (.s(ts), .E(ie), .sig(tm), .rm(rm), .m(im), .inexact(iinex), .big(ibig));

    // comparison of P' with -T' (compare, max, min)
    wire [70:0] kp = (pc == 3'd0) ? 71'd0 : (pc == 3'd2) ? {1'b1, 70'd0} : {1'b0, pe ^ 14'h2000, pm};
    wire [70:0] kt = (tc == 3'd0) ? 71'd0 : (tc == 3'd2) ? {1'b1, 70'd0} : {1'b0, te ^ 14'h2000, tm};
    wire        nT = !gt;
    wire        bothz = (kp == 71'd0) && (kt == 71'd0);
    wire        ge = bothz || (!gp && nT) || (!gp && !nT && kp >= kt) || (gp && nT && kp <= kt);
    wire        eq = bothz || (gp == nT && kp == kt);

    reg  [63:0] mag, tw, m65;
    reg  [6:0]  lz;
    reg  [6:0]  lzm;
    reg         found, ovf, usedP, usedQ, usedT, gpx, gtx;
    integer     b;

    always @* begin
        fin = 1'b0;  fw = 64'd0;  ffl = 7'd0;
        spec = 1'b0;  sw = 64'd0;
        vs = 1'b0;  vE = 14'sd0;  vF = 128'd0;  vz = 1'b0;  vzs = 1'b0;  vze = 7'd0;  vze_ok = 1'b0;
        fx = 1'b0;  fv = 1'b0;  fr = 1'b0;  fi = 1'b0;  cmp = 4'd0;  W = 1'b0;
        rfmt = fmt;
        mag = 64'd0;  tw = 64'd0;  m65 = 64'd0;  lz = 7'd0;  lzm = 7'd0;  found = 1'b0;  ovf = 1'b0;
        // the special operand (NAN or reserved) of the operation, if any
        usedP = (op <= 5'd5) || op == 5'd8 || op == 5'd10;
        usedQ = (op == 5'd2) || op == 5'd8;
        usedT = (op == 5'd1) || op == 5'd3 || op == 5'd4 || op == 5'd5 || op == 5'd8 || op == 5'd9;
        gpx = (op == 5'd10) ? ps : gp;
        gtx = (op == 5'd9) ? ts : gt;
        if (usedP && pc == 3'd3)        begin spec = 1'b1; sw = nanw(gpx, dbl, pnf); end
        else if (usedP && pc == 3'd4)   begin spec = 1'b1; sw = (pdbl == dbl) ? pow : resv; end
        else if (usedQ && qc == 3'd3)   begin spec = 1'b1; sw = nanw(gq, dbl, qnf); end
        else if (usedQ && qc == 3'd4)   begin spec = 1'b1; sw = (qdbl == dbl) ? qow : resv; end
        else if (usedT && tc == 3'd3)   begin spec = 1'b1; sw = nanw(gtx, dbl, tnf); end
        else if (usedT && tc == 3'd4)   begin spec = 1'b1; sw = (tdbl == dbl) ? tow : resv; end
        fr = spec;
        fi = (usedP && pc == 3'd3 && psn) || (usedQ && qc == 3'd3 && qsn) || (usedT && tc == 3'd3 && tsn);

        if (op == 5'd24) begin                                  // MOVE P
            fin = 1'b1;
            fw  = pdbl ? pow : {pow[31:0], pow[31:0]};
            ffl = {fw[63], 6'd0};
            spec = 1'b0;
        end else if (op == 5'd31) begin                         // LOAD MODE REGISTER
            fin = 1'b1;
            spec = 1'b0;
        end else if (isint && op != 5'd6 && op != 5'd7) begin   // integer unit
            fin = 1'b1;
            fw  = iw;
            ffl = ifl;
            spec = 1'b0;
        end else if (isint) begin                               // integer to floating-point
            spec = 1'b0;  fr = 1'b0;  fi = 1'b0;
            mag = tow[63] ? -tow : tow;
            if (!tdbl)
                mag = tow[31] ? {32'd0, -tow[31:0]} : {32'd0, tow[31:0]};
            for (b = 63; b >= 0; b = b - 1)
                if (!found && mag[b]) begin
                    lz    = 7'd63 - b[6:0];
                    found = 1'b1;
                end
            vs = tdbl ? tow[63] : tow[31];
            vz = (mag == 64'd0);
            vF = {mag << lz, 64'd0};
            vE = 14'sd63 - $signed({7'd0, lz}) + ((op == 5'd7) ? kq : 14'sd0);
        end else if (op > 5'd12) begin                          // undefined
            fin = 1'b1;
            spec = 1'b0;
        end else case (op)
        5'd0: if (!spec) begin                                  // P
            if (pc == 3'd2) begin spec = 1'b1; sw = infw(gp, dbl); end
            else begin vs = gp; vE = pe; vF = {pm, 72'd0}; vz = (pc == 3'd0); vzs = gp; end
        end
        5'd1, 5'd3: begin                                       // P + T, compare
            if (op == 5'd3) begin
                if (pc >= 3'd3 || tc >= 3'd3)
                    cmp = 4'b0001;
                else
                    cmp = {eq, ge && !eq, !ge, 1'b0};
            end
            if (!spec) begin
                if (pc == 3'd2 || tc == 3'd2) begin
                    spec = 1'b1;
                    if (pc == 3'd2 && tc == 3'd2 && (gp != gt || !M5)) begin
                        fi = 1'b1;  fr = 1'b1;  sw = defnan;
                    end else
                        sw = infw((pc == 3'd2) ? gp : gt, dbl);
                end else begin
                    vs = as_s;  vE = as_e;  vF = as_f;  vz = as_z;
                    vzs = (pc == 3'd0 && tc == 3'd0 && gp == gt) ? gp : (rm == 3'd1);
                    vze = (pibme > tibme) ? pibme : tibme;
                    vze_ok = (fmt == 2'd3);
                end
            end
        end
        5'd2, 5'd8: if (!spec) begin                            // P x Q, (P x Q) + T
            if ((pc == 3'd2 || qc == 3'd2) && pz) begin
                spec = 1'b1;  fi = 1'b1;  fr = 1'b1;  sw = defnan;
            end else if (op == 5'd2) begin
                if (pc == 3'd2 || qc == 3'd2) begin spec = 1'b1; sw = infw(pqs, dbl); end
                else begin vs = pqs; vE = pqe; vF = {psig, 16'd0}; vz = pz; vzs = pqs; end
            end else if ((pc == 3'd2 || qc == 3'd2) && tc == 3'd2 && (pqs != gt || !M5)) begin
                spec = 1'b1;  fi = 1'b1;  fr = 1'b1;  sw = defnan;
            end else if (pc == 3'd2 || qc == 3'd2 || tc == 3'd2) begin
                spec = 1'b1;
                sw = infw((pc == 3'd2 || qc == 3'd2) ? pqs : gt, dbl);
            end else begin
                vs = as_s;  vE = as_e;  vF = as_f;  vz = as_z;
                vzs = (pz && tc == 3'd0 && pqs == gt) ? pqs : (rm == 3'd1);
            end
        end
        5'd4, 5'd5: if (!spec) begin                            // max, min, limit
            W = !ge;
            if (op == 5'd4) begin
                if (ge) begin vs = gp;  vE = pe; vF = {pm, 72'd0}; vz = (pc == 3'd0); vzs = gp;  end
                else    begin vs = !gt; vE = te; vF = {tm, 72'd0}; vz = (tc == 3'd0); vzs = !gt; end
                if ((ge ? pc : tc) == 3'd2) begin spec = 1'b1; sw = infw(ge ? gp : !gt, dbl); end
            end else begin
                if (ge) begin vs = !gp; vE = pe; vF = {pm, 72'd0}; vz = (pc == 3'd0); vzs = !gp; end
                else    begin vs = gt;  vE = te; vF = {tm, 72'd0}; vz = (tc == 3'd0); vzs = gt;  end
                if ((ge ? pc : tc) == 3'd2) begin spec = 1'b1; sw = infw(ge ? !gp : gt, dbl); end
            end
        end
        5'd6, 5'd7: begin                                       // convert / scale T to integer
            fin = 1'b1;  spec = 1'b0;  fr = 1'b0;  fi = 1'b0;
            if (tc >= 3'd2) begin
                fi = 1'b1;
                fv = (tc == 3'd2);
                fr = (tc != 3'd2);
                tw = (tc == 3'd2 && !ts) ? (dbl ? 64'h7FFFFFFFFFFFFFFF : 64'h7FFFFFFF)
                                         : (dbl ? 64'h8000000000000000 : 64'h80000000);
            end else if (tc == 3'd1) begin
                ovf = ibig || (ts ? (im > (dbl ? 65'h08000000000000000 : 65'h80000000))
                                  : (im > (dbl ? 65'h07FFFFFFFFFFFFFFF : 65'h7FFFFFFF)));
                if (ovf) begin
                    fv = 1'b1;
                    fi = 1'b1;
                    tw = ts ? (dbl ? 64'h8000000000000000 : 64'h80000000)
                            : (dbl ? 64'h7FFFFFFFFFFFFFFF : 64'h7FFFFFFF);
                end else begin
                    fx = iinex;
                    tw = ts ? -im[63:0] : im[63:0];
                end
            end
            if (!dbl)
                tw = {32'd0, tw[31:0]};
            fw = dbl ? tw : {tw[31:0], tw[31:0]};
            ffl[6] = dbl ? tw[63] : tw[31];
            ffl[5] = (tw == 64'd0);
            ffl[4] = fx;
            ffl[2] = fv;
            if (fmt != 2'd3) begin
                ffl[1] = fr;
                ffl[0] = fi;
            end
        end
        5'd9: if (!spec) begin                                  // round T to integral value
            if (tc == 3'd2) begin spec = 1'b1; sw = infw(ts, dbl); end
            else if (tc == 3'd0) begin vz = 1'b1; vzs = ts; end
            else if (te >= 14'sd55) begin vs = ts; vE = te; vF = {tm, 72'd0}; end
            else begin
                fx = iinex;
                m65 = im[63:0];
                for (b = 63; b >= 0; b = b - 1)
                    if (!found && m65[b]) begin
                        lzm   = 7'd63 - b[6:0];
                        found = 1'b1;
                    end
                vs = ts;
                vz = (m65 == 64'd0);
                vzs = ts;
                vF = {m65 << lzm, 64'd0};
                vE = 14'sd63 - $signed({7'd0, lzm});
            end
        end
        5'd10: if (!spec) begin                                 // reciprocal seed
            if (pc == 3'd0) begin
                spec = 1'b1;
                fi = 1'b1;
                if (fmt == 2'd0)      sw = infw(ps, dbl);
                else if (fmt == 2'd3) sw = bigw(ps, dbl);
                else begin fr = 1'b1; sw = resv; end
            end else if (pc == 3'd2) begin
                spec = 1'b1;
                sw = dbl ? {ps, 63'd0} : {32'd0, ps, 31'd0};
            end else begin
                vs = ps;  vE = -pe - 14'sd1;  vF = {2'b11, 126'd0};
            end
        end
        default: begin                                          // convert T to / from alternate
            rfmt = (op == 5'd11) ? alt : fmt;
            if (tc >= 3'd3) begin
                spec = 1'b1;
                fr = 1'b1;
                if (rfmt == 2'd0 && tc == 3'd3) begin
                    fi = tsn;
                    sw = nanw(ts, dbl, tnf);
                end else if ((rfmt == 2'd1 || rfmt == 2'd2) && tc == 3'd4)
                    sw = resv;
                else begin
                    fi = 1'b1;
                    sw = (rfmt == 2'd0) ? defnan : (rfmt == 2'd3) ? bigw(1'b0, dbl) : resv;
                end
            end else if (tc == 3'd2) begin
                spec = 1'b1;
                if (rfmt == 2'd0)
                    sw = infw(ts, dbl);
                else begin
                    fv = 1'b1;
                    fx = 1'b1;
                    if (M4 || rfmt == 2'd3) sw = bigw(ts, dbl);
                    else begin fr = 1'b1; sw = resv; end
                end
            end else begin
                vs = ts;  vE = te;  vF = {tm, 72'd0};  vz = (tc == 3'd0);  vzs = ts;
            end
        end
        endcase
    end
endmodule
