`default_nettype none
// Am29203 R multiplexer (Table 1) and the DA port: R is the DA pins when EA
// is HIGH, otherwise the RAM A port, which then also drives the DA pins.
module am29203_r_mux (
    input  wire       EA,
    input  wire [3:0] RAM_A,
    input  wire [3:0] DA_in,
    output wire [3:0] DA_out,
    output wire       DA_oe,
    output wire [3:0] R
);
    assign DA_oe  = !EA;
    assign DA_out = RAM_A;
    assign R      = EA ? DA_in : RAM_A;
endmodule
