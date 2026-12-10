`timescale 1ns/1ps
`default_nettype none
// Figure 8 with two Am29C660_CLKs: a 64-bit EDC, checked as words against the
// 64/72 code (tools/am29c660_model.py ccheck). The lower slice (CODE ID 10,
// data bits 0-31) has OE_SC tied LOW and drives the upper slice's CB inputs.
// The upper slice (CODE ID 11, data bits 32-63) gives the check bits,
// syndrome, ERROR and MULT ERROR. The lower slice's CB lines come from a
// buffer: the memory check bits while the data is latched, then the upper
// slice's SC outputs for correction.
// Per line:
//   1. close the Data Output Latches if LE_OUT goes LOW; apply data, the
//      memory check bits and the controls; open LE_IN (and LE_DIAG as given)
//      and LE_OUT as given;
//   then a CLK edge;
//   2. close LE_IN and LE_DIAG; switch the lower slice's CB lines to the
//      upper slice's SC (buffer off, upper OE_SC on); a CLK edge; sample.
//   +stim=<file>   DATA64 CBMEM LE_DIAG INTERNAL DIAG_MODE CORRECT LE_OUT
//   +trace=<file>  SC ERROR_n MULT_n DOL64
module tb_am29c660_clk_cascade;
    reg  [63:0] DATA = 0;
    reg  [7:0]  CBMEM = 0;
    reg  [1:0]  DIAG_MODE = 0;
    reg         CLK = 0, LE_IN = 0, LE_OUT = 0, LE_DIAG = 0, CORRECT = 0, INTERNAL = 0, FIX = 0;
    wire [63:0] dol;
    wire [7:0]  sc_lo, sc_hi, cb_lo = FIX ? sc_hi : CBMEM;
    wire [7:0]  dummy_oe;
    wire        sc_oe_lo, sc_oe_hi, err_lo, mult_lo, ERROR_n, MULT_n;

    am29c660_clk u_lo (.CLK(CLK), .DATA_in(DATA[31:0]), .DATA_out(dol[31:0]), .DATA_oe(dummy_oe[3:0]), .CB(cb_lo),
                   .LE_IN(LE_IN), .LE_OUT_GENERATE(LE_OUT), .LE_DIAG(LE_DIAG),
                   .CODE_ID(INTERNAL ? 2'b01 : 2'b10), .DIAG_MODE(DIAG_MODE), .CORRECT(CORRECT),
                   .OE_BYTE_n(4'h0), .OE_SC_n(1'b0), .SC(sc_lo), .SC_oe(sc_oe_lo),
                   .ERROR_n(err_lo), .MULT_n(mult_lo));
    am29c660_clk u_hi (.CLK(CLK), .DATA_in(DATA[63:32]), .DATA_out(dol[63:32]), .DATA_oe(dummy_oe[7:4]), .CB(sc_lo),
                   .LE_IN(LE_IN), .LE_OUT_GENERATE(LE_OUT), .LE_DIAG(LE_DIAG),
                   .CODE_ID(INTERNAL ? 2'b01 : 2'b11), .DIAG_MODE(DIAG_MODE), .CORRECT(CORRECT),
                   .OE_BYTE_n(4'h0), .OE_SC_n(!FIX), .SC(sc_hi), .SC_oe(sc_oe_hi),
                   .ERROR_n(ERROR_n), .MULT_n(MULT_n));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [63:0] s_d;
    reg [7:0]  s_cb;
    reg [1:0]  s_dm;
    reg        s_lediag, s_int, s_corr, s_leout;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29c660_clk_cascade: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29c660_clk_cascade: cannot open files"); $finish; end
        u_lo.u_dil.R = 0; u_lo.u_cl.R = 0; u_lo.u_dl.R = 0; u_lo.u_dol.R = 0;
        u_hi.u_dil.R = 0; u_hi.u_cl.R = 0; u_hi.u_dl.R = 0; u_hi.u_dol.R = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h\n", s_d, s_cb, s_lediag, s_int, s_dm, s_corr, s_leout);
            if (n == 7) begin
                if (!s_leout) LE_OUT = 0;
                #2;
                FIX = 0; DATA = s_d; CBMEM = s_cb;
                #1;
                {INTERNAL, DIAG_MODE, CORRECT} = {s_int, s_dm, s_corr};
                #1;
                {LE_IN, LE_DIAG, LE_OUT} = {1'b1, s_lediag, s_leout};
                #4; CLK = 1; #1; CLK = 0;
                {LE_IN, LE_DIAG} = 2'b00;
                #2;
                FIX = 1;
                #4; CLK = 1; #1; CLK = 0;
                $fwrite(ft, "%h %h %h %h\n", sc_hi, ERROR_n, MULT_n, dol);
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29c660_clk_cascade: ran %0d cycles", cycles);
        $finish;
    end
endmodule
