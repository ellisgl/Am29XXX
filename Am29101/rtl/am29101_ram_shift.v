`default_nettype none
// Am29C101 RAM shift: the data written into the RAM is F, F/2 (down, the MSB
// from RAM15) or 2F (up, the LSB from RAM0). Also drives the shift pins:
// RAM0 carries F0 on a down shift, RAM15 carries F15 on an up shift.
module am29101_ram_shift (
    input  wire [15:0] F,
    input  wire        SHIFT_DN,
    input  wire        SHIFT_UP,
    input  wire        RAM0_in,
    input  wire        RAM15_in,
    output wire [15:0] DOUT,
    output wire        RAM0_out,
    output wire        RAM0_oe,
    output wire        RAM15_out,
    output wire        RAM15_oe
);
    assign DOUT = SHIFT_DN ? {RAM15_in, F[15:1]} :
                  SHIFT_UP ? {F[14:0], RAM0_in} : F;
    assign RAM0_out  = F[0];
    assign RAM0_oe   = SHIFT_DN;
    assign RAM15_out = F[15];
    assign RAM15_oe  = SHIFT_UP;
endmodule
