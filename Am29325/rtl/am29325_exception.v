`default_nettype none
// Exception stage and status flag generator (data book Figure 1, Appendix
// D): range checks on the rounded result, encoding in the destination
// format, and the six flags {INVALID, OVERFLOW, UNDERFLOW, INEXACT, ZERO, NAN}.
//   IEEE: |result| >= 2^128 gives +/-infinity, |result| < 2^-126 gives +/-0.
//   DEC:  |result| >= 2^127 gives the reserved operand 80000000, < 2^-128 0.
module am29325_exception (
    input  wire        DEC,
    input  wire        SPEC,
    input  wire [31:0] SW,
    input  wire [5:0]  SF,
    input  wire        IDEST,
    input  wire        SIGN,
    input  wire [11:0] XR,
    input  wire [22:0] MR,         // fraction (the leading 1 is implied)
    input  wire        INEXACT,
    input  wire [31:0] INT,
    input  wire        INT_OVF,
    output reg  [31:0] F,
    output reg  [5:0]  FLAGS
);
    wire ovf = !XR[11] && (DEC ? XR >= 12'd127 : XR >= 12'd128);
    wire unf = XR[11] && (DEC ? $signed(XR) < -12'sd128 : $signed(XR) < -12'sd126);
    always @* begin
        if (SPEC) begin
            F = SW; FLAGS = SF;
        end else if (IDEST) begin
            if (INT_OVF) begin F = DEC ? 32'h80000000 : 32'h7FA00000; FLAGS = 6'b100001; end
            else begin F = INT; FLAGS = {3'b000, INEXACT, INT == 32'd0, 1'b0}; end
        end else if (ovf) begin
            F = DEC ? 32'h80000000 : {SIGN, 31'h7F800000};
            FLAGS = {2'b01, 1'b0, 1'b1, 1'b0, DEC};
        end else if (unf) begin
            F = {SIGN && !DEC, 31'd0}; FLAGS = 6'b001110;
        end else begin
            F = {SIGN, XR[7:0] + (DEC ? 8'd129 : 8'd127), MR[22:0]};
            FLAGS = {3'b000, INEXACT, 2'b00};
        end
    end
endmodule
