`default_nettype none
// Am29114 interrupt request and cascade logic.
module am29114_cascade_logic (
    input  wire PASS,
    input  wire MINTA_n,
    input  wire CI1,            // CASIN1, delayed in post-delay mode
    input  wire CASIN1,
    input  wire CASIN2,
    input  wire ANY_NOW,
    input  wire DET,
    input  wire VEN_n,
    output wire MINTR_n,
    output wire CASOUT1,
    output wire CASOUT2,
    output wire V_oe,
    output wire ACK
);
    assign MINTR_n = !(PASS && MINTA_n && !CI1 && !CASIN2);
    assign CASOUT1 = ANY_NOW || CASIN1;
    assign CASOUT2 = DET || CASIN2;
    assign ACK     = !MINTA_n && !VEN_n;
    assign V_oe    = ACK;
endmodule
