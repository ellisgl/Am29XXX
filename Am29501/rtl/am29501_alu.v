`default_nettype none
// Am29501 8-bit ALU (Table 9). I22-I21 pick the operation, I20-I19 the mode:
// 00 normal (cascade), 01 carry inhibit, 10 forced carry, 11 logic.
//   arithmetic: R+S+CIN, R-S-CIN, R+CIN, S-R-CIN; logic: XOR, AND, NOT R, OR.
// CIN is a true borrow in the two subtractions, and COUT is then a borrow out,
// so slices cascade COUT to CIN. P_n and G_n (active LOW) are in the same
// sense (carry or borrow) for an Am2902A. OVR is the carry into XOR the carry
// out of the MSB; ZERO is HIGH when the result is all LOW.
module am29501_alu (
    input  wire [1:0] OP,           // I22 I21
    input  wire [1:0] MODE,         // I20 I19
    input  wire [7:0] R,
    input  wire [7:0] S,
    input  wire       CIN,
    output reg  [7:0] F,
    output reg        COUT,
    output reg        P_n,
    output reg        G_n,
    output reg        OVR,
    output wire       ZERO
);
    // operands of the internal adder, and whether this op works in borrows
    reg  [7:0] a, b;
    reg        bor;
    always @* case (OP)
        2'd0: begin a = R;  b = S;     bor = 1'b0; end
        2'd1: begin a = R;  b = ~S;    bor = 1'b1; end
        2'd2: begin a = R;  b = 8'h00; bor = 1'b0; end
        default: begin a = ~R; b = S;  bor = 1'b1; end
    endcase
    wire       c0 = bor ? !CIN : CIN;
    wire [8:0] sum = {1'b0, a} + {1'b0, b} + {8'h00, c0};
    wire       c7  = sum[7] ^ a[7] ^ b[7];              // carry into the MSB
    wire       pc  = &(a ^ b);                           // c0 passes through
    wire       gc  = sum[8] && !(pc && c0);              // carry out with c0 = 0
    always @* begin
        OVR = 1'b0; COUT = 1'b0; P_n = 1'b1; G_n = 1'b1;
        F = sum[7:0];
        if (MODE == 2'b11) begin
            case (OP)
                2'd0: F = R ^ S;
                2'd1: F = R & S;
                2'd2: F = ~R;
                default: F = R | S;
            endcase
        end else begin
            OVR = c7 ^ sum[8];
            case (MODE)
                2'b00: begin
                    COUT = bor ? !sum[8] : sum[8];
                    P_n = !(bor ? !gc : pc);
                    G_n = !(bor ? !(gc || pc) : gc);
                end
                2'b10: begin
                    COUT = 1'b1;
                    P_n = !(bor ? !gc : pc);
                    G_n = 1'b0;
                end
                default: ;              // carry inhibit: COUT LOW, P_n and G_n HIGH
            endcase
        end
    end
    assign ZERO = F == 8'h00;
endmodule
