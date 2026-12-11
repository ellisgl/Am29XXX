`timescale 1ns/1ps
`default_nettype none
// One Am2914_CLK against tools/am2914_clk_model.py: per line, inputs applied, the
// outputs sampled, then a rising CP edge and the internal state sampled.
//   +stim=<file>   P_n LB I IE_n M_in S_in ID_n GAR_n GE_n (hex)
//   +trace=<file>  M_out M_oe S_out S_oe V V_oe IR_n PD RD_n GAS_n GS_n SO_n
//                  INR MK ST X VCE GS IRE SO (after the edge)
module tb_am2914_clk;
    reg  [7:0] P_n = 8'hFF, M_in = 0;
    reg  [3:0] I = 0;
    reg  [2:0] S_in = 0;
    reg        CP = 0, LB = 0, IE_n = 1, ID_n = 1, GAR_n = 1, GE_n = 1;
    wire [7:0] M_out;
    wire [2:0] S_out, V;
    wire       M_oe, S_oe, V_oe, IR_n, PD, RD_n, GAS_n, GS_n, SO_n;

    am2914_clk u (.CP(CP), .P_n(P_n), .LB(LB), .I(I), .IE_n(IE_n), .M_in(M_in), .M_out(M_out),
              .M_oe(M_oe), .S_in(S_in), .S_out(S_out), .S_oe(S_oe), .V(V), .V_oe(V_oe),
              .IR_n(IR_n), .PD(PD), .RD_n(RD_n), .ID_n(ID_n), .GAS_n(GAS_n), .GAR_n(GAR_n),
              .GE_n(GE_n), .GS_n(GS_n), .SO_n(SO_n));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [7:0] s_p, s_m;
    reg [3:0] s_i;
    reg [2:0] s_s;
    reg       s_lb, s_ie, s_id, s_gar, s_ge;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2914_clk: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2914_clk: cannot open files"); $finish; end
        u.u_lat.catch = 0; u.u_lat.INR = 0;
        u.u_core.u_mask.MK = 0; u.u_core.u_st.ST = 0; u.u_core.u_vh.X = 0; u.u_core.u_vh.VCE = 0;
        u.u_core.u_ge.GS_n = 0; u.u_core.u_ir.IRE = 0; u.u_core.u_ir.SO_n = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h\n", s_p, s_lb, s_i, s_ie, s_m, s_s, s_id,
                        s_gar, s_ge);
            if (n == 9) begin
                // Through a safe state, as the model assumes: the interrupt latches
                // are level sensitive, so no clear may glitch while the pins change.
                // IE HIGH (no clears), then the instruction and buses, then IE, and
                // the requests and LB last.
                IE_n = 1'b1; #1;
                {I, M_in, S_in, ID_n, GAR_n, GE_n} = {s_i, s_m, s_s, s_id, s_gar, s_ge}; #1;
                IE_n = s_ie; #1;
                {P_n, LB} = {s_p, s_lb};
                #2;
                $fwrite(ft, "%h %h %h %h %h %h %h %h %h %h %h %h", M_out, M_oe, S_out, S_oe, V,
                        V_oe, IR_n, PD, RD_n, GAS_n, GS_n, SO_n);
                CP = 1; #4;
                $fwrite(ft, " %h %h %h %h %h %h %h %h\n", u.u_lat.INR, u.u_core.u_mask.MK,
                        u.u_core.u_st.ST, u.u_core.u_vh.X, u.u_core.u_vh.VCE,
                        u.u_core.u_ge.GS_n, u.u_core.u_ir.IRE, u.u_core.u_ir.SO_n);
                CP = 0; #1;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2914_clk: ran %0d cycles", cycles);
        $finish;
    end
endmodule
