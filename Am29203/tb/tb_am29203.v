`timescale 1ns/1ps
`default_nettype none
// Single-slice test: drives am29203 from a stimulus file and writes a trace of
// its outputs and internal state for tools/am29203_model.py to check. The
// slice position (LSS / IS / MSS) comes from the stimulus, so one slice sees
// all three. Z is an open-collector line shared with one external driver.
//   +stim=<file>   see tools/am29203_model.py
//   +trace=<file>  see tools/am29203_model.py
module tb_am29203;
    reg  [8:0] I = 0;
    reg  [3:0] A = 0, B = 0, DA = 0, DB_in = 0, Y_in = 0;
    reg        IEN_n = 1, WE_n = 1, EA = 0, OEB_n = 1, CN = 0, OEY_n = 1, CP = 0;
    reg        LSS_n = 0, WRITE_MSS_in = 1, Zext = 1;
    reg        SIO0_in = 0, SIO3_in = 0, QIO0_in = 0, QIO3_in = 0;
    wire [3:0] DB_out, Y_out, DA_out;
    wire       DA_oe, DB_oe, Y_oe, CN4, G_n_N, P_n_OVR, Z_out;
    wire       WRITE_MSS_out, WRITE_MSS_oe;
    wire       SIO0_out, SIO0_oe, SIO3_out, SIO3_oe, QIO0_out, QIO0_oe, QIO3_out, QIO3_oe;
    wire       Z_line = Z_out & Zext;

    am29203 dut (.CP(CP), .I(I), .IEN_n(IEN_n), .A(A), .B(B), .WE_n(WE_n), .EA(EA),
                .DA_in(DA), .DA_out(DA_out), .DA_oe(DA_oe), .OEB_n(OEB_n), .DB_in(DB_in), .DB_out(DB_out), .DB_oe(DB_oe),
                .CN(CN), .OEY_n(OEY_n), .Y_in(Y_in), .Y_out(Y_out), .Y_oe(Y_oe),
                .CN4(CN4), .G_n_N(G_n_N), .P_n_OVR(P_n_OVR), .Z_in(Z_line), .Z_out(Z_out),
                .LSS_n(LSS_n), .WRITE_MSS_in(WRITE_MSS_in), .WRITE_MSS_out(WRITE_MSS_out),
                .WRITE_MSS_oe(WRITE_MSS_oe),
                .SIO0_in(SIO0_in), .SIO0_out(SIO0_out), .SIO0_oe(SIO0_oe),
                .SIO3_in(SIO3_in), .SIO3_out(SIO3_out), .SIO3_oe(SIO3_oe),
                .QIO0_in(QIO0_in), .QIO0_out(QIO0_out), .QIO0_oe(QIO0_oe),
                .QIO3_in(QIO3_in), .QIO3_out(QIO3_out), .QIO3_oe(QIO3_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, k, cycles;
    reg [8:0] s_i;
    reg [3:0] s_a, s_b, s_da, s_db, s_y;
    reg       s_ien, s_we, s_ea, s_oeb, s_cn, s_oey, s_lss, s_wm, s_z;
    reg       s_s0, s_s3, s_q0, s_q3;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29203: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29203: cannot open files"); $finish; end

        // The chip has no reset; start from all-zero state to match the model.
        for (k = 0; k < 16; k = k + 1) dut.u_ram.mem[k] = 4'h0;
        dut.u_q.Q = 4'h0;
        dut.u_sc.Q = 1'b0;

        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                        s_i, s_ien, s_a, s_b, s_we, s_ea, s_da, s_oeb, s_db, s_cn, s_oey,
                        s_y, s_lss, s_wm, s_z, s_s0, s_s3, s_q0, s_q3);
            if (n == 19) begin
                {I, IEN_n, A, B, WE_n, EA, DA, OEB_n, DB_in, CN, OEY_n, Y_in} =
                    {s_i, s_ien, s_a, s_b, s_we, s_ea, s_da, s_oeb, s_db, s_cn, s_oey, s_y};
                {LSS_n, WRITE_MSS_in, Zext, SIO0_in, SIO3_in, QIO0_in, QIO3_in} =
                    {s_lss, s_wm, s_z, s_s0, s_s3, s_q0, s_q3};
                #5;
                $fwrite(ft, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h",
                        Y_out, Y_oe, DB_out, DB_oe, DA_out, DA_oe, CN4, G_n_N, P_n_OVR, Z_out, Z_line,
                        WRITE_MSS_out, WRITE_MSS_oe, SIO0_out, SIO0_oe, SIO3_out, SIO3_oe,
                        QIO0_out, QIO0_oe, QIO3_out, QIO3_oe);
                CP = 1; #5; CP = 0; #1;
                $fwrite(ft, " %h %h", dut.u_q.Q, dut.u_sc.Q);
                for (k = 0; k < 16; k = k + 1) $fwrite(ft, " %h", dut.u_ram.mem[k]);
                $fwrite(ft, "\n");
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29203: ran %0d cycles", cycles);
        $finish;
    end
endmodule
