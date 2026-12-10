`default_nettype none
`timescale 1ns/1ps
// Self-checking test for ram, acc and dle.
module tb_am29116_storage;
    reg         CP = 0;
    always #5 CP = ~CP;

    integer errors = 0;
    task check(input [255:0] what, input [15:0] got, input [15:0] exp);
        if (got !== exp) begin
            $display("FAIL %0s: got %h expected %h", what, got, exp);
            errors = errors + 1;
        end
    endtask

    // ---- RAM ----
    reg         r_we = 0, r_byte = 0;
    reg  [4:0]  r_addr = 0;
    reg  [15:0] r_din = 0;
    wire [15:0] r_dout;
    am29116_ram u_ram (.CP(CP), .WE(r_we), .BYTE(r_byte), .ADDR(r_addr), .Din(r_din), .Dout(r_dout));

    // ---- ACC ----
    reg         a_we = 0, a_byte = 0;
    reg  [15:0] a_d = 0;
    wire [15:0] a_q;
    am29116_acc u_acc (.CP(CP), .WE(a_we), .BYTE(a_byte), .D(a_d), .Q(a_q));

    // ---- Data latch ----
    reg         dl_en = 0;
    reg  [15:0] dl_d = 0;
    wire [15:0] dl_q;
    am29116_dle u_dle (.CP(CP), .DLE(dl_en), .D(dl_d), .OWN(1'b0), .D_OWN(16'h0000), .Q(dl_q));

    integer i;
    initial begin
        // Drive inputs on the falling edge, check after the rising edge.
        @(negedge CP);

        // RAM: word-write every address with a unique pattern.
        r_we = 1; r_byte = 0;
        for (i = 0; i < 32; i = i + 1) begin
            r_addr = i; r_din = 16'hA500 | i;
            @(negedge CP);
        end
        r_we = 0;
        for (i = 0; i < 32; i = i + 1) begin
            r_addr = i; #1;
            check("ram word", r_dout, 16'hA500 | i);
        end

        // RAM: byte write changes only the low byte.
        r_addr = 5'd7; r_din = 16'h1234; r_we = 1; r_byte = 1;
        @(negedge CP); r_we = 0; r_byte = 0; #1;
        check("ram byte", r_dout, 16'hA534);

        // RAM: read before write in the same cycle sees the old value.
        r_addr = 5'd3; r_din = 16'hBEEF; r_we = 1; #1;
        check("ram rmw old", r_dout, 16'hA503);
        @(negedge CP); r_we = 0; #1;
        check("ram rmw new", r_dout, 16'hBEEF);

        // ACC: word load, hold, byte load.
        a_d = 16'h5A5A; a_we = 1; @(negedge CP);
        check("acc load", a_q, 16'h5A5A);
        a_we = 0; a_d = 16'hFFFF; @(negedge CP);
        check("acc hold", a_q, 16'h5A5A);
        a_d = 16'h1234; a_we = 1; a_byte = 1; @(negedge CP);
        check("acc byte", a_q, 16'h5A34);
        a_we = 0; a_byte = 0;

        // Data latch: transparent while DLE high, holds once low.
        dl_en = 1; dl_d = 16'h1111; #1;
        check("dle transparent", dl_q, 16'h1111);
        dl_d = 16'h2222; #1;
        check("dle transparent 2", dl_q, 16'h2222);
        @(posedge CP); #1 dl_en = 0;    // DLE falls just after the edge
        dl_d = 16'h3333; #1;
        check("dle hold", dl_q, 16'h2222);
        @(negedge CP); @(negedge CP);
        check("dle hold later", dl_q, 16'h2222);

        if (errors == 0) $display("PASS tb_am29116_storage");
        else             $display("FAIL tb_am29116_storage: %0d errors", errors);
        $finish;
    end
endmodule
