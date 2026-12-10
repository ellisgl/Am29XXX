// Am29C327 P, Q or T input multiplexer (Table 3): R, S, the constants
// 0, 0.5 (integer -1), 1, 2, 3, pi (integer most negative) as double-precision
// numbers in the primary format, or RF0-RF7.
module am29327_operand_mux (
    input  wire [3:0]   sel,
    input  wire         isint,
    input  wire [1:0]   fmt,
    input  wire [63:0]  r,
    input  wire         rdbl,
    input  wire [63:0]  s,
    input  wire         sdbl,
    input  wire [519:0] rf,
    output reg  [63:0]  w,
    output reg          dbl
);
    reg [63:0] k;
    always @* begin
        case ({isint, fmt, sel[2:0]})
            {1'b0, 2'd0, 3'd3}: k = 64'h3FE0000000000000;
            {1'b0, 2'd0, 3'd4}: k = 64'h3FF0000000000000;
            {1'b0, 2'd0, 3'd5}: k = 64'h4000000000000000;
            {1'b0, 2'd0, 3'd6}: k = 64'h4008000000000000;
            {1'b0, 2'd0, 3'd7}: k = 64'h400921FB54442D18;
            {1'b0, 2'd1, 3'd3}: k = 64'h4000000000000000;
            {1'b0, 2'd1, 3'd4}: k = 64'h4080000000000000;
            {1'b0, 2'd1, 3'd5}: k = 64'h4100000000000000;
            {1'b0, 2'd1, 3'd6}: k = 64'h4140000000000000;
            {1'b0, 2'd1, 3'd7}: k = 64'h41490FDAA22168C2;
            {1'b0, 2'd2, 3'd3}: k = 64'h4000000000000000;
            {1'b0, 2'd2, 3'd4}: k = 64'h4010000000000000;
            {1'b0, 2'd2, 3'd5}: k = 64'h4020000000000000;
            {1'b0, 2'd2, 3'd6}: k = 64'h4028000000000000;
            {1'b0, 2'd2, 3'd7}: k = 64'h402921FB54442D18;
            {1'b0, 2'd3, 3'd3}: k = 64'h4080000000000000;
            {1'b0, 2'd3, 3'd4}: k = 64'h4110000000000000;
            {1'b0, 2'd3, 3'd5}: k = 64'h4120000000000000;
            {1'b0, 2'd3, 3'd6}: k = 64'h4130000000000000;
            {1'b0, 2'd3, 3'd7}: k = 64'h413243F6A8885A31;
            default:
                case (sel[2:0])
                    3'd3: k = isint ? 64'hFFFFFFFFFFFFFFFF : 64'd0;
                    3'd4: k = 64'd1;
                    3'd5: k = 64'd2;
                    3'd6: k = 64'd3;
                    3'd7: k = 64'h8000000000000000;
                    default: k = 64'd0;
                endcase
        endcase
        if (sel[3]) begin
            w   = rf[65 * sel[2:0] +: 64];
            dbl = rf[65 * sel[2:0] + 64];
        end else if (sel == 4'd0) begin
            w = r;  dbl = rdbl;
        end else if (sel == 4'd1) begin
            w = s;  dbl = sdbl;
        end else begin
            w = k;  dbl = 1'b1;
        end
    end
endmodule
