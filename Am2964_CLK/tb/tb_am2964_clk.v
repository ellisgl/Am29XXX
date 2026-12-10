`timescale 1ns/1ps
`default_nettype none
// Am2964_CLK test: the Am2964 test with one CLK pulse per stimulus line,
// after the inputs settle. The outputs are sampled after the edge and checked
// with the Am2964 model.
//   +stim=<file>   see ../Am2964/tools/am2964_model.py
//   +trace=<file>
module tb_am2964_clk;
    reg  [15:0] A = 0;
    reg  [1:0]  RSEL = 0;
    reg         CLK = 0;
    reg         LE = 0, MSEL = 0, RFSH_n = 1, RASI_n = 1, CASI_n = 1, CLR_n = 1, TC128 = 0;
    wire [7:0]  Q;
    wire [3:0]  RAS_n;
    wire        CASO_n, TC_n;

    am2964_clk u (.CLK(CLK), .A(A), .RSEL(RSEL), .LE(LE), .MSEL(MSEL), .RFSH_n(RFSH_n), .RASI_n(RASI_n),
              .CASI_n(CASI_n), .CLR_n(CLR_n), .TC128(TC128), .Q(Q), .RAS_n(RAS_n),
              .CASO_n(CASO_n), .TC_n(TC_n));

    // No reset; start the latches and counter at zero to match the model.
    initial begin u.u_row.R = 0; u.u_col.R = 0; u.u_bank.R = 0; u.u_rc.CNT = 0; u.u_rc.RFC_R = 1; end

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [15:0] s_a;
    reg [1:0]  s_rsel;
    reg        s_le, s_msel, s_rfsh, s_rasi, s_casi, s_clr, s_tc;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am2964_clk: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am2964_clk: cannot open files"); $finish; end
        cycles = 0;
        #1;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h\n", s_a, s_rsel, s_le, s_msel,
                        s_rfsh, s_rasi, s_casi, s_clr, s_tc);
            if (n == 9) begin
                LE = 0;                                   #1;
                {A, RSEL, MSEL, CASI_n, TC128} = {s_a, s_rsel, s_msel, s_casi, s_tc}; #1;
                LE = s_le;                                #1;
                CLR_n = s_clr;                            #1;
                {RFSH_n, RASI_n} = {s_rfsh, s_rasi};      #2;
                CLK = 1; #1; CLK = 0; #2;
                $fwrite(ft, "%h %h %h %h %h %h %h %h\n", Q, RAS_n, CASO_n, TC_n,
                        ~u.u_rc.CNT, u.row, u.col, u.bank);
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am2964_clk: ran %0d cycles", cycles);
        $finish;
    end
endmodule
