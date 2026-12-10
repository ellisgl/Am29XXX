`default_nettype none
// D-bus mux: the stack pointer, or TOS for Pop D.
module am29331_dbus_mux (
    input  wire        D_TOS,
    input  wire [5:0]  SP,
    input  wire [15:0] TOS,
    output wire [15:0] DOUT
);
    assign DOUT = D_TOS ? TOS : {10'd0, SP};
endmodule
