`default_nettype none
// Am29338 32-bit byte queue (AMD 1988 data book, pp. 3-115..3-138;
// docs/Am29338_1988-databook.pdf).
//
// The submodules are the blocks of Figure 1 (detailed block diagram), and
// each memory slice is the blocks of Figure 2. As on the chip, the RAM is
// written while QCLK is LOW, the pointers move on the rising QCLK and DQCLK
// edges, and RESET and RXMIT act as levels. ../Am29338_CLK is the
// single-clock version for synchronous FPGA designs.
//
// Y and PY are three-state, split into Y/PY and Y_oe.
module am29338 (
    input  wire        QCLK,
    input  wire        QEN_n,
    input  wire        DQCLK,
    input  wire        DQEN_n,
    input  wire        RESET_n,
    input  wire        RXMIT_n,
    input  wire [31:0] D,
    input  wire [3:0]  PD,
    input  wire [1:0]  BQ,
    input  wire [1:0]  BSW,
    input  wire [3:0]  BDQ,
    input  wire [1:0]  POS,
    input  wire        OE_n,
    output wire [31:0] Y,
    output wire [3:0]  PY,
    output wire        Y_oe,
    output wire        PDERR,
    output wire        PYERR,
    output wire        FULL,
    output wire        A_FULL,
    output wire        EMPTY,
    output wire        A_EMPTY,
    output wire [6:0]  CNT
);
    wire [3:0]  slice_en, byte_en, slice_full, slice_empty;
    wire [1:0]  qrot, qswap, drot;
    wire [11:0] dadj;
    wire [35:0] din, dslice, qslice, yout;

    am29338_queue_rotate_logic u_qrot (.QCLK(QCLK), .QEN_n(QEN_n), .RESET_n(RESET_n),
        .BQ(BQ), .BSW(BSW), .SLICE_EN(slice_en), .BYTE_EN(byte_en), .ROT(qrot), .SWAP(qswap));

    am29338_parity_check u_pd (.D(D), .P(PD), .EN(byte_en), .ERR(PDERR));

    genvar i;
    generate
        for (i = 0; i < 4; i = i + 1) begin : g_lane
            assign din[9*i +: 9] = {PD[i], D[8*i +: 8]};
            assign Y[8*i +: 8]   = yout[9*i +: 8];
            assign PY[i]         = yout[9*i + 8];
        end
    endgenerate

    am29338_byte_rotator u_irot (.IN(din), .ROT(qrot), .SWAP(qswap), .OUT(dslice));

    am29338_dequeue_rotate_logic u_drot (.DQCLK(DQCLK), .DQEN_n(DQEN_n), .RESET_n(RESET_n),
        .RXMIT_n(RXMIT_n), .BDQ(BDQ), .ADJ(dadj), .ROT(drot));

    generate
        for (i = 0; i < 4; i = i + 1) begin : g_slice
            am29338_memory_slice u_ms (.QCLK(QCLK), .QEN_n(QEN_n), .DQCLK(DQCLK), .DQEN_n(DQEN_n),
                .RESET_n(RESET_n), .RXMIT_n(RXMIT_n), .POS(POS),
                .QUEUE_ADJ(slice_en[i]), .DEQUEUE_ADJ(dadj[3*i +: 3]),
                .D(dslice[9*i +: 9]), .Q(qslice[9*i +: 9]),
                .SLICE_FULL(slice_full[i]), .SLICE_EMPTY(slice_empty[i]));
        end
    endgenerate

    am29338_byte_rotator u_orot (.IN(qslice), .ROT(drot), .SWAP(2'b00), .OUT(yout));

    am29338_parity_check u_py (.D(Y), .P(PY), .EN(4'hF), .ERR(PYERR));

    am29338_byte_count u_cnt (.QCLK(QCLK), .QEN_n(QEN_n), .DQCLK(DQCLK), .DQEN_n(DQEN_n),
        .RESET_n(RESET_n), .RXMIT_n(RXMIT_n), .BQ(BQ), .BDQ(BDQ), .CNT(CNT));

    am29338_full_generate  u_full  (.SLICE_FULL(slice_full), .FULL(FULL), .A_FULL(A_FULL));
    am29338_empty_generate u_empty (.SLICE_EMPTY(slice_empty), .EMPTY(EMPTY), .A_EMPTY(A_EMPTY));

    assign Y_oe = !OE_n;
endmodule
