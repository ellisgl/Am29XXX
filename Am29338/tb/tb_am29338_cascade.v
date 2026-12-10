`timescale 1ns/1ps
`default_nettype none
// Four Am29338s cascaded horizontally (Figures 3 and 4): common D, PD, BQ,
// BSW, BDQ and clocks; POS 0 (least significant) to 3. Checked against four
// copies of the model (tools/am29338_model.py ccheck): the 128-bit Y and the
// flags and count of the POS 0 chip. Synchronous mode: QCLK and DQCLK are one
// clock, pulsed every line.
//   +stim=<file>   D PD BQ BSW QEN_n BDQ DQEN_n OE_n RESET_n RXMIT_n
//   +trace=<file>  Y FULL AFULL EMPTY AEMPTY CNT
module tb_am29338_cascade;
    reg  [31:0] D = 0;
    reg  [3:0]  PD = 0, BDQ = 1;
    reg  [1:0]  BQ = 0, BSW = 0;
    reg         CLK = 1, QEN_n = 1, DQEN_n = 1, OE_n = 0, RESET_n = 1, RXMIT_n = 1;
    wire [127:0] Y;
    wire [15:0]  PY;
    wire [3:0]   y_oe, pderr, pyerr, full, a_full, empty, a_empty;
    wire [27:0]  cnt;

    genvar k;
    generate
        for (k = 0; k < 4; k = k + 1) begin : g_chip
            am29338 u (.QCLK(CLK), .QEN_n(QEN_n), .DQCLK(CLK), .DQEN_n(DQEN_n),
                       .RESET_n(RESET_n), .RXMIT_n(RXMIT_n), .D(D), .PD(PD), .BQ(BQ), .BSW(BSW),
                       .BDQ(BDQ), .POS(k[1:0]), .OE_n(OE_n), .Y(Y[32*k +: 32]), .PY(PY[4*k +: 4]),
                       .Y_oe(y_oe[k]), .PDERR(pderr[k]), .PYERR(pyerr[k]), .FULL(full[k]),
                       .A_FULL(a_full[k]), .EMPTY(empty[k]), .A_EMPTY(a_empty[k]),
                       .CNT(cnt[7*k +: 7]));
        end
    endgenerate

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, w, cycles;
    reg [31:0] s_d;
    reg [3:0]  s_pd, s_bdq;
    reg [1:0]  s_bq, s_bsw;
    reg        s_qen, s_dqen, s_oe, s_rst, s_rx;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29338_cascade: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29338_cascade: cannot open files"); $finish; end
        for (w = 0; w < 32; w = w + 1) begin
            g_chip[0].u.g_slice[0].u_ms.u_ram.mem[w] = 0; g_chip[0].u.g_slice[1].u_ms.u_ram.mem[w] = 0;
            g_chip[0].u.g_slice[2].u_ms.u_ram.mem[w] = 0; g_chip[0].u.g_slice[3].u_ms.u_ram.mem[w] = 0;
            g_chip[1].u.g_slice[0].u_ms.u_ram.mem[w] = 0; g_chip[1].u.g_slice[1].u_ms.u_ram.mem[w] = 0;
            g_chip[1].u.g_slice[2].u_ms.u_ram.mem[w] = 0; g_chip[1].u.g_slice[3].u_ms.u_ram.mem[w] = 0;
            g_chip[2].u.g_slice[0].u_ms.u_ram.mem[w] = 0; g_chip[2].u.g_slice[1].u_ms.u_ram.mem[w] = 0;
            g_chip[2].u.g_slice[2].u_ms.u_ram.mem[w] = 0; g_chip[2].u.g_slice[3].u_ms.u_ram.mem[w] = 0;
            g_chip[3].u.g_slice[0].u_ms.u_ram.mem[w] = 0; g_chip[3].u.g_slice[1].u_ms.u_ram.mem[w] = 0;
            g_chip[3].u.g_slice[2].u_ms.u_ram.mem[w] = 0; g_chip[3].u.g_slice[3].u_ms.u_ram.mem[w] = 0;
        end
        cycles = 0;
        #1;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h\n",
                        s_d, s_pd, s_bq, s_bsw, s_qen, s_bdq, s_dqen, s_oe, s_rst, s_rx);
            if (n == 10) begin
                {D, PD, BQ, BSW, QEN_n, BDQ, DQEN_n, OE_n, RESET_n, RXMIT_n} =
                    {s_d, s_pd, s_bq, s_bsw, s_qen, s_bdq, s_dqen, s_oe, s_rst, s_rx};
                #2; CLK = 0; #5; CLK = 1; #3;
                $fwrite(ft, "%h %h %h %h %h %h\n", Y, full[0], a_full[0], empty[0], a_empty[0], cnt[6:0]);
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29338_cascade: ran %0d cycles", cycles);
        $finish;
    end
endmodule
