`default_nettype none
// Am29114 in-service priority encoder, delay register and post-delay mux.
// With PD HIGH the encoded in-service level and CASIN1 are used one clock
// late. HS is the bit CHSR and CCIR act on: none while CASIN1 is HIGH.
module am29114_service_encoder (
    input  wire       CP,
    input  wire [7:0] IS,
    input  wire       PD,
    input  wire       CASIN1,
    output wire       ANY_NOW,      // any in-service bit set (CASOUT1)
    output wire       ANY,
    output wire [2:0] S,
    output wire       CI1,
    output wire [7:0] HS
);
    reg  [2:0] s_now;
    reg  [3:0] DLY;
    reg        CI1D;
    integer k;
    always @* begin
        s_now = 3'd0;
        for (k = 0; k < 8; k = k + 1)
            if (IS[k]) s_now = k[2:0];
    end
    assign ANY_NOW = |IS;
    always @(posedge CP) begin
        DLY  <= {ANY_NOW, s_now};
        CI1D <= CASIN1;
    end
    assign ANY = PD ? DLY[3] : ANY_NOW;
    assign S   = PD ? DLY[2:0] : s_now;
    assign CI1 = PD ? CI1D : CASIN1;
    assign HS  = (ANY && !CI1) ? 8'd1 << S : 8'h00;
endmodule
