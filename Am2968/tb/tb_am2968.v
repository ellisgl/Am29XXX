`timescale 1ns/1ps
`default_nettype none
// One Am2968 against tools/am2968_model.py. The part has no clock: each line
// is one settled state, reached in this order: a closing LE, then the other
// inputs, then an opening LE, then RASI (its falling edge steps the refresh
// counters). The refresh counters start at row 1F0, column 1FF, so a bank
// counter step comes early. With CLOCKED defined it drives Am2968_CLK instead,
// one CLK per line, outputs sampled before the edge and state after.
//   +stim=<file>   A SEL LE MSEL CS_n OE_n MC RASI CASI (hex)
//   +trace=<file>  Q RAS_n CAS_n OUT_oe ROWL COLL BANKL ROWC COLC BANKC
`ifndef DUT
`define DUT am2968
`endif
module tb_am2968;
    reg  [17:0] A = 0;
    reg  [1:0]  SEL = 0, MC = 2;
    reg         LE = 0, MSEL = 0, CS_n = 0, OE_n = 0, RASI = 0, CASI = 0;
    wire [8:0]  Q;
    wire [3:0]  RAS_n, CAS_n;
    wire        OUT_oe;
`ifdef CLOCKED
    reg         CLK = 0;
    `DUT u (.CLK(CLK), .A(A), .SEL(SEL), .LE(LE), .MSEL(MSEL), .CS_n(CS_n), .OE_n(OE_n), .MC(MC),
            .RASI(RASI), .CASI(CASI), .Q(Q), .RAS_n(RAS_n), .CAS_n(CAS_n), .OUT_oe(OUT_oe));
`else
    `DUT u (.A(A), .SEL(SEL), .LE(LE), .MSEL(MSEL), .CS_n(CS_n), .OE_n(OE_n), .MC(MC),
            .RASI(RASI), .CASI(CASI), .Q(Q), .RAS_n(RAS_n), .CAS_n(CAS_n), .OUT_oe(OUT_oe));
`endif

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, lines;
    reg [17:0] s_a;
    reg [1:0]  s_sel, s_mc;
    reg        s_le, s_msel, s_cs, s_oe, s_rasi, s_casi;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2968: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2968: cannot open files"); $finish; end
        u.u_lat.ROW = 0; u.u_lat.COL = 0; u.u_lat.BANK = 0;
        u.u_cnt.ROW = 9'h1F0; u.u_cnt.COL = 9'h1FF; u.u_cnt.BANK = 0;
`ifdef CLOCKED
        u.u_edge.RASI_Q = 0;
`endif
        lines = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h\n", s_a, s_sel, s_le, s_msel, s_cs, s_oe,
                        s_mc, s_rasi, s_casi);
            if (n == 9) begin
`ifdef CLOCKED
                {A, SEL, LE, MSEL, CS_n, OE_n, MC, RASI, CASI} =
                    {s_a, s_sel, s_le, s_msel, s_cs, s_oe, s_mc, s_rasi, s_casi};
                #5;
                $fwrite(ft, "%h %h %h %h", Q, RAS_n, CAS_n, OUT_oe);
                CLK = 1; #4;
                CLK = 0; #1;
`else
                LE = LE & s_le; #1;
                {A, SEL, MSEL, CS_n, OE_n, MC, CASI} = {s_a, s_sel, s_msel, s_cs, s_oe, s_mc, s_casi};
                #1;
                LE = s_le; #1;
                RASI = s_rasi; #2;
                $fwrite(ft, "%h %h %h %h", Q, RAS_n, CAS_n, OUT_oe);
                #5;
`endif
                $fwrite(ft, " %h %h %h %h %h %h\n", u.u_lat.ROW, u.u_lat.COL, u.u_lat.BANK,
                        u.u_cnt.ROW, u.u_cnt.COL, u.u_cnt.BANK);
                lines = lines + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2968: ran %0d lines", lines);
        $finish;
    end
endmodule
