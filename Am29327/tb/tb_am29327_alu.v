// Am29C327 ALU alone, flow-through: one operation per stimulus line
// (mode I RM SDF P pdbl Q qdbl T tdbl), result Y and flags traced.
`timescale 1ns / 1ps
module tb_am29327_alu;
    reg         CLK = 1'b0;
    reg  [20:0] mode = 0;
    reg  [13:0] I = 0;
    reg  [2:0]  RM = 0;
    reg         SDF = 0, pdbl = 1, qdbl = 1, tdbl = 1;
    reg  [63:0] P = 0, Q = 0, T = 0;
    wire [63:0] Y;
    wire [6:0]  Yfl;
    wire [3:0]  tsel_e;
    wire        tint_e, Ysdf;
    am29327_alu dut (.CLK(CLK), .mode(mode), .I(I), .RM(RM), .SDF(SDF), .TSEL(4'd0), .P(P), .Q(Q), .T(T),
                     .pdbl(pdbl), .qdbl(qdbl), .tdbl(tdbl), .tsel_e(tsel_e), .tint_e(tint_e),
                     .Y(Y), .Yfl(Yfl), .Ysdf(Ysdf));
    reg [63:0] m, i, rm, sdf, p, pd, q, qd, t, td;
    integer fs, ft, n;
    reg [1023:0] stim, trace;
    initial begin
        if (!$value$plusargs("stim=%s", stim)) stim = "build/alu_stim.txt";
        if (!$value$plusargs("trace=%s", trace)) trace = "build/alu_trace.txt";
        fs = $fopen(stim, "r");
        ft = $fopen(trace, "w");
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h\n", m, i, rm, sdf, p, pd, q, qd, t, td);
            if (n == 10) begin
                mode = m[20:0];  I = i[13:0];  RM = rm[2:0];  SDF = sdf[0];
                P = p;  pdbl = pd[0];  Q = q;  qdbl = qd[0];  T = t;  tdbl = td[0];
                #5 $fwrite(ft, "%h %h\n", Y, Yfl);
                #5;
            end
        end
        $fclose(ft);
        $finish;
    end
endmodule
