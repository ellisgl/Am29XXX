`default_nettype none
// 8-bit status register (datasheet Figure 13):
//   7 Flag3, 6 Flag2, 5 Flag1, 4 LINK, 3 OVR, 2 N, 1 C, 0 Z
//
// Updates on the rising edge of CP only when EN is high. The top level drives
// EN = !SRE_n && !IEN_n; either pin HIGH freezes the register.
//
// Update sources, from lowest to highest priority within one instruction
// (the decoder normally asserts only one or two of them):
//   LD_FLAGS  load Z, C, N, OVR from the ALU
//   LD_LINK   load LINK (shift and CRC instructions)
//   SET / CLR set or clear the bits given by mask (SETST / RSTST)
//   LD_Y      load from the internal Y bus (status as destination):
//             word mode loads all 8 bits, byte mode only Z, C, N, OVR
module am29116_status_register (
    input  wire       CP,
    input  wire       EN,
    input  wire       BYTE,
    input  wire       LD_FLAGS,
    input  wire       Z_IN,
    input  wire       C_IN,
    input  wire       N_IN,
    input  wire       OVR_IN,
    input  wire       LD_LINK,
    input  wire       LINK_IN,
    input  wire [7:0] SET,
    input  wire [7:0] CLR,
    input  wire       LD_Y,
    input  wire [7:0] Y,
    output reg  [7:0] Q
);
    reg [7:0] nxt;

    always @* begin
        nxt = Q;
        if (LD_FLAGS) begin
            nxt[3:0] = {OVR_IN, N_IN, C_IN, Z_IN};
        end
        
        if (LD_LINK) begin
            nxt[4] = LINK_IN;
        end

        nxt = (nxt | SET) & ~CLR;
        if (LD_Y) begin
            nxt[3:0] = Y[3:0];
            if (!BYTE) begin
                nxt[7:4] = Y[7:4];
            end
        end
    end

    always @(posedge CP)
        if (EN) begin
            Q <= nxt;
        end
endmodule
