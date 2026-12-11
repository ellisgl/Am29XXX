`default_nettype none
// Am2905/2906/2907 open-collector bus driver: a line is pulled LOW (BUS_low)
// while BE is LOW and the driver register holds a 1, so A or B data is
// inverted on the bus. BUS is the line as the receiver sees it: the pins
// (BUS_in, which may be pulled LOW elsewhere) wired-AND this driver.
module am2905_bus_driver (
    input  wire       BE_n,
    input  wire [3:0] D,
    input  wire [3:0] BUS_in,
    output wire [3:0] BUS_low,
    output wire [3:0] BUS
);
    assign BUS_low = BE_n ? 4'h0 : D;
    assign BUS     = BUS_in & ~BUS_low;
endmodule
