`timescale 1ns/1ps
`default_nettype none
// One Am29114_CLK against the Am29114 model (clocked): per line, the inputs applied
// (INT as INTB_n only: Am29114_CLK samples requests at the clock edge, so the
// pulses of INTA_n are not applied), the outputs sampled, then a rising CP edge and the
// internal state sampled.
//   +stim=<file>   INTA_n INTB_n IM I IEN_n CS_n MINTA_n CASIN1 CASIN2 RESET PD D_in (hex)
//   +trace=<file>  D_out D_oe V V_oe VEN_n MINTR_n CASOUT1 CASOUT2
//                  IR MK IS OUT DLY CI1D (after the edge)
`define CLOCKED
`ifndef DUT
`define DUT am29114_clk
`endif
module tb_am29114_clk;
    reg  [7:0] INT_n = 8'hFF, D_in = 0;
    reg  [3:0] I = 0;
    reg        CP = 0, IM = 0, IEN_n = 1, CS_n = 1, MINTA_n = 1, CASIN1 = 0, CASIN2 = 0;
    reg        RESET = 0, PD = 0;
    wire [7:0] D_out;
    wire [2:0] V;
    wire       D_oe, V_oe, VEN_n, MINTR_n, CASOUT1, CASOUT2;

    `DUT u (.CP(CP), .INT_n(INT_n), .IM(IM), .I(I), .IEN_n(IEN_n), .CS_n(CS_n),
            .MINTA_n(MINTA_n), .CASIN1(CASIN1), .CASIN2(CASIN2), .RESET(RESET), .PD(PD),
            .D_in(D_in), .D_out(D_out), .D_oe(D_oe), .V(V), .V_oe(V_oe), .VEN_n(VEN_n),
            .MINTR_n(MINTR_n), .CASOUT1(CASOUT1), .CASOUT2(CASOUT2));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [7:0] s_a, s_b, s_d;
    reg [3:0] s_i;
    reg       s_im, s_ien, s_cs, s_minta, s_c1, s_c2, s_rst, s_pd;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29114_clk: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29114_clk: cannot open files"); $finish; end
        `ifdef CLOCKED
        u.u_lat.CATCH = 0;
        `else
        u.u_lat.REQ = 0;
        `endif
        u.u_core.u_ir.IR = 0; u.u_core.u_mk.MK = 0; u.u_core.u_is.IS = 0;
        u.u_core.u_out.OUT = 0; u.u_core.u_se.DLY = 0; u.u_core.u_se.CI1D = 0;
        u.u_core.u_ven.VEN_n = 1;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h\n", s_a, s_b, s_im, s_i, s_ien,
                        s_cs, s_minta, s_c1, s_c2, s_rst, s_pd, s_d);
            if (n == 12) begin
                {IM, I, IEN_n, CS_n, MINTA_n, CASIN1, CASIN2, RESET, PD, D_in} =
                    {s_im, s_i, s_ien, s_cs, s_minta, s_c1, s_c2, s_rst, s_pd, s_d};
                #1;
                `ifndef CLOCKED
                INT_n = s_a; #1;
                `endif
                INT_n = s_b; #3;
                $fwrite(ft, "%h %h %h %h %h %h %h %h", D_out, D_oe, V, V_oe, VEN_n, MINTR_n,
                        CASOUT1, CASOUT2);
                CP = 1; #4;
                $fwrite(ft, " %h %h %h %h %h %h\n", u.u_core.IR, u.u_core.mk, u.u_core.is,
                        u.u_core.V, u.u_core.u_se.DLY, u.u_core.u_se.CI1D);
                CP = 0; #1;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29114_clk: ran %0d cycles", cycles);
        $finish;
    end
endmodule
