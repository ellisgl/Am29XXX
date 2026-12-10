`timescale 1ns/1ps
`default_nettype none
// Exhaustive test: every one of the 512 input combinations against the
// datasheet truth table, as written out by tools/am2902_model.py vectors.
//   +vec=<file>   lines: CN Gi_n Pi_n  CNX CNY CNZ G_n P_n (hex)
module tb_am2902;
    reg        CN = 0;
    reg  [3:0] Gi_n = 0, Pi_n = 0;
    wire       CNX, CNY, CNZ, G_n, P_n;

    am2902 dut (.CN(CN), .Gi_n(Gi_n), .Pi_n(Pi_n),
                .CNX(CNX), .CNY(CNY), .CNZ(CNZ), .G_n(G_n), .P_n(P_n));

    reg [8*256-1:0] vec_name;
    integer fv, n, count, bad;
    reg       v_cn, e_x, e_y, e_z, e_g, e_p;
    reg [3:0] v_g, v_p;

    initial begin
        if (!$value$plusargs("vec=%s", vec_name)) begin
            $display("FAIL tb_am2902: need +vec="); $finish;
        end
        fv = $fopen(vec_name, "r");
        if (fv == 0) begin $display("FAIL tb_am2902: cannot open %0s", vec_name); $finish; end
        count = 0; bad = 0;
        while (!$feof(fv)) begin
            n = $fscanf(fv, "%h %h %h %h %h %h %h %h\n", v_cn, v_g, v_p, e_x, e_y, e_z, e_g, e_p);
            if (n == 8) begin
                {CN, Gi_n, Pi_n} = {v_cn, v_g, v_p};
                #1;
                if ({CNX, CNY, CNZ, G_n, P_n} !== {e_x, e_y, e_z, e_g, e_p}) begin
                    bad = bad + 1;
                    if (bad <= 5)
                        $display("Cn=%b Gi_n=%b Pi_n=%b: got %b%b%b%b%b want %b%b%b%b%b",
                                 v_cn, v_g, v_p, CNX, CNY, CNZ, G_n, P_n, e_x, e_y, e_z, e_g, e_p);
                end
                count = count + 1;
            end
        end
        $fclose(fv);
        if (count != 512 || bad != 0)
            $display("FAIL tb_am2902 (%0d vectors, %0d wrong)", count, bad);
        else
            $display("PASS tb_am2902 (all 512 input combinations)");
        $finish;
    end
endmodule
