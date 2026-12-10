`default_nettype none
// Am2960 syndrome generation logic: the SC outputs. In Generate, Initialize
// and the diagnostic modes they are check bits (Tables XV, XVIII, XIX);
// otherwise the syndrome, the generated check bits XOR the Check Bit Latch or
// the diagnostic check bits (Tables XVI, XVII). Also the internal syndromes
// for error detection and correction, with S6 forced to 0 in CODE ID 000.
module am2960_syndrome_gen (
    input  wire [6:0]  G,
    input  wire [6:0]  C,           // Check Bit Latch
    input  wire [7:0]  DL,          // Diagnostic Latch check bits
    input  wire [6:0]  CB,
    input  wire [2:0]  ID,
    input  wire [1:0]  DM,
    input  wire        PASS,
    input  wire        GEN,
    input  wire        INIT,
    output reg  [6:0]  SC,
    output wire [6:0]  S
);
    // Which check bits each CODE ID folds in (Tables XVI, XVII, XIX), and the
    // diagnostic check bits it uses (DL7 stands in for DL6 at CODE ID 111).
    reg [6:0] m;
    always @* begin
        case (ID)
            3'b000, 3'b100: m = 7'b0111111;
            3'b010:         m = 7'b1111111;
            3'b110, 3'b111: m = 7'b1000000;
            default:        m = 7'b0000000;        // 011 (uses CB), 101
        endcase
    end
    wire [6:0] dlc = (ID == 3'b111) ? {DL[7], DL[5:0]} : DL[6:0];

    always @* begin
        if (ID == 3'b011 && (PASS || (GEN && DM == 2'b01)))
            SC = CB;                                   // Tables XVIII, XIX, column 011
        else if (PASS)
            SC = (C & m) | ~m;                         // Table XIX
        else if (GEN && DM == 2'b01)
            SC = (dlc & m) | ~m;                       // Table XVIII
        else if (GEN || INIT)
            SC = G;                                    // Table XV (init: data forced 0)
        else if (DM == 2'b10)
            SC = G ^ (dlc & m);                        // Table XVII
        else
            SC = G ^ (C & m);                          // Table XVI
    end

    assign S = {SC[6] & (ID != 3'b000), SC[5:0]};
endmodule
