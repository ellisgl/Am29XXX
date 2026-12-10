`default_nettype none
// Am2910 instruction PLA (Table of Instructions, p5-170): from I, the
// condition (CC, CCEN) and the register/counter zero, the multiplexer select,
// the stack and register/counter operations and the three D-source enables.
module am2910_pla (
    input  wire [3:0] I,
    input  wire       CC_n,
    input  wire       CCEN_n,
    input  wire       RLD_n,
    input  wire       RZ,          // register/counter = 0
    output reg  [2:0] YSEL,        // 0 uPC, 1 R, 2 F (stack), 3 D, 4 zero
    output reg  [1:0] STK,         // 0 hold, 1 push, 2 pop, 3 clear
    output reg  [1:0] RC,          // 0 hold, 1 decrement, 2 load
    output wire       PL_n,
    output wire       MAP_n,
    output wire       VECT_n
);
    localparam Y_UPC = 3'd0, Y_R = 3'd1, Y_F = 3'd2, Y_D = 3'd3, Y_ZERO = 3'd4;
    localparam S_HOLD = 2'd0, S_PUSH = 2'd1, S_POP = 2'd2, S_CLEAR = 2'd3;
    localparam R_HOLD = 2'd0, R_DEC = 2'd1, R_LOAD = 2'd2;
    localparam E_PL = 2'd0, E_MAP = 2'd1, E_VECT = 2'd2;

    wire      pass = CCEN_n | ~CC_n;
    reg [1:0] en;

    always @* begin
        YSEL = Y_UPC;
        STK  = S_HOLD;
        RC   = R_HOLD;
        en   = E_PL;
        case (I)
            4'd0:  begin YSEL = Y_ZERO; STK = S_CLEAR; end                   // JZ
            4'd1:  if (pass) begin YSEL = Y_D; STK = S_PUSH; end             // CJS
            4'd2:  begin YSEL = Y_D; en = E_MAP; end                         // JMAP
            4'd3:  if (pass) YSEL = Y_D;                                     // CJP
            4'd4:  begin STK = S_PUSH; if (pass) RC = R_LOAD; end            // PUSH
            4'd5:  begin YSEL = pass ? Y_D : Y_R; STK = S_PUSH; end          // JSRP
            4'd6:  begin if (pass) YSEL = Y_D; en = E_VECT; end              // CJV
            4'd7:  YSEL = pass ? Y_D : Y_R;                                  // JRP
            4'd8:  if (RZ) STK = S_POP;                                      // RFCT
                   else begin YSEL = Y_F; RC = R_DEC; end
            4'd9:  if (!RZ) begin YSEL = Y_D; RC = R_DEC; end                // RPCT
            4'd10: if (pass) begin YSEL = Y_F; STK = S_POP; end              // CRTN
            4'd11: if (pass) begin YSEL = Y_D; STK = S_POP; end              // CJPP
            4'd12: RC = R_LOAD;                                              // LDCT
            4'd13: if (pass) STK = S_POP; else YSEL = Y_F;                   // LOOP
            4'd14: ;                                                         // CONT
            default: begin                                                   // TWB
                if (pass) STK = S_POP;
                else if (RZ) begin YSEL = Y_D; STK = S_POP; end
                else YSEL = Y_F;
                if (!RZ) RC = R_DEC;
            end
        endcase
        if (!RLD_n)
            RC = R_LOAD;                      // RLD overrides HOLD and DEC
    end

    assign PL_n   = ~(en == E_PL);
    assign MAP_n  = ~(en == E_MAP);
    assign VECT_n = ~(en == E_VECT);
endmodule
