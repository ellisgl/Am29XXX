`default_nettype none
// Am2910A microprogram controller (Am2910 with STACK_DEPTH = 5).
//
// Y is three-state on the original: Y always carries the next address and the
// pins should be driven while Y_OE (= !OE_n) is HIGH. PL_n, MAP_n and VECT_n
// are the active-LOW enables for the three D-input sources; exactly one is
// LOW for every instruction.
//
// The submodules are the blocks of the block diagram: instruction PLA (with
// the condition logic), register/counter, zero detector, stack pointer,
// stack, multiplexer, incrementer and microprogram counter register.
//
// All state (uPC, register/counter, stack, stack pointer) changes on the
// rising edge of CP, as on the original. There is no reset pin: instruction
// 0 (JZ) clears the stack and selects address 0.
module am2910 #(
    parameter STACK_DEPTH = 9               // 9: Am2910A, 5: Am2910
) (
    input  wire        CP,
    input  wire [3:0]  I,
    input  wire        CC_n,
    input  wire        CCEN_n,
    input  wire        RLD_n,
    input  wire        CI,
    input  wire        OE_n,
    input  wire [11:0] D,
    output wire [11:0] Y,
    output wire        Y_OE,
    output wire        FULL_n,
    output wire        PL_n,
    output wire        MAP_n,
    output wire        VECT_n
);
    localparam SPW = $clog2(STACK_DEPTH + 1);

    wire [11:0]    upc, r, f, inc;
    wire [SPW-1:0] sp;
    wire [2:0]     ysel;
    wire [1:0]     stk, rc;
    wire           rz, full;

    am2910_pla u_pla (.I(I), .CC_n(CC_n), .CCEN_n(CCEN_n), .RLD_n(RLD_n), .RZ(rz),
                      .YSEL(ysel), .STK(stk), .RC(rc),
                      .PL_n(PL_n), .MAP_n(MAP_n), .VECT_n(VECT_n));

    am2910_register_counter u_r (.CP(CP), .RC(rc), .D(D), .R(r));

    am2910_zero_detector u_zero (.R(r), .RZ(rz));

    am2910_stack_pointer #(.STACK_DEPTH(STACK_DEPTH)) u_sp (.CP(CP), .STK(stk), .SP(sp),
                                                            .FULL(full));

    am2910_stack #(.STACK_DEPTH(STACK_DEPTH)) u_stack (.CP(CP), .PUSH(stk == 2'd1),
                      .FULL(full), .SP(sp), .DIN(upc), .F(f));

    am2910_mux u_mux (.YSEL(ysel), .UPC(upc), .R(r), .F(f), .D(D), .Y(Y));

    am2910_incrementer u_inc (.Y(Y), .CI(CI), .INC(inc));

    am2910_upc u_upc (.CP(CP), .D(inc), .Q(upc));

    assign Y_OE   = ~OE_n;
    assign FULL_n = ~full;
endmodule
