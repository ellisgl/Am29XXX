`timescale 1ns/1ps
`default_nettype none
// Am2960_CLK cascade test (one CLK pulse per line, sampled after the edge):
// W = 32 (two chips, Figure 8) or 64 (four chips and
// the external XOR network of Figure 10).
//
// 32 bits: slice 0/1 (CODE ID 010) takes the memory check bits on its CB
//   lines; its SC outputs feed slice 2/3's CB lines (CODE ID 011), whose SC
//   outputs are the check bits / syndromes. In the correct phase (FB HIGH)
//   slice 2/3's syndromes are driven back onto slice 0/1's CB lines.
// 64 bits: SX..S8 are the XOR of the four chips' SC0..SC5; S16 and S32 mix
//   SC5 and SC6 (S16 = SC6(0/1)^SC5(2/3)^SC6(4/5)^SC5(6/7), S32 = SC6(0/1)^
//   SC5(2/3)^SC5(4/5)^SC6(6/7)). Memory check bits CX..C8 go to slice 0/1,
//   C16 to slice 4/5's CB6, C32 to slice 6/7's CB6. In the correct phase every
//   chip gets CB6..CB0 = S16 S8 S4 S2 S1 S0 S32.
// Each stimulus line is applied in three phases, as in tb_am2960_clk.v.
module tb_am2960_clk_cascade #(parameter W = 32);
    localparam NS = W / 16;
    localparam K  = (W == 32) ? 7 : 8;

    reg  [W-1:0] DATA = 0;
    reg  [K-1:0] MEMCB = 0;
    reg          CLK = 0;
    reg          LE_IN = 0, LE_OUT = 0, LE_DIAG = 0, GENERATE_n = 1, CORRECT = 0, PASS_THRU = 0;
    reg  [1:0]   DIAG_MODE = 0;
    reg          INTERNAL = 0, FB = 0;

    wire [7*NS-1:0] sc, cbw;
    wire [NS-1:0]   err_n, mult_n;
    wire [W-1:0]    dol, dil;
    wire [K-1:0]    syn;

    function [2:0] pos_code(input integer k);
        pos_code = (W == 32) ? (3'b010 + k[2:0]) : (3'b100 + k[2:0]);
    endfunction

    genvar k;
    generate
        for (k = 0; k < NS; k = k + 1) begin : sl
            /* verilator lint_off PINCONNECTEMPTY */
            am2960_clk u (.CLK(CLK), .DATA_in(DATA[16*k +: 16]), .DATA_out(dol[16*k +: 16]), .DATA_oe0(), .DATA_oe1(),
                      .CB(cbw[7*k +: 7]), .SC(sc[7*k +: 7]), .SC_oe(), .ERROR_n(err_n[k]),
                      .MULT_n(mult_n[k]), .LE_IN(LE_IN), .LE_OUT(LE_OUT), .LE_DIAG(LE_DIAG),
                      .GENERATE_n(GENERATE_n), .CORRECT(CORRECT), .PASS_THRU(PASS_THRU),
                      .DIAG_MODE(DIAG_MODE), .CODE_ID(INTERNAL ? 3'b001 : pos_code(k)),
                      .OE_BYTE0_n(1'b0), .OE_BYTE1_n(1'b0), .OE_SC_n(1'b0));
            /* verilator lint_on PINCONNECTEMPTY */
            assign dil[16*k +: 16] = u.dil;
            initial begin u.u_dil.R = 0; u.u_cl.R = 0; u.u_dl.R = {5'b0, pos_code(k), 8'h00}; u.u_dol.R = 0; end
        end
        if (W == 32) begin : g32
            assign cbw[6:0]  = FB ? sc[13:7] : MEMCB;
            assign cbw[13:7] = sc[6:0];
            assign syn = sc[13:7];
        end else begin : g64
            wire [6:0] x = sc[6:0] ^ sc[13:7] ^ sc[20:14] ^ sc[27:21];
            wire s16 = sc[6] ^ sc[12] ^ sc[20] ^ sc[26];
            wire s32 = sc[6] ^ sc[12] ^ sc[19] ^ sc[27];
            assign syn = {s32, s16, x[5:0]};
            wire [6:0] back = {s16, x[5:0]} & 7'h7E | {6'b0, s32};
            assign cbw[6:0]   = FB ? back : {1'b1, MEMCB[5:0]};
            assign cbw[13:7]  = FB ? back : 7'h7F;
            assign cbw[20:14] = FB ? back : {MEMCB[6], 6'h3F};
            assign cbw[27:21] = FB ? back : {MEMCB[7], 6'h3F};
        end
    endgenerate

    wire [K-1:0] cmem;
    generate
        if (W == 32) begin : c32
            assign cmem = sl[0].u.cl;
        end else begin : c64
            assign cmem = {sl[3].u.cl[6], sl[2].u.cl[6], sl[0].u.cl[5:0]};
        end
    endgenerate

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [W-1:0] s_d;
    reg [K-1:0] s_cb;
    reg         s_lei, s_leo, s_led, s_gen, s_cor, s_pas, s_int, s_fb;
    reg [1:0]   s_dm;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2960_clk_cascade: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2960_clk_cascade: cannot open files"); $finish; end
        cycles = 0;
        #1;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h\n", s_d, s_cb, s_lei, s_leo, s_led,
                        s_gen, s_cor, s_pas, s_dm, s_int, s_fb);
            if (n == 11) begin
                {LE_IN, LE_OUT, LE_DIAG} = 3'b000;
                #1;
                {DATA, MEMCB, GENERATE_n, CORRECT, PASS_THRU, DIAG_MODE, INTERNAL, FB} =
                    {s_d, s_cb, s_gen, s_cor, s_pas, s_dm, s_int, s_fb};
                #1;
                {LE_IN, LE_OUT, LE_DIAG} = {s_lei, s_leo, s_led};
                #2; CLK = 1; #1; CLK = 0; #2;
                if (W == 32)
                    $fwrite(ft, "%h %h %h %h %h %h\n", syn, err_n[NS-1], mult_n[NS-1], dol, dil, cmem);
                else
                    $fwrite(ft, "%h %h %h %h %h\n", syn, mult_n, dol, dil, cmem);
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2960_clk_cascade: %0d bits, ran %0d cycles", W, cycles);
        $finish;
    end
endmodule
