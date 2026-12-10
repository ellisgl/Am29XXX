`timescale 1ns/1ps
`default_nettype none
// Whole-chip test: drives am29117 from a stimulus file and writes a trace
// of its outputs and internal state for tools/am29117_model.py to check.
//   +stim=<file>   lines: I IEN_n SRE_n DLE OEy_n OEt D Tin (hex)
//   +trace=<file>  lines: Yout Y_oe CT Tout ACC STATUS DLATCH RAM0..RAM31 (hex)
module tb_am29117;
    reg  [15:0] I = 0, D = 0;
    reg  [3:0]  Tin = 0;
    reg         IEN_n = 1, SRE_n = 1, DLE = 0, OEy_n = 0, OEt = 0, CP = 0;
    wire [15:0] Yout;
    wire [3:0]  Tout;
    wire        CT, Y_oe;

    am29117 dut (.I(I), .IEN_n(IEN_n), .SRE_n(SRE_n), .DLE(DLE), .OEy_n(OEy_n),
                 .OEt(OEt), .CP(CP), .D(D), .Tin(Tin), .Tout(Tout),
                 .Yout(Yout), .Y_oe(Y_oe), .CT(CT));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, k, cycles;
    reg [15:0] s_i, s_y;
    reg [3:0]  s_t;
    reg        s_ien, s_sre, s_dle, s_oey, s_oet;
    reg [15:0] y_pre;
    reg        ct_pre, yoe_pre;
    reg [3:0]  t_pre;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29117: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29117: cannot open files"); $finish; end

        // The chip has no reset; start from a known all-zero state to match the model.
        for (k = 0; k < 32; k = k + 1) dut.u_core.u_ram.mem[k] = 16'h0000;
        dut.u_core.u_acc.Q    = 16'h0000;
        dut.u_core.u_st.Q     = 8'h00;
        dut.u_dle.held = 16'h0000;

        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h\n",
                        s_i, s_ien, s_sre, s_dle, s_oey, s_oet, s_y, s_t);
            if (n == 8) begin
                // CP LOW: apply inputs and let the combinational logic settle.
                {I, IEN_n, SRE_n, DLE, OEy_n, OEt, D, Tin} =
                    {s_i, s_ien, s_sre, s_dle, s_oey, s_oet, s_y, s_t};
                #5;
                y_pre = Yout; yoe_pre = Y_oe; ct_pre = CT; t_pre = Tout;
                // Rising edge ends the cycle.
                CP = 1; #5; CP = 0; #1;
                $fwrite(ft, "%h %h %h %h %h %h %h", y_pre, yoe_pre, ct_pre, t_pre,
                        dut.u_core.u_acc.Q, dut.u_core.u_st.Q, dut.u_dle.held);
                for (k = 0; k < 32; k = k + 1) $fwrite(ft, " %h", dut.u_core.u_ram.mem[k]);
                $fwrite(ft, "\n");
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29117: ran %0d cycles", cycles);
        $finish;
    end
endmodule
