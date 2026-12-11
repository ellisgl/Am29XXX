`timescale 1ns/1ps
`default_nettype none
// The Am2905, Am2906 or Am2907 (define AM2906 or AM2907), or with CLOCKED
// their _CLK parts, against tools/am2905_model.py. Latch parts: each line is
// one settled state, reached by closing RLE first, then the data and enables,
// then opening RLE, then DRCP. Clocked parts: one DRCP pulse per line,
// outputs sampled before it and state after.
//   +stim=<file>   A B S BE_n RLE_n OE_n DRCP BUS_in (hex; unused pins ignored)
//   +trace=<file>  BUS_low R R_oe ODD D Q
`ifdef AM2906
`define PART am2906
`elsif AM2907
`define PART am2907
`else
`define PART am2905
`endif
module tb_am2905;
    reg  [3:0] A = 0, B = 0, BUS_in = 4'hF;
    reg        S = 0, BE_n = 1, RLE_n = 1, OE_n = 0, DRCP = 0;
    wire [3:0] BUS_low, R;
    wire       R_oe, ODD;
`ifdef AM2906
    assign R_oe = 1'b1;
`elsif AM2907
`else
    assign ODD = 1'b0;
`endif

`ifdef CLOCKED
  `ifdef AM2906
    am2906_clk u (.DRCP(DRCP), .S(S), .A(A), .B(B), .BE_n(BE_n), .RLE_n(RLE_n), .BUS_in(BUS_in),
                  .BUS_low(BUS_low), .R(R), .ODD(ODD));
  `elsif AM2907
    am2907_clk u (.DRCP(DRCP), .A(A), .BE_n(BE_n), .RLE_n(RLE_n), .OE_n(OE_n), .BUS_in(BUS_in),
                  .BUS_low(BUS_low), .R(R), .R_oe(R_oe), .ODD(ODD));
  `else
    am2905_clk u (.DRCP(DRCP), .S(S), .A(A), .B(B), .BE_n(BE_n), .RLE_n(RLE_n), .OE_n(OE_n),
                  .BUS_in(BUS_in), .BUS_low(BUS_low), .R(R), .R_oe(R_oe));
  `endif
`else
  `ifdef AM2906
    am2906 u (.DRCP(DRCP), .S(S), .A(A), .B(B), .BE_n(BE_n), .RLE_n(RLE_n), .BUS_in(BUS_in),
              .BUS_low(BUS_low), .R(R), .ODD(ODD));
  `elsif AM2907
    am2907 u (.DRCP(DRCP), .A(A), .BE_n(BE_n), .RLE_n(RLE_n), .OE_n(OE_n), .BUS_in(BUS_in),
              .BUS_low(BUS_low), .R(R), .R_oe(R_oe), .ODD(ODD));
  `else
    am2905 u (.DRCP(DRCP), .S(S), .A(A), .B(B), .BE_n(BE_n), .RLE_n(RLE_n), .OE_n(OE_n),
              .BUS_in(BUS_in), .BUS_low(BUS_low), .R(R), .R_oe(R_oe));
  `endif
`endif

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, lines;
    reg [3:0] s_a, s_b, s_bus;
    reg       s_s, s_be, s_rle, s_oe, s_drcp;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2905: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2905: cannot open files"); $finish; end
        u.u_drv.D = 0; u.u_rcv.Q = 0;
        lines = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h\n", s_a, s_b, s_s, s_be, s_rle, s_oe, s_drcp,
                        s_bus);
            if (n == 8) begin
`ifdef CLOCKED
                {A, B, S, BE_n, RLE_n, OE_n, BUS_in} = {s_a, s_b, s_s, s_be, s_rle, s_oe, s_bus};
                #5;
                $fwrite(ft, "%h %h %h %h", BUS_low, R, R_oe, ODD);
                DRCP = 1; #4;
                DRCP = 0; #1;
`else
                RLE_n = RLE_n | s_rle; #1;
                {A, B, S, BE_n, OE_n, BUS_in} = {s_a, s_b, s_s, s_be, s_oe, s_bus}; #1;
                RLE_n = s_rle; #1;
                DRCP = s_drcp; #2;
                $fwrite(ft, "%h %h %h %h", BUS_low, R, R_oe, ODD);
                #5;
`endif
                $fwrite(ft, " %h %h\n", u.u_drv.D, u.u_rcv.Q);
                lines = lines + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2905: ran %0d lines", lines);
        $finish;
    end
endmodule
