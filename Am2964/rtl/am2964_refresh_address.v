`default_nettype none
// Am2964 refresh address generator, combinational part: the refresh address
// is the inverted counter (FF after clear, counting down), and TC goes LOW at
// address 00, or also at 80 with 128-line terminal count.
module am2964_refresh_address (
    input  wire [7:0] CNT,
    input  wire       TC128,
    output wire [7:0] RADDR,
    output wire       TC_n
);
    assign RADDR = ~CNT;
    assign TC_n  = !((RADDR == 8'h00) || (TC128 && RADDR[6:0] == 7'h00));
endmodule
