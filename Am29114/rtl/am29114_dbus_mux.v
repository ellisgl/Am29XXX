`default_nettype none
// Am29114 D bus output mux: RDMK, RDSR, RDIR.
module am29114_dbus_mux (
    input  wire [1:0] SEL,          // 01 mask, 10 in-service, 11 interrupt register
    input  wire [7:0] MK,
    input  wire [7:0] IS,
    input  wire [7:0] IR,
    output wire [7:0] D_out
);
    assign D_out = SEL == 2'd1 ? MK : SEL == 2'd2 ? IS : SEL == 2'd3 ? IR : 8'h00;
endmodule
