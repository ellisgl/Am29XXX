`timescale 1ns/1ps
`default_nettype none
// One Am29334 against tools/am29334_model.py. Each stimulus line is applied
// in three ordered steps (see below) and held; the outputs and the RAM are
// then written to the trace.
//   +stim=<file>   ARA AWA ARB AWB DA DB WEAC_n WEAL_n WEAH_n WEBC_n WEBL_n
//                  WEBH_n LEA LEB OEA_n OEB_n (hex)
//   +trace=<file>  YA YA_oe YB YB_oe | M0 .. M63
module tb_am29334;
    reg  [5:0]  ARA = 0, AWA = 0, ARB = 0, AWB = 0;
    reg  [17:0] DA = 0, DB = 0;
    reg         WEAC_n = 1, WEAL_n = 1, WEAH_n = 1, WEBC_n = 1, WEBL_n = 1, WEBH_n = 1;
    reg         LEA = 0, LEB = 0, OEA_n = 1, OEB_n = 1;
    wire [17:0] YA, YB;
    wire        YA_oe, YB_oe;

    am29334 u (.ARA(ARA), .AWA(AWA), .ARB(ARB), .AWB(AWB), .DA(DA), .DB(DB),
               .WEAC_n(WEAC_n), .WEAL_n(WEAL_n), .WEAH_n(WEAH_n),
               .WEBC_n(WEBC_n), .WEBL_n(WEBL_n), .WEBH_n(WEBH_n),
               .LEA(LEA), .LEB(LEB), .OEA_n(OEA_n), .OEB_n(OEB_n),
               .YA(YA), .YA_oe(YA_oe), .YB(YB), .YB_oe(YB_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, w, cycles;
    reg [5:0]  s_ara, s_awa, s_arb, s_awb;
    reg [17:0] s_da, s_db;
    reg        s_wac, s_wal, s_wah, s_wbc, s_wbl, s_wbh, s_lea, s_leb, s_oea, s_oeb;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29334: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29334: cannot open files"); $finish; end
        for (w = 0; w < 64; w = w + 1) begin u.u_ram.mem_lo[w] = 0; u.u_ram.mem_hi[w] = 0; end
        u.u_la.Q = 0; u.u_lb.Q = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                        s_ara, s_awa, s_arb, s_awb, s_da, s_db, s_wac, s_wal, s_wah,
                        s_wbc, s_wbl, s_wbh, s_lea, s_leb, s_oea, s_oeb);
            if (n == 16) begin
                // Change the inputs in the order the setup and hold times
                // ask for: (1) end the byte writes and close the latches that
                // close, (2) change addresses, data and WEC and open the
                // latches that open, (3) start the new byte writes.
                {WEAL_n, WEAH_n, WEBL_n, WEBH_n} = 4'b1111;
                if (!s_lea) LEA = 0;
                if (!s_leb) LEB = 0;
                #2;
                {ARA, AWA, ARB, AWB, DA, DB} = {s_ara, s_awa, s_arb, s_awb, s_da, s_db};
                {WEAC_n, WEBC_n, LEA, LEB, OEA_n, OEB_n} = {s_wac, s_wbc, s_lea, s_leb, s_oea, s_oeb};
                #2;
                {WEAL_n, WEAH_n, WEBL_n, WEBH_n} = {s_wal, s_wah, s_wbl, s_wbh};
                #6;
                $fwrite(ft, "%h %h %h %h |", YA, YA_oe, YB, YB_oe);
                for (w = 0; w < 64; w = w + 1) $fwrite(ft, " %h", {u.u_ram.mem_hi[w], u.u_ram.mem_lo[w]});
                $fwrite(ft, "\n");
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29334: ran %0d cycles", cycles);
        $finish;
    end
endmodule
