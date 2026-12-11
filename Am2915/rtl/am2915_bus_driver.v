`default_nettype none
// Am2915A/2916A/2917A three-state bus driver: the driver register inverted onto
// the bus while BE is LOW. BUS is the line as the receiver sees it: this
// chip's drive while it drives, else the pins.
module am2915_bus_driver (
    input  wire       BE_n,
    input  wire [3:0] D,
    input  wire [3:0] BUS_in,
    output wire [3:0] BUS_out,
    output wire       BUS_oe,
    output wire [3:0] BUS
);
    assign BUS_out = ~D;
    assign BUS_oe  = !BE_n;
    assign BUS     = BUS_oe ? BUS_out : BUS_in;
endmodule
