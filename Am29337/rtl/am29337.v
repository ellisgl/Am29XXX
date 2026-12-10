`default_nettype none
// Am29337 16-bit bounds checker (AMD 1988 data book, pp. 3-104..3-114;
// docs/Am29337_1988-databook.pdf).
//
// The submodules are the blocks of the block diagram: the lower and upper
// bound registers and the two comparators; OOB is the NAND gate,
// OOB = NOT(COL AND COU) (Table 2).
module am29337 (
    input  wire        CP,
    input  wire [15:0] D,
    input  wire        ENL,
    input  wire        ENU,
    input  wire        CIL,
    input  wire        CIU,
    input  wire        SIGNED,
    output wire        COL,
    output wire        COU,
    output wire        OOB
);
    wire [15:0] lower, upper;

    am29337_register u_lower (.CP(CP), .EN(ENL), .D(D), .Q(lower));
    am29337_register u_upper (.CP(CP), .EN(ENU), .D(D), .Q(upper));

    am29337_comparator u_cl (.A(lower), .B(D), .CI(CIL), .SIGNED(SIGNED), .CO(COL));
    am29337_comparator u_cu (.A(D), .B(upper), .CI(CIU), .SIGNED(SIGNED), .CO(COU));

    assign OOB = !(COL && COU);
endmodule
