`default_nettype none
// Multi-way mux: the multiway-branch address D15-D4 : Mx3-Mx0, with the
// set (M0..M3) selected by D1-D0 (Figure 2). M[4k+3:4k] is set Mk.
module am29331_multiway_mux (
    /* verilator lint_off UNUSEDSIGNAL */
    input  wire [15:0] D,          // D3-D2 are don't cares
    /* verilator lint_on UNUSEDSIGNAL */
    input  wire [15:0] M,
    output wire [15:0] DM
);
    reg [3:0] mx;
    always @* begin
        case (D[1:0])
            2'd0: mx = M[3:0];
            2'd1: mx = M[7:4];
            2'd2: mx = M[11:8];
            default: mx = M[15:12];
        endcase
    end
    assign DM = {D[15:4], mx};
endmodule
