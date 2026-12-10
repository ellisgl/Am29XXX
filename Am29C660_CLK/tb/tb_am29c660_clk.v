`timescale 1ns/1ps
`default_nettype none
// One Am29C660_CLK against the Am29C660 model (tools/am29c660_clk_model.py),
// one CLK edge per line, after the line is applied in ordered steps, so that no latch sees its data change as
// it closes: (1) close the latches whose enable goes LOW, (2a) change data
// and check bits, (2b) change the controls, (3) open the latches whose
// enable goes HIGH. The model follows the same steps.
//   +stim=<file>   DATA CB LE_IN LE_OUT LE_DIAG CODE_ID DIAG_MODE CORRECT
//                  OE_BYTE_n OE_SC_n (hex)
//   +trace=<file>  DATA_out DATA_oe SC SC_oe ERROR_n MULT_n DIL CL DL
module tb_am29c660_clk;
    reg  [31:0] DATA_in = 0;
    reg  [7:0]  CB = 0;
    reg  [1:0]  CODE_ID = 0, DIAG_MODE = 0;
    reg  [3:0]  OE_BYTE_n = 4'hF;
    reg         CLK = 0, LE_IN = 0, LE_OUT = 0, LE_DIAG = 0, CORRECT = 0, OE_SC_n = 1;
    wire [31:0] DATA_out;
    wire [3:0]  DATA_oe;
    wire [7:0]  SC;
    wire        SC_oe, ERROR_n, MULT_n;

    am29c660_clk u (.CLK(CLK), .DATA_in(DATA_in), .DATA_out(DATA_out), .DATA_oe(DATA_oe), .CB(CB),
                .LE_IN(LE_IN), .LE_OUT_GENERATE(LE_OUT), .LE_DIAG(LE_DIAG), .CODE_ID(CODE_ID),
                .DIAG_MODE(DIAG_MODE), .CORRECT(CORRECT), .OE_BYTE_n(OE_BYTE_n), .OE_SC_n(OE_SC_n),
                .SC(SC), .SC_oe(SC_oe), .ERROR_n(ERROR_n), .MULT_n(MULT_n));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [31:0] s_d;
    reg [7:0]  s_cb;
    reg [3:0]  s_oeb;
    reg [1:0]  s_id, s_dm;
    reg        s_lein, s_leout, s_lediag, s_corr, s_oesc;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29c660_clk: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29c660_clk: cannot open files"); $finish; end
        u.u_dil.R = 0; u.u_cl.R = 0; u.u_dl.R = 0; u.u_dol.R = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h\n", s_d, s_cb, s_lein, s_leout, s_lediag,
                        s_id, s_dm, s_corr, s_oeb, s_oesc);
            if (n == 10) begin
                if (!s_lein)   LE_IN = 0;
                if (!s_leout)  LE_OUT = 0;
                if (!s_lediag) LE_DIAG = 0;
                #2;
                {DATA_in, CB} = {s_d, s_cb};
                #1;
                {CODE_ID, DIAG_MODE, CORRECT, OE_BYTE_n, OE_SC_n} = {s_id, s_dm, s_corr, s_oeb, s_oesc};
                #1;
                {LE_IN, LE_OUT, LE_DIAG} = {s_lein, s_leout, s_lediag};
                #4; CLK = 1; #2;
                $fwrite(ft, "%h %h %h %h %h %h %h %h %h\n", DATA_out, DATA_oe, SC, SC_oe,
                        ERROR_n, MULT_n, u.u_dil.Q, u.u_cl.Q, u.u_dl.Q);
                CLK = 0;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29c660_clk: ran %0d cycles", cycles);
        $finish;
    end
endmodule
