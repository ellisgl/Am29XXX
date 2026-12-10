`timescale 1ns/1ps
`default_nettype none
// Four Am29203 slices as a 16-bit ALU: LSS, two IS, MSS, ripple carry. Shows
// the wiring a reuser needs:
//   - CN4 of each slice -> CN of the next;
//   - SIO3/QIO3 of each slice tied to SIO0/QIO0 of the next, direction decided
//     by the slices (an undriven line reads HIGH, like a floating TTL input);
//   - Z of every slice on one open-collector line;
//   - WE_n of every slice from WRITE of the LSS;
//   - LSS_n LOW at slice 0; WRITE/MSS HIGH at the IS slices, LOW at the MSS.
// The array's end shift pins can be tied crosswise for double-length shifts
// (LINK) and the LSS carry-in can be taken from Z (CNZ), as the multiply and
// divide microprograms need.
//   +stim=<file>   see tools/am29203_model.py
//   +trace=<file>  see tools/am29203_model.py
module tb_am29203_cascade;
    localparam N = 4;

    reg  [8:0]  I = 0;
    reg  [3:0]  A = 0, B = 0;
    reg  [15:0] DA = 0, DB_in = 0, Y_in = 0;
    reg         IEN_n = 1, EA = 0, OEB_n = 1, CN = 0, OEY_n = 1, CP = 0, Zext = 1;
    reg         SIO0_ext = 1, SIO15_ext = 1, QIO0_ext = 1, QIO15_ext = 1;
    reg  [1:0]  LINK = 0;
    reg         CNZ = 0;

    wire [N:0]    c;
    wire [15:0]   y_out, db_out;
    wire [N-1:0]  y_oe, db_oe, gn, pn, z_out, wr_out, wr_oe;
    wire [N-1:0]  s0_out, s0_oe, s3_out, s3_oe, q0_out, q0_oe, q3_out, q3_oe;
    wire [N-1:0]  s0_in, s3_in, q0_in, q3_in;
    wire          z_line = (&z_out) & Zext;
    wire          we_n   = wr_out[0];
    wire [15:0]   y_bus;

    assign c[0] = CNZ ? z_line : CN;

    // Array ends: external value, or crosswise for double-length shifts.
    assign s0_in[0]   = (LINK[0] && q3_oe[N-1]) ? q3_out[N-1] : SIO0_ext;
    assign q3_in[N-1] = (LINK[0] && s0_oe[0])   ? s0_out[0]   : QIO15_ext;
    assign q0_in[0]   = (LINK[1] && s3_oe[N-1]) ? s3_out[N-1] : QIO0_ext;
    assign s3_in[N-1] = (LINK[1] && q0_oe[0])   ? q0_out[0]   : SIO15_ext;

    genvar k;
    generate
        for (k = 0; k < N; k = k + 1) begin : sl
            if (k < N - 1) begin : lk
                assign s3_in[k]   = s3_oe[k] ? s3_out[k] : (s0_oe[k+1] ? s0_out[k+1] : 1'b1);
                assign s0_in[k+1] = s3_in[k];
                assign q3_in[k]   = q3_oe[k] ? q3_out[k] : (q0_oe[k+1] ? q0_out[k+1] : 1'b1);
                assign q0_in[k+1] = q3_in[k];
            end
            assign y_bus[4*k +: 4] = y_oe[k] ? y_out[4*k +: 4] : Y_in[4*k +: 4];

            am29203 u (.CP(CP), .I(I), .IEN_n(IEN_n), .A(A), .B(B), .WE_n(we_n), .EA(EA),
                      .DA_in(DA[4*k +: 4]), .DA_out(), .DA_oe(), .OEB_n(OEB_n), .DB_in(DB_in[4*k +: 4]),
                      .DB_out(db_out[4*k +: 4]), .DB_oe(db_oe[k]),
                      .CN(c[k]), .OEY_n(OEY_n), .Y_in(Y_in[4*k +: 4]),
                      .Y_out(y_out[4*k +: 4]), .Y_oe(y_oe[k]),
                      .CN4(c[k+1]), .G_n_N(gn[k]), .P_n_OVR(pn[k]),
                      .Z_in(z_line), .Z_out(z_out[k]),
                      .LSS_n(k != 0), .WRITE_MSS_in(k != N - 1),
                      .WRITE_MSS_out(wr_out[k]), .WRITE_MSS_oe(wr_oe[k]),
                      .SIO0_in(s0_in[k]), .SIO0_out(s0_out[k]), .SIO0_oe(s0_oe[k]),
                      .SIO3_in(s3_in[k]), .SIO3_out(s3_out[k]), .SIO3_oe(s3_oe[k]),
                      .QIO0_in(q0_in[k]), .QIO0_out(q0_out[k]), .QIO0_oe(q0_oe[k]),
                      .QIO3_in(q3_in[k]), .QIO3_out(q3_out[k]), .QIO3_oe(q3_oe[k]));
        end
    endgenerate

    // Both ends of an internal shift line must never drive at once, and only
    // the LSS may drive its WRITE/MSS pin. Checked once the inputs have
    // settled (zero-time glitches while the slices see a new instruction at
    // slightly different delta cycles are not real contention).
    task check_drivers;
        begin
            if ((s3_oe[N-2:0] & s0_oe[N-1:1]) != 0 || (q3_oe[N-2:0] & q0_oe[N-1:1]) != 0)
                $display("FAIL tb_am29203_cascade: shift line driven from both ends at %0t", $time);
            if (wr_oe != 4'b0001)
                $display("FAIL tb_am29203_cascade: WRITE/MSS driven by a non-LSS slice at %0t", $time);
        end
    endtask

    wire sio0_line  = s0_oe[0]   ? s0_out[0]   : s0_in[0];
    wire qio0_line  = q0_oe[0]   ? q0_out[0]   : q0_in[0];
    wire sio15_line = s3_oe[N-1] ? s3_out[N-1] : s3_in[N-1];
    wire qio15_line = q3_oe[N-1] ? q3_out[N-1] : q3_in[N-1];

    reg [8*256-1:0] stim_name, trace_name;
    integer fs, ft, n, w, cycles;
    reg [8:0]  s_i;
    reg [3:0]  s_a, s_b;
    reg [15:0] s_da, s_db, s_y;
    reg [1:0]  s_link;
    reg        s_ien, s_ea, s_oeb, s_cn, s_oey, s_z, s_s0, s_s15, s_q0, s_q15, s_cnz;

    initial begin
        if (!$value$plusargs("stim=%s", stim_name) || !$value$plusargs("trace=%s", trace_name)) begin
            $display("FAIL tb_am29203_cascade: need +stim= and +trace="); $finish;
        end
        fs = $fopen(stim_name, "r");
        ft = $fopen(trace_name, "w");
        if (fs == 0 || ft == 0) begin $display("FAIL tb_am29203_cascade: cannot open files"); $finish; end

        for (w = 0; w < 16; w = w + 1) begin
            sl[0].u.u_ram.mem[w] = 4'h0; sl[1].u.u_ram.mem[w] = 4'h0;
            sl[2].u.u_ram.mem[w] = 4'h0; sl[3].u.u_ram.mem[w] = 4'h0;
        end
        sl[0].u.u_q.Q = 4'h0; sl[1].u.u_q.Q = 4'h0; sl[2].u.u_q.Q = 4'h0; sl[3].u.u_q.Q = 4'h0;
        sl[0].u.u_sc.Q = 1'b0; sl[1].u.u_sc.Q = 1'b0; sl[2].u.u_sc.Q = 1'b0; sl[3].u.u_sc.Q = 1'b0;

        cycles = 0;
        while (!$feof(fs)) begin
            n = $fscanf(fs, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                        s_i, s_ien, s_a, s_b, s_ea, s_da, s_oeb, s_db, s_cn, s_oey, s_y,
                        s_z, s_s0, s_s15, s_q0, s_q15, s_link, s_cnz);
            if (n == 18) begin
                {I, IEN_n, A, B, EA, DA, OEB_n, DB_in, CN, OEY_n, Y_in, Zext} =
                    {s_i, s_ien, s_a, s_b, s_ea, s_da, s_oeb, s_db, s_cn, s_oey, s_y, s_z};
                {SIO0_ext, SIO15_ext, QIO0_ext, QIO15_ext, LINK, CNZ} =
                    {s_s0, s_s15, s_q0, s_q15, s_link, s_cnz};
                #5;
                check_drivers;
                $fwrite(ft, "%h %h %h %h %h %h %h %h %h %h %h %h",
                        y_bus, c[N], gn[N-1], pn[N-1], z_line, we_n, gn[N-2:0], pn[N-2:0],
                        sio0_line, sio15_line, qio0_line, qio15_line);
                CP = 1; #5; CP = 0; #1;
                $fwrite(ft, " %h %h", {sl[3].u.u_q.Q, sl[2].u.u_q.Q, sl[1].u.u_q.Q, sl[0].u.u_q.Q}, sl[3].u.u_sc.Q);
                for (w = 0; w < 16; w = w + 1)
                    $fwrite(ft, " %h", {sl[3].u.u_ram.mem[w], sl[2].u.u_ram.mem[w],
                                        sl[1].u.u_ram.mem[w], sl[0].u.u_ram.mem[w]});
                $fwrite(ft, "\n");
                cycles = cycles + 1;
            end
        end
        $fclose(fs); $fclose(ft);
        $display("tb_am29203_cascade: ran %0d cycles", cycles);
        $finish;
    end
endmodule
