`default_nettype none
// Am29818 SSR diagnostics / WCS pipeline register (1985 datasheet).
// Active-LOW pins end in _n. The D and Y ports are bidirectional, split into
// _in / _out / _oe; inside, each port's value is what the chip drives when
// it drives it, else the pins.
module am29818 (
    input  wire       DCLK,
    input  wire       PCLK,
    input  wire       MODE,
    input  wire       SDI,
    output wire       SDO,
    input  wire       OEY_n,
    input  wire [7:0] D_in,
    output wire [7:0] D_out,
    output wire       D_oe,
    input  wire [7:0] Y_in,
    output wire [7:0] Y_out,
    output wire       Y_oe
);
    wire [7:0] s, p, pd;
    wire [7:0] d = D_oe ? s : D_in;
    wire [7:0] y = Y_oe ? p : Y_in;
    am29818_shadow_register u_sr (.DCLK(DCLK), .MODE(MODE), .SDI(SDI), .Y(y), .S(s), .SDO(SDO));
    am29818_output_enable u_oe (.DCLK(DCLK), .MODE(MODE), .SDI(SDI), .DOE(D_oe));
    am29818_pipeline_mux u_mux (.MODE(MODE), .D(d), .S(s), .PD(pd));
    am29818_pipeline_register u_pr (.PCLK(PCLK), .PD(pd), .P(p));
    assign D_out = s;
    assign Y_out = p;
    assign Y_oe  = !OEY_n;
endmodule
