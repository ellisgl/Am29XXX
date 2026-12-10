`default_nettype none
// Am29203 instruction PLA: decodes I8..I0 (Tables 3 and 4) and the slice
// position into the controls of the shifters, the Q register and WRITE.
module am29203_pla (
    input  wire [8:0] I,
    input  wire       LSS_n,
    input  wire       WRITE_MSS_in,
    output wire [3:0] DST,         // I8..I5
    output wire       SPECIAL,     // a special function (Table 4)
    output wire       MP,          // I4 HIGH: multiprecision BCD <-> binary (1, 9)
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
    // I4..I0 = 00000 for all sixteen codes; I4..I0 = 10000 for codes 1 and 9.
    assign MP      = (I[4:0] == 5'b10000) && (DST == 4'h1 || DST == 4'h9);
    assign SPECIAL = (I[4:0] == 5'b00000) || MP;

    reg write_n;
    always @* begin
        if (SPECIAL) begin
            case (DST)
                4'h0, 4'h2, 4'h6:        QOP = Q_DOWN;
                4'h1:                    QOP = MP ? Q_HOLD : Q_DOWN;
                4'h8, 4'hA, 4'hC, 4'hE:  QOP = Q_UP;
                4'h9:                    QOP = MP ? Q_HOLD : Q_UP;
                default:                 QOP = Q_HOLD;
            endcase
            write_n = 1'b0;                     // every special function writes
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

    // On the Am29203 IEN does not affect WRITE (it blocks the RAM write
    // inside the chip instead). WRITE only leaves the chip at the LSS.
    assign WRITE_MSS_out = write_n;
    assign WRITE_MSS_oe  = LSS;
endmodule
