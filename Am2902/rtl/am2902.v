`default_nettype none
// Am2902A high-speed look-ahead carry generator.
//
// Generate and propagate inputs and outputs are active LOW pin levels, as
// they come from the Am2901's G_n and P_n. Carry-in and the three
// carry-outs are active HIGH. Purely combinational.
//
// With four Am2901 slices (slice 0 least significant):
//   slice k G_n/P_n -> Gi_n[k]/Pi_n[k];  slice 0 CN = CN;
//   slice 1 CN = CNX;  slice 2 CN = CNY;  slice 3 CN = CNZ.
// G_n/P_n feed a further level of look-ahead.
module am2902 (
    input  wire       CN,
    input  wire [3:0] Gi_n,
    input  wire [3:0] Pi_n,
    output wire       CNX,
    output wire       CNY,
    output wire       CNZ,
    output wire       G_n,
    output wire       P_n
);
    wire [3:0] g = ~Gi_n;
    wire [3:0] p = ~Pi_n;

    // Datasheet p5-19 logic equations (active HIGH G and P).
    assign CNX = g[0] | p[0]&CN;
    assign CNY = g[1] | p[1]&g[0] | p[1]&p[0]&CN;
    assign CNZ = g[2] | p[2]&g[1] | p[2]&p[1]&g[0] | p[2]&p[1]&p[0]&CN;
    assign G_n = ~(g[3] | p[3]&g[2] | p[3]&p[2]&g[1] | p[3]&p[2]&p[1]&g[0]);
    assign P_n = ~(&p);
endmodule
