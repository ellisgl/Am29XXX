`default_nettype none
// Am29323 output byte parity generator (even parity), taken from the output
// multiplexer before the P drivers.
module am29323_parity_gen (
    input  wire [31:0] D,
    output wire [3:0]  PP
);
    assign PP = {^D[31:24], ^D[23:16], ^D[15:8], ^D[7:0]};
endmodule
