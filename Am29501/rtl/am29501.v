`default_nettype none
// Am29501 multi-port pipelined processor (Byte-Slice), 1985 data book.
// Active-LOW outputs end in _n (P_n, G_n). DIO and MIO are split into
// _in / _out / _oe. Inside, each port's data is what the chip drives when it
// drives it, else the pins; except that the S operand reads the MIO pins while
// MIO outputs the ALU (the chip's own loop, which the datasheet leaves open).
// ZERO is open collector on the chip and a plain output here.
module am29501 (
    input  wire        CP,
    input  wire [28:0] I,
    input  wire        CIN,
    input  wire        SEIN,
    input  wire [7:0]  MI,
    input  wire [7:0]  DIO_in,
    output wire [7:0]  DIO_out,
    output wire        DIO_oe,
    input  wire [7:0]  MIO_in,
    output wire [7:0]  MIO_out,
    output wire        MIO_oe,
    output wire        COUT,
    output wire        P_n,
    output wire        G_n,
    output wire        OVR,
    output wire        ZERO,
    output wire        SEOUT
);
    wire [7:0] a1, a2, a3, b1, b2, b3, r, s, f;
    wire [7:0] di  = DIO_oe ? DIO_out : DIO_in;
    wire [7:0] mio = MIO_oe ? MIO_out : MIO_in;
    wire [7:0] s_mio;

    am29501_register u_a1 (.CP(CP), .SEL(I[8:7]),   .S0(MI),  .S1(di), .S2(b3), .Q(a1));
    am29501_register u_a2 (.CP(CP), .SEL(I[10:9]),  .S0(mio), .S1(f),  .S2(a1), .Q(a2));
    am29501_register u_a3 (.CP(CP), .SEL(I[12:11]), .S0(MI),  .S1(f),  .S2(a2), .Q(a3));
    am29501_register u_b1 (.CP(CP), .SEL(I[14:13]), .S0(MI),  .S1(di), .S2(a3), .Q(b1));
    am29501_register u_b2 (.CP(CP), .SEL(I[16:15]), .S0(mio), .S1(f),  .S2(b1), .Q(b2));
    am29501_register u_b3 (.CP(CP), .SEL(I[18:17]), .S0(MI),  .S1(f),  .S2(b2), .Q(b3));
    am29501_r_mux u_r (.SEL(I[25:23]), .A1(a1), .A2(a2), .A3(a3), .B1(b1), .B2(b2), .B3(b3),
                       .SEIN(SEIN), .R(r));
    am29501_s_mux u_s (.SEL(I[28:26]), .A1(a1), .A2(a2), .A3(a3), .B1(b1), .B2(b2), .B3(b3),
                       .MI(MI), .MIO(s_mio), .S(s), .SEOUT(SEOUT));
    am29501_alu u_alu (.OP(I[22:21]), .MODE(I[20:19]), .R(r), .S(s), .CIN(CIN), .F(f),
                       .COUT(COUT), .P_n(P_n), .G_n(G_n), .OVR(OVR), .ZERO(ZERO));
    am29501_dio_port u_dio (.SEL(I[3:2]), .OE_n(I[0]), .A2(a2), .A3(a3), .B2(b2), .B3(b3),
                            .DIO_out(DIO_out), .DIO_oe(DIO_oe));
    am29501_mio_port u_mio (.SEL(I[6:4]), .OE_n(I[1]), .A1(a1), .A2(a2), .A3(a3), .B1(b1),
                            .B2(b2), .B3(b3), .ALU(f), .DI(di), .MIO_in(MIO_in),
                            .MIO_out(MIO_out), .S_MIO(s_mio), .MIO_oe(MIO_oe));
endmodule
