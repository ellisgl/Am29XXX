`default_nettype none
`timescale 1ns/1ps
// Self-checking tests for alu, barrel_shifter, priority_encoder,
// status_register and test_logic. Expected values come from reference models
// written from the datasheet tables, separately from the RTL.
module tb_am29116_units;
`include "am29116_defs.vh"

    integer errors = 0;
    integer checks = 0;

    task check(input [255:0] what, input [31:0] got, input [31:0] exp);
        begin
            checks = checks + 1;
            if (got !== exp) begin
                if (errors < 20)
                    $display("FAIL %0s: got %h expected %h", what, got, exp);
                errors = errors + 1;
            end
        end
    endtask

    // ------------------------------------------------------------------ ALU
    reg  [3:0]  op;
    reg         byte_m, cin;
    reg  [15:0] r, s;
    wire [15:0] f;
    wire        fc, fn, fv, fz;
    am29116_alu u_alu (.OP(op), .BYTE(byte_m), .CIN(cin), .R(r), .S(s),
               .F(f), .C(fc), .N(fn), .OVR(fv), .Z(fz));

    // Reference: returns {C, N, OVR, Z, F[15:0]}.
    function [19:0] alu_ref(input [3:0] o, input bm, input ci,
                            input [15:0] rr, input [15:0] ss);
        reg [15:0] x, y, res;
        reg [16:0] wide;
        reg [8:0]  lo;
        reg        ar, c, v, n, z;
        begin
            ar = 1; x = rr; y = ss;
            case (o)
                0, 1: begin x = ss; y = ~rr; end
                2, 3: begin x = rr; y = ~ss; end
                4, 5: begin x = rr; y = ss;  end
                default: ar = 0;
            endcase
            case (o)
                6:  res = rr & ss;
                7:  res = ~(rr & ss);
                8:  res = rr ^ ss;
                9:  res = ~(rr | ss);
                10: res = rr | ss;
                11: res = ~(rr ^ ss);
                12: res = rr;
                default: res = ar ? (x + y + ci) : 16'h0;
            endcase
            if (bm) begin
                lo = x[7:0] + y[7:0] + ci;
                c  = ar & lo[8];
                v  = ar & (x[7] == y[7]) & (lo[7] != x[7]);
                n  = res[7];
                z  = (res[7:0] == 0);
            end else begin
                wide = x + y + ci;
                c  = ar & wide[16];
                v  = ar & (x[15] == y[15]) & (wide[15] != x[15]);
                n  = res[15];
                z  = (res == 0);
            end
            alu_ref = {c, n, v, z, res};
        end
    endfunction

    // ------------------------------------------------------- Barrel shifter
    reg  [15:0] bs_d;
    reg  [3:0]  bs_n;
    reg         bs_byte;
    wire [15:0] bs_y;
    am29116_barrel_shifter u_bs (.D(bs_d), .N(bs_n), .BYTE(bs_byte), .Y(bs_y));

    function [15:0] rot_ref(input [15:0] d, input [3:0] n, input bm);
        integer i;
        begin
            rot_ref = d;
            for (i = 0; i < 16; i = i + 1)
                if (!bm)
                    rot_ref[i] = d[(i - n + 16) % 16];
                else if (i < 8)
                    rot_ref[i] = d[(i - (n % 8) + 8) % 8];
        end
    endfunction

    // ----------------------------------------------------- Priority encoder
    reg  [15:0] pe_r, pe_m;
    reg         pe_byte;
    wire [15:0] pe_y;
    am29116_priority_encoder u_pe (.R(pe_r), .MASK(pe_m), .BYTE(pe_byte), .Y(pe_y));

    // Figure 10: highest active bit -> code, scanning from the top down.
    function [15:0] pe_ref(input [15:0] rr, input [15:0] mm, input bm);
        integer i, top;
        reg [15:0] d;
        begin
            d = rr & ~mm;
            top = bm ? 7 : 15;
            pe_ref = 0;
            for (i = top; i >= 0; i = i - 1)
                if (pe_ref == 0 && d[i])
                    pe_ref = top - i + 1;
        end
    endfunction

    // ------------------------------------------------------------ Test logic
    reg  [7:0] tl_st;
    reg        tl_use_i;
    reg  [3:0] tl_isel, tl_tsel;
    wire       tl_ct;
    am29116_test_logic u_tl (.STATUS(tl_st), .USE_I(tl_use_i), .I_SEL(tl_isel),
                     .T_SEL(tl_tsel), .CT(tl_ct));

    function ct_ref(input [7:0] st, input [3:0] sel);
        reg z, c, n, v;
        begin
            {v, n, c, z} = st[3:0];
            if      (sel == 0)  ct_ref = (n ^ v) | z;
            else if (sel == 1)  ct_ref = n ^ v;
            else if (sel == 2)  ct_ref = z;
            else if (sel == 3)  ct_ref = v;
            else if (sel == 4)  ct_ref = 0;
            else if (sel == 5)  ct_ref = c;
            else if (sel == 6)  ct_ref = z | !c;
            else if (sel == 7)  ct_ref = n;
            else if (sel <= 11) ct_ref = st[sel - 4];   // LINK, F1, F2, F3
            else                ct_ref = 0;
        end
    endfunction

    // ------------------------------------------------------ Status register
    reg        CP = 0;
    always #5 CP = ~CP;
    reg        sr_en = 0, sr_byte = 0, sr_ldf = 0, sr_ldl = 0, sr_ldy = 0;
    reg        sr_z = 0, sr_c = 0, sr_n = 0, sr_v = 0, sr_link = 0;
    reg  [7:0] sr_set = 0, sr_clr = 0, sr_y = 0;
    wire [7:0] sr_q;
    am29116_status_register u_sr (.CP(CP), .EN(sr_en), .BYTE(sr_byte),
        .LD_FLAGS(sr_ldf), .Z_IN(sr_z), .C_IN(sr_c), .N_IN(sr_n), .OVR_IN(sr_v),
        .LD_LINK(sr_ldl), .LINK_IN(sr_link), .SET(sr_set), .CLR(sr_clr),
        .LD_Y(sr_ldy), .Y(sr_y), .Q(sr_q));

    task sr_idle;
        begin
            sr_en = 0; sr_byte = 0; sr_ldf = 0; sr_ldl = 0; sr_ldy = 0;
            sr_set = 0; sr_clr = 0;
        end
    endtask

    integer i, k;
    reg [19:0] exp;

    initial begin
        // ---- ALU: random operands, every op, both widths, both carries.
        for (i = 0; i < 20000; i = i + 1) begin
            op = i % 13;
            byte_m = (i / 13) % 2;
            cin = (i / 26) % 2;
            r = $random;
            s = $random;
            // Mix in edge values so carry and overflow corners get hit.
            if (i % 7 == 0) r = 16'h7FFF;
            if (i % 11 == 0) s = 16'h8000;
            if (i % 13 == 1) s = 16'hFFFF;
            if (i % 17 == 2) r = 16'h007F;
            #1;
            exp = alu_ref(op, byte_m, cin, r, s);
            check("alu F", f, exp[15:0]);
            check("alu flags", {fc, fn, fv, fz}, exp[19:16]);
        end

        // ALU: datasheet arithmetic spot checks.
        byte_m = 0;
        op = ALU_ADD;  cin = 0; r = 16'h7FFF; s = 16'h0001; #1;
        check("add ovf", {fc, fn, fv, fz, f}, {4'b0110, 16'h8000});
        op = ALU_SUBS; cin = 1; r = 16'h0005; s = 16'h0005; #1;  // R - S = 0
        check("subs zero", {fc, fn, fv, fz, f}, {4'b1001, 16'h0000});
        op = ALU_SUBS; cin = 1; r = 16'h0003; s = 16'h0005; #1;  // borrow: C = 0
        check("subs borrow", {fc, fn, fv, fz, f}, {4'b0100, 16'hFFFE});
        op = ALU_SUBR; cin = 1; r = 16'h0001; s = 16'h0000; #1;  // NEG 1
        check("neg", f, 16'hFFFF);
        op = ALU_AND;  r = 16'hFFFF; s = 16'hFFFF; cin = 1; #1;  // logic: C = OVR = 0
        check("and flags", {fc, fv}, 2'b00);
        byte_m = 1;
        op = ALU_ADD;  cin = 0; r = 16'h12FF; s = 16'h3401; #1;  // byte: carry out of bit 7
        check("add byte", {fc, fn, fv, fz, f[7:0]}, {4'b1001, 8'h00});

        // ---- Barrel shifter: exhaustive over n and width, random data.
        for (i = 0; i < 2000; i = i + 1) begin
            bs_d = $random; bs_n = i % 16; bs_byte = (i / 16) % 2; #1;
            check("rotate", bs_y, rot_ref(bs_d, bs_n, bs_byte));
        end
        // Datasheet Figure 4 (n = 4).
        bs_n = 4; bs_byte = 0; bs_d = 16'b0001_0011_0111_1111; #1;
        check("fig4 word", bs_y, 16'b0011_0111_1111_0001);
        bs_byte = 1; #1;
        check("fig4 byte", bs_y, 16'b0001_0011_1111_0111);

        // ---- Priority encoder.
        for (i = 0; i < 5000; i = i + 1) begin
            pe_r = $random; pe_m = $random; pe_byte = i % 2;
            // Sparse values so low-order winners and "none" get tested too.
            if (i % 3 == 0) pe_r = 16'h1 << (i % 16);
            if (i % 5 == 0) pe_m = 0;
            #1;
            check("prio", pe_y, pe_ref(pe_r, pe_m, pe_byte));
        end
        pe_m = 0; pe_byte = 0;
        pe_r = 16'h8000; #1; check("prio b15", pe_y, 1);
        pe_r = 16'h0001; #1; check("prio b0",  pe_y, 16);
        pe_r = 16'h0000; #1; check("prio none", pe_y, 0);
        pe_byte = 1;
        pe_r = 16'hFF00; #1; check("prio byte ignores high", pe_y, 0);
        pe_r = 16'h0080; #1; check("prio byte b7", pe_y, 1);

        // ---- Test logic: every select against every status value, both sources.
        for (i = 0; i < 256; i = i + 1)
            for (k = 0; k < 16; k = k + 1) begin
                tl_st = i;
                tl_use_i = 1; tl_isel = k; tl_tsel = ~k; #1;
                check("ct from I", tl_ct, ct_ref(i, k));
                tl_use_i = 0; tl_isel = ~k; tl_tsel = k; #1;
                check("ct from T", tl_ct, ct_ref(i, k));
            end

        // ---- Status register.
        @(negedge CP);
        sr_idle; sr_en = 1; sr_ldy = 1; sr_y = 8'hA5; @(negedge CP);  // word load
        check("sr load word", sr_q, 8'hA5);
        sr_idle; sr_en = 1; sr_ldy = 1; sr_byte = 1; sr_y = 8'h3C; @(negedge CP);
        check("sr load byte", sr_q, 8'hAC);                            // high nibble kept
        sr_idle; sr_en = 1; sr_ldf = 1; {sr_v, sr_n, sr_c, sr_z} = 4'b0011; @(negedge CP);
        check("sr flags", sr_q, 8'hA3);
        sr_idle; sr_en = 1; sr_ldl = 1; sr_link = 1; @(negedge CP);
        check("sr link", sr_q, 8'hB3);
        sr_idle; sr_en = 1; sr_set = 8'b0100_0000; @(negedge CP);      // SF2
        check("sr set", sr_q, 8'hF3);
        sr_idle; sr_en = 1; sr_clr = 8'b0000_1111; @(negedge CP);      // RONCZ
        check("sr clear", sr_q, 8'hF0);
        sr_idle; sr_en = 0; sr_ldy = 1; sr_y = 8'h00; @(negedge CP);   // SRE/IEN high
        check("sr disabled", sr_q, 8'hF0);
        sr_idle; sr_en = 1; sr_ldf = 1; sr_ldy = 1; sr_y = 8'h05;
        {sr_v, sr_n, sr_c, sr_z} = 4'b1010; @(negedge CP);              // Y load wins
        check("sr y over flags", sr_q, 8'h05);
        sr_idle;

        if (errors == 0) $display("PASS tb_am29116_units (%0d checks)", checks);
        else             $display("FAIL tb_am29116_units: %0d of %0d checks failed", errors, checks);
        $finish;
    end
endmodule
