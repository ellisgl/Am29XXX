`default_nettype none
// Am29C101 microinstruction decode: the destination field I8..I6 (Table 3) as
// control lines for the other blocks. The source (I2..I0) and function
// (I5..I3) fields go straight to the source selector and the ALU.
module am29101_decode (
    input  wire [2:0] DEST,       // I8..I6
    output wire       RAM_WE,     // load the RAM word addressed by B
    output wire       SHIFT_DN,   // RAMQD, RAMD
    output wire       SHIFT_UP,   // RAMQU, RAMU
    output wire       Q_LOAD_F,   // QREG
    output wire       Q_SHIFT,    // RAMQD, RAMQU
    output wire       Y_SEL_A     // RAMA: Y shows the A port
);
    assign RAM_WE   = DEST[2] | DEST[1];
    assign SHIFT_DN = (DEST == 3'd4) | (DEST == 3'd5);
    assign SHIFT_UP = (DEST == 3'd6) | (DEST == 3'd7);
    assign Q_LOAD_F = (DEST == 3'd0);
    assign Q_SHIFT  = (DEST == 3'd4) | (DEST == 3'd6);
    assign Y_SEL_A  = (DEST == 3'd2);
endmodule
