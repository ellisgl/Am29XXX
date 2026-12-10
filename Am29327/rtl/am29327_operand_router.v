// Am29C327 operand router: R-temp and S-temp registers and the demultiplexer
// that forms the 64-bit R and S register inputs in the eight input modes
// (M16 64-bit bus, M15 double-cycle, M14 MSW first / S first). The temporary
// registers are clocked on every falling CLK edge in the single-cycle modes and
// on every rising edge in the double-cycle modes.
module am29327_operand_router (
    input  wire        CLK,
    input  wire [31:0] R,
    input  wire [31:0] S,
    input  wire        M14, M15, M16,
    output reg  [63:0] r_d,
    output reg  [63:0] s_d
);
    reg [31:0] rt_n, st_n, rt_p, st_p;
    always @(negedge CLK)
        if (!M15) begin
            rt_n <= R;
            st_n <= S;
        end
    always @(posedge CLK)
        if (M15) begin
            rt_p <= R;
            st_p <= S;
        end
    wire [31:0] rt = M15 ? rt_p : rt_n;
    wire [31:0] st = M15 ? st_p : st_n;
    always @* begin
        if (M16) begin                                // 64-bit bus: {R, S} is one operand
            r_d = M14 ? {R, S} : {rt, st};
            s_d = M14 ? {rt, st} : {R, S};
        end else if (!M14) begin                      // LSW first
            r_d = {R, rt};
            s_d = {S, st};
        end else begin                                // MSW first
            r_d = {rt, R};
            s_d = {st, S};
        end
    end
endmodule
