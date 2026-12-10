`default_nettype none
// Am2909A four-bit microprogram sequencer slice (AMD 1985 Bipolar
// Microprocessor Logic and Interface databook, Am2909A/Am2911A, pp. 5-93..5-108;
// docs/Am2909A-2911A_1985-databook.pdf).
//
// Y is split into Y (the value) and Y_oe (HIGH = driving), as in the other
// replicas. The incrementer and the stack see the internal Y, so OE_n only
// turns the pins off, as in the block diagram (Figure 1).
//
// The 4 x 4 file is a circular buffer with a 2-bit stack pointer SP that
// points at the last word written (STK0). A push increments SP and writes uPC
// there; a pop decrements SP. There is no overflow or underflow detection:
// Figure 3 shows a pop moving Ra round to STK3.
//
// The submodules are the blocks of the block diagram (Figure 1): address
// register, stack pointer, 4 x 4 file, multiplexer, OR/ZERO output gating,
// incrementer and microprogram counter register.
//
// The original has no reset. The Am2911A is this circuit with the OR inputs
// tied LOW and R tied to D (../Am2911/rtl/am2911.v).
module am2909 (
    input  wire       CP,
    input  wire [1:0] S,       // {S1, S0}: 0 uPC, 1 AR, 2 STK0, 3 D
    input  wire       FE_n,    // file enable
    input  wire       PUP,     // HIGH push, LOW pop
    input  wire       RE_n,    // address register enable
    input  wire [3:0] R,       // address register input
    input  wire [3:0] D,       // direct input
    input  wire [3:0] ORI,     // OR inputs, one per Y bit
    input  wire       ZERO_n,  // LOW forces Y to 0
    input  wire       OE_n,
    input  wire       CN,      // incrementer carry-in
    output wire [3:0] Y,
    output wire       Y_oe,
    output wire       CN4      // incrementer carry-out
);
    wire [3:0] upc, ar, stk0, x, inc;
    wire [1:0] sp, sp_up;

    am2909_address_reg u_ar (.CP(CP), .RE_n(RE_n), .R(R), .Q(ar));

    am2909_stack_pointer u_sp (.CP(CP), .FE_n(FE_n), .PUP(PUP), .SP(sp), .SP_UP(sp_up));

    am2909_file u_file (.CP(CP), .WE(!FE_n && PUP), .WADDR(sp_up), .DIN(upc),
                        .RADDR(sp), .DOUT(stk0));

    am2909_mux u_mux (.S(S), .UPC(upc), .AR(ar), .STK0(stk0), .D(D), .X(x));

    am2909_output u_out (.X(x), .ORI(ORI), .ZERO_n(ZERO_n), .OE_n(OE_n), .Y(Y), .Y_oe(Y_oe));

    am2909_incrementer u_inc (.Y(Y), .CN(CN), .INC(inc), .CN4(CN4));

    am2909_upc u_upc (.CP(CP), .D(inc), .Q(upc));
endmodule
