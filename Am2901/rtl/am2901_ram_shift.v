`default_nettype none
// Am2901 RAM shift: the data written into the RAM is F, F/2 (down, the MSB
// from RAM3) or 2F (up, the LSB from RAM0). Also drives the shift pins:
// RAM0 carries F0 on a down shift, RAM3 carries F3 on an up shift.
module am2901_ram_shift (
    input  wire [3:0] F,
    input  wire        SHIFT_DN,
    input  wire        SHIFT_UP,
    input  wire        RAM0_in,
    input  wire        RAM3_in,
    output wire [3:0] DOUT,
    output wire        RAM0_out,
    output wire        RAM0_oe,
    output wire        RAM3_out,
    output wire        RAM3_oe
);
    assign DOUT = SHIFT_DN ? {RAM3_in, F[3:1]} :
                  SHIFT_UP ? {F[2:0], RAM0_in} : F;
    assign RAM0_out  = F[0];
    assign RAM0_oe   = SHIFT_DN;
    assign RAM3_out = F[3];
    assign RAM3_oe  = SHIFT_UP;
endmodule
