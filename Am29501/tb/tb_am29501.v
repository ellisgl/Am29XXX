`timescale 1ns/1ps
`default_nettype none
// One Am29501 against tools/am29501_model.py: per line, inputs applied, the
// outputs sampled, then a rising CP edge and the register file sampled.
//   +stim=<file>   I CIN SEIN MI DIO_in MIO_in (hex)
//   +trace=<file>  DIO_out DIO_oe MIO_out MIO_oe COUT P_n G_n OVR ZERO SEOUT
//                  A1 A2 A3 B1 B2 B3 (after the edge)
module tb_am29501;
    reg  [28:0] I = 29'h3;
    reg  [7:0]  MI = 0, DIO_in = 0, MIO_in = 0;
    reg         CP = 0, CIN = 0, SEIN = 0;
    wire [7:0]  DIO_out, MIO_out;
    wire        DIO_oe, MIO_oe, COUT, P_n, G_n, OVR, ZERO, SEOUT;

    am29501 u (.CP(CP), .I(I), .CIN(CIN), .SEIN(SEIN), .MI(MI), .DIO_in(DIO_in),
               .DIO_out(DIO_out), .DIO_oe(DIO_oe), .MIO_in(MIO_in), .MIO_out(MIO_out),
               .MIO_oe(MIO_oe), .COUT(COUT), .P_n(P_n), .G_n(G_n), .OVR(OVR), .ZERO(ZERO),
               .SEOUT(SEOUT));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [28:0] s_i;
    reg [7:0]  s_mi, s_d, s_m;
    reg        s_c, s_se;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29501: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29501: cannot open files"); $finish; end
        u.u_a1.Q = 0; u.u_a2.Q = 0; u.u_a3.Q = 0; u.u_b1.Q = 0; u.u_b2.Q = 0; u.u_b3.Q = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h\n", s_i, s_c, s_se, s_mi, s_d, s_m);
            if (n == 6) begin
                {I, CIN, SEIN, MI, DIO_in, MIO_in} = {s_i, s_c, s_se, s_mi, s_d, s_m};
                #5;
                $fwrite(ft, "%h %h %h %h %h %h %h %h %h %h", DIO_out, DIO_oe, MIO_out, MIO_oe,
                        COUT, P_n, G_n, OVR, ZERO, SEOUT);
                CP = 1; #4;
                $fwrite(ft, " %h %h %h %h %h %h\n", u.u_a1.Q, u.u_a2.Q, u.u_a3.Q, u.u_b1.Q,
                        u.u_b2.Q, u.u_b3.Q);
                CP = 0; #1;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29501: ran %0d cycles", cycles);
        $finish;
    end
endmodule
