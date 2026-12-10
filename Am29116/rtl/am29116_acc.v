`default_nettype none
// 16-bit accumulator, loaded on the rising edge of CP.
// BYTE = 1 (byte mode): only bits [7:0] are loaded; [15:8] keep their value.
module am29116_acc (
    input  wire        CP,
    input  wire        WE,
    input  wire        BYTE,
    input  wire [15:0] D,
    output reg  [15:0] Q
);
    always @(posedge CP) begin
        if (WE) begin
            Q[7:0] <= D[7:0];
            if (!BYTE) begin
                Q[15:8] <= D[15:8];
            end
        end
    end
endmodule
