`default_nettype none
// Am2950 family three-state output onto an A or B bus: the register data,
// inverted on the Am2951 and Am2953 (INV), enabled while OE is LOW. BUS is
// the bus as the other register's inputs see it: this drive while it is on,
// else the pins.
module am2950_output #(parameter INV = 0) (
    input  wire       OE_n,
    input  wire [7:0] Q,
    input  wire [7:0] BUS_in,
    output wire [7:0] Y,
    output wire       Y_oe,
    output wire [7:0] BUS
);
    assign Y    = INV ? ~Q : Q;
    assign Y_oe = !OE_n;
    assign BUS  = Y_oe ? Y : BUS_in;
endmodule
