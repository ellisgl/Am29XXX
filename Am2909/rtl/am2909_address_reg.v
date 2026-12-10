`default_nettype none
// Am2909 address register / holding register: loads R on the rising edge of
// CP while RE is LOW.
module am2909_address_reg (
    input  wire       CP,
    input  wire       RE_n,
    input  wire [3:0] R,
    output reg  [3:0] Q
);
    always @(posedge CP)
        if (!RE_n)
            Q <= R;
endmodule
