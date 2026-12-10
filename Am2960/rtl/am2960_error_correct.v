`default_nettype none
// Am2960 error correction logic (Tables XX-XXVI): flips the data bit in error
// on the way to the Data Output Latch. Within a byte the bit is picked by
// (S2 S1, S4 S3); the byte by S5 and, past 16 bits, S6 and S0 (or CB5, CB6,
// CB0). The latch input is zeros in Initialize, the latched data in Pass
// Thru, Generate (unspecified on the chip) and Detect, corrected data in
// Correct.
module am2960_error_correct (
    input  wire [15:0] D,
    input  wire [6:0]  S,
    input  wire [6:0]  CB,
    input  wire [2:0]  ID,
    input  wire        CORR,
    input  wire        GEN,
    input  wire        PASS,
    input  wire        INIT,
    output wire [15:0] DOL_IN
);
    wire [6:0] cs = (ID == 3'b000 || ID == 3'b011) ? S : CB;
    reg [7:0] lo_bit, hi_bit;
    always @* begin
        lo_bit = 8'h00;
        hi_bit = 8'h00;
        case ({cs[2], cs[1], cs[4], cs[3]})
            4'b0011: lo_bit[5] = 1'b1;
            4'b0101: lo_bit[1] = 1'b1;
            4'b0110: lo_bit[2] = 1'b1;
            4'b0111: lo_bit[6] = 1'b1;
            4'b1010: lo_bit[3] = 1'b1;
            4'b1011: lo_bit[7] = 1'b1;
            4'b1101: lo_bit[0] = 1'b1;
            4'b1110: lo_bit[4] = 1'b1;
            default: ;
        endcase
        case ({cs[2], cs[1], cs[4], cs[3]})
            4'b0001: hi_bit[3] = 1'b1;     // 11
            4'b0010: hi_bit[6] = 1'b1;     // 14
            4'b0100: hi_bit[0] = 1'b1;     // 8
            4'b0101: hi_bit[4] = 1'b1;     // 12
            4'b1000: hi_bit[1] = 1'b1;     // 9
            4'b1001: hi_bit[5] = 1'b1;     // 13
            4'b1010: hi_bit[7] = 1'b1;     // 15
            4'b1100: hi_bit[2] = 1'b1;     // 10
            default: ;
        endcase
    end
    reg lo_sel, hi_sel;
    always @* begin
        case (ID)
            3'b000:  begin lo_sel = !cs[5];                     hi_sel = cs[5]; end
            3'b010:  begin lo_sel = cs[6] && !cs[5];            hi_sel = !cs[6] && cs[5]; end
            3'b011:  begin lo_sel = !cs[6] && !cs[5];           hi_sel = cs[6] && cs[5]; end
            3'b100:  begin lo_sel = cs[0] && cs[6] && !cs[5];   hi_sel = !cs[0] && !cs[6] && cs[5]; end
            3'b101:  begin lo_sel = !cs[0] && !cs[6] && !cs[5]; hi_sel = cs[0] && cs[6] && cs[5]; end
            3'b110:  begin lo_sel = !cs[0] && cs[6] && !cs[5];  hi_sel = cs[0] && !cs[6] && cs[5]; end
            default: begin lo_sel = cs[0] && !cs[6] && !cs[5];  hi_sel = !cs[0] && cs[6] && cs[5]; end
        endcase
    end
    wire [15:0] fix = {hi_bit & {8{hi_sel}}, lo_bit & {8{lo_sel}}};

    wire do_fix = CORR && !GEN && !PASS && !INIT;
    assign DOL_IN = INIT ? 16'h0000 : (do_fix ? D ^ fix : D);
endmodule
