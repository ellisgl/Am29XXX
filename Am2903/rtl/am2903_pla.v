`default_nettype none
// Am2903 instruction PLA: decodes I8..I0 (Tables 3 and 4) and the slice
// position into the controls of the shifters, the Q register and WRITE.
module am2903_pla (
    input  wire [8:0] I,
    input  wire       IEN_n,
    input  wire       LSS_n,
    input  wire       WRITE_MSS_in,
    output wire [3:0] DST,         // I8..I5
    output wire       SPECIAL,     // I4..I0 = 0: special function
    output wire       SP_OK,       // a defined special function
    output wire       LSS,
    output wire       MSS,
    output reg  [1:0] QOP,         // 0 hold, 1 Q/2, 2 2Q, 3 F -> Q
    output wire       WRITE_MSS_out,
    output wire       WRITE_MSS_oe
);
    localparam Q_HOLD = 2'd0, Q_DOWN = 2'd1, Q_UP = 2'd2, Q_LOAD = 2'd3;

    assign LSS     = !LSS_n;
    assign MSS     = LSS_n && !WRITE_MSS_in;
    assign DST     = I[8:5];
    assign SPECIAL = (I[4:0] == 5'b00000);
    // Table 4: codes 0, 2, 4, 5, 6, 8, A, C and E are defined; the rest are
    // "not valid" and run as a no-op here.
    assign SP_OK   = SPECIAL && (!DST[0] || DST == 4'h5);

    reg write_n;               // WRITE before IEN gating
    always @* begin
        if (SPECIAL) begin
            case (DST)
                4'h0, 4'h2, 4'h6:  QOP = Q_DOWN;
                4'h8, 4'hE, 4'hA, 4'hC: QOP = Q_UP;
                default:           QOP = Q_HOLD;
            endcase
            write_n = !SP_OK;
        end else begin
            case (DST)
                4'h2, 4'h3, 4'h5: QOP = Q_DOWN;
                4'h6, 4'h7:       QOP = Q_LOAD;
                4'hA, 4'hB, 4'hD: QOP = Q_UP;
                default:          QOP = Q_HOLD;
            endcase
            write_n = (DST == 4'h5) || (DST == 4'h6) || (DST == 4'hC) || (DST == 4'hD);
        end
    end

    // WRITE is forced HIGH while IEN is HIGH and only leaves the chip at the LSS.
    assign WRITE_MSS_out = IEN_n | write_n;
    assign WRITE_MSS_oe  = LSS;
endmodule
