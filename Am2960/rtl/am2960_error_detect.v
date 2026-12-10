`default_nettype none
// Am2960 error detection logic: ERROR and MULT ERROR from the syndromes and
// the TOME (two-or-more-errors) table. TOME reads the syndromes over the CB
// lines in CODE IDs 010 and 100-111. Both outputs stay HIGH in Generate,
// Initialize and Pass Thru.
module am2960_error_detect (
    input  wire [6:0]  S,
    input  wire [6:0]  CB,
    input  wire [2:0]  ID,
    input  wire        FORCED,      // Generate, Initialize or Pass Thru
    output wire        ERROR_n,
    output wire        MULT_n
);
    wire       tome_cb = (ID == 3'b010) || ID[2];
    wire [6:0] ts = tome_cb ? CB : S;

    // TOME table: rows S1 S2 S3, columns S0 + 2*S6 + 4*S5 + 8*S4.
    reg [15:0] tome_row;
    always @* begin
        case ({ts[1], ts[2], ts[3]})
            3'b000:  tome_row = 16'b0000_1110_1110_1000;
            3'b001:  tome_row = 16'b1111_0000_0000_1110;
            3'b010:  tome_row = 16'b0000_0000_0000_1110;
            3'b011:  tome_row = 16'b1111_0000_0000_1111;
            3'b100:  tome_row = 16'b1111_0000_0000_1110;
            3'b101:  tome_row = 16'b1111_0000_0000_0000;
            3'b110:  tome_row = 16'b1111_0000_0000_1111;
            default: tome_row = 16'b1111_1111_1111_0000;
        endcase
    end
    wire tome = tome_row[{ts[4], ts[5], ts[6], ts[0]}];

    wire err    = (S[6] & (ID[1] | ID[2])) | (|S[5:0]);
    wire par    = (S[6] & ID[1]) ^ (^S[5:0]);
    assign ERROR_n = FORCED || !err;
    assign MULT_n  = FORCED || (ID[2] ? !tome : !((err && !par) || tome));

endmodule
