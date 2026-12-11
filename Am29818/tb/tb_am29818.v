`timescale 1ns/1ps
`default_nettype none
// One Am29818 against tools/am29818_model.py: per line, inputs applied, the
// outputs sampled, then a rising edge on DCLK and/or PCLK (as the line says,
// together when both) and the registers sampled.
//   +stim=<file>   DCK PCK MODE SDI OEY_n D_in Y_in (hex)
//   +trace=<file>  SDO D_out D_oe Y_out Y_oe S P DOE (after the edges)
module tb_am29818;
    reg  [7:0] D_in = 0, Y_in = 0;
    reg        DCLK = 0, PCLK = 0, MODE = 0, SDI = 0, OEY_n = 1;
    wire [7:0] D_out, Y_out;
    wire       SDO, D_oe, Y_oe;

    am29818 u (.DCLK(DCLK), .PCLK(PCLK), .MODE(MODE), .SDI(SDI), .SDO(SDO), .OEY_n(OEY_n),
               .D_in(D_in), .D_out(D_out), .D_oe(D_oe), .Y_in(Y_in), .Y_out(Y_out), .Y_oe(Y_oe));

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, cycles;
    reg [7:0] s_d, s_y;
    reg       s_dck, s_pck, s_mode, s_sdi, s_oey;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29818: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29818: cannot open files"); $finish; end
        u.u_sr.S = 0; u.u_pr.P = 0; u.u_oe.DOE = 0;
        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h\n", s_dck, s_pck, s_mode, s_sdi, s_oey, s_d, s_y);
            if (n == 7) begin
                {MODE, SDI, OEY_n, D_in, Y_in} = {s_mode, s_sdi, s_oey, s_d, s_y};
                #5;
                $fwrite(ft, "%h %h %h %h %h", SDO, D_out, D_oe, Y_out, Y_oe);
                {DCLK, PCLK} = {s_dck, s_pck}; #4;
                $fwrite(ft, " %h %h %h\n", u.u_sr.S, u.u_pr.P, u.u_oe.DOE);
                {DCLK, PCLK} = 2'b00; #1;
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29818: ran %0d cycles", cycles);
        $finish;
    end
endmodule
