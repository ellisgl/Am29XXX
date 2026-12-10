`timescale 1ns/1ps
`default_nettype none
// One Am29338 against tools/am29338_model.py. Per stimulus line: the inputs
// change with both clocks HIGH; the clocks whose pulse bit (QP, DQP) is set
// go LOW (the "mid" sample is taken then) and rise again; then the final
// sample and the RAM are written.
//   +stim=<file>   D PD BQ BSW QEN_n BDQ DQEN_n OE_n RESET_n RXMIT_n POS QP DQP
//   +trace=<file>  Y PY PYERR | Y Y_oe PY PYERR PDERR FULL AFULL EMPTY AEMPTY CNT | M0..M127
module tb_am29338;
    reg  [31:0] D = 0;
    reg  [3:0]  PD = 0, BDQ = 1;
    reg  [1:0]  BQ = 0, BSW = 0, POS = 0;
    reg         QCLK = 1, DQCLK = 1, QEN_n = 1, DQEN_n = 1, OE_n = 0, RESET_n = 1, RXMIT_n = 1;
    wire [31:0] Y;
    wire [3:0]  PY;
    wire [6:0]  CNT;
    wire        Y_oe, PDERR, PYERR, FULL, A_FULL, EMPTY, A_EMPTY;

    am29338 u (.QCLK(QCLK), .QEN_n(QEN_n), .DQCLK(DQCLK), .DQEN_n(DQEN_n),
               .RESET_n(RESET_n), .RXMIT_n(RXMIT_n), .D(D), .PD(PD), .BQ(BQ), .BSW(BSW),
               .BDQ(BDQ), .POS(POS), .OE_n(OE_n), .Y(Y), .PY(PY), .Y_oe(Y_oe),
               .PDERR(PDERR), .PYERR(PYERR), .FULL(FULL), .A_FULL(A_FULL),
               .EMPTY(EMPTY), .A_EMPTY(A_EMPTY), .CNT(CNT));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, k, cycles;
    reg [31:0] s_d;
    reg [3:0]  s_pd, s_bdq;
    reg [1:0]  s_bq, s_bsw, s_pos;
    reg        s_qen, s_dqen, s_oe, s_rst, s_rx, s_qp, s_dqp;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29338: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29338: cannot open files"); $finish; end
        for (k = 0; k < 32; k = k + 1) begin
            u.g_slice[0].u_ms.u_ram.mem[k] = 0; u.g_slice[1].u_ms.u_ram.mem[k] = 0;
            u.g_slice[2].u_ms.u_ram.mem[k] = 0; u.g_slice[3].u_ms.u_ram.mem[k] = 0;
        end
        cycles = 0;
        #1;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                        s_d, s_pd, s_bq, s_bsw, s_qen, s_bdq, s_dqen, s_oe, s_rst, s_rx, s_pos, s_qp, s_dqp);
            if (n == 13) begin
                {D, PD, BQ, BSW, QEN_n, BDQ, DQEN_n, OE_n, RESET_n, RXMIT_n, POS} =
                    {s_d, s_pd, s_bq, s_bsw, s_qen, s_bdq, s_dqen, s_oe, s_rst, s_rx, s_pos};
                #2;
                if (s_qp)  QCLK = 0;
                if (s_dqp) DQCLK = 0;
                #3;
                $fwrite(ft, "%h %h %h |", Y, PY, PYERR);
                #2;
                QCLK = 1; DQCLK = 1;
                #3;
                $fwrite(ft, " %h %h %h %h %h %h %h %h %h %h |", Y, Y_oe, PY, PYERR, PDERR,
                        FULL, A_FULL, EMPTY, A_EMPTY, CNT);
                for (k = 0; k < 128; k = k + 1)
                    case (k % 4)
                        0: $fwrite(ft, " %h", u.g_slice[0].u_ms.u_ram.mem[(k / 4) % 32]);
                        1: $fwrite(ft, " %h", u.g_slice[1].u_ms.u_ram.mem[(k / 4) % 32]);
                        2: $fwrite(ft, " %h", u.g_slice[2].u_ms.u_ram.mem[(k / 4) % 32]);
                        default: $fwrite(ft, " %h", u.g_slice[3].u_ms.u_ram.mem[(k / 4) % 32]);
                    endcase
                $fwrite(ft, "\n");
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29338: ran %0d cycles", cycles);
        $finish;
    end
endmodule
