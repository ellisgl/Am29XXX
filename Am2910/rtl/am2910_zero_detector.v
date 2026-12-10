`default_nettype none
// Am2910 zero detector on the register/counter.
module am2910_zero_detector (
    input  wire [11:0] R,
    output wire        RZ
);
    assign RZ = (R == 12'h000);
endmodule
