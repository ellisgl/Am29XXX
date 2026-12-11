`default_nettype none
// Am2904 shift linkage multiplexer, Table 6 (I10 = 1: up/left, 0: down/right).
// Each of SIO0, SIOn, QIO0, QIOn is driven when *_oe, else read from *_in.
module am2904_shift_mux (
    input  wire [4:0] I,        // I10..I6
    input  wire       SE_n,
    input  wire       MC, MN, IC, IN, IOVR,
    input  wire       SIO0_in, SIOn_in, QIO0_in, QIOn_in,
    output reg        SIO0_out, SIOn_out, QIO0_out, QIOn_out,
    output wire       SIO0_oe, SIOn_oe, QIO0_oe, QIOn_oe,
    output reg        MC_load,  // MC takes MC_d on the next edge
    output reg        MC_d
);
    wire up = I[4];
    assign SIO0_oe = !SE_n &&  up;
    assign QIO0_oe = !SE_n &&  up;
    assign SIOn_oe = !SE_n && !up;
    assign QIOn_oe = !SE_n && !up;
    reg ld;
    always @* begin
        SIO0_out = 1'b0; QIO0_out = 1'b0; SIOn_out = 1'b0; QIOn_out = 1'b0;
        ld = 1'b0; MC_d = 1'b0;
        if (!up) begin
            case (I[3:0])                        // {SIOn, QIOn}; MC load
                4'h0: begin SIOn_out = 0; QIOn_out = 0; end
                4'h1: begin SIOn_out = 1; QIOn_out = 1; end
                4'h2: begin SIOn_out = 0; QIOn_out = MN; ld = 1; MC_d = SIO0_in; end
                4'h3: begin SIOn_out = 1; QIOn_out = SIO0_in; end
                4'h4: begin SIOn_out = MC; QIOn_out = SIO0_in; end
                4'h5: begin SIOn_out = MN; QIOn_out = SIO0_in; end
                4'h6: begin SIOn_out = 0; QIOn_out = SIO0_in; end
                4'h7: begin SIOn_out = 0; QIOn_out = SIO0_in; ld = 1; MC_d = QIO0_in; end
                4'h8: begin SIOn_out = SIO0_in; QIOn_out = QIO0_in; ld = 1; MC_d = SIO0_in; end
                4'h9: begin SIOn_out = MC; QIOn_out = QIO0_in; ld = 1; MC_d = SIO0_in; end
                4'hA: begin SIOn_out = SIO0_in; QIOn_out = QIO0_in; end
                4'hB: begin SIOn_out = IC; QIOn_out = SIO0_in; end
                4'hC: begin SIOn_out = MC; QIOn_out = SIO0_in; ld = 1; MC_d = QIO0_in; end
                4'hD: begin SIOn_out = QIO0_in; QIOn_out = SIO0_in; ld = 1; MC_d = QIO0_in; end
                4'hE: begin SIOn_out = IN ^ IOVR; QIOn_out = SIO0_in; end
                default: begin SIOn_out = QIO0_in; QIOn_out = SIO0_in; end
            endcase
        end else begin
            case (I[3:0])                        // {SIO0, QIO0}; MC load
                4'h0: begin SIO0_out = 0; QIO0_out = 0; ld = 1; MC_d = SIOn_in; end
                4'h1: begin SIO0_out = 1; QIO0_out = 1; ld = 1; MC_d = SIOn_in; end
                4'h2: begin SIO0_out = 0; QIO0_out = 0; end
                4'h3: begin SIO0_out = 1; QIO0_out = 1; end
                4'h4: begin SIO0_out = QIOn_in; QIO0_out = 0; ld = 1; MC_d = SIOn_in; end
                4'h5: begin SIO0_out = QIOn_in; QIO0_out = 1; ld = 1; MC_d = SIOn_in; end
                4'h6: begin SIO0_out = QIOn_in; QIO0_out = 0; end
                4'h7: begin SIO0_out = QIOn_in; QIO0_out = 1; end
                4'h8: begin SIO0_out = SIOn_in; QIO0_out = QIOn_in; ld = 1; MC_d = SIOn_in; end
                4'h9: begin SIO0_out = MC; QIO0_out = QIOn_in; ld = 1; MC_d = SIOn_in; end
                4'hA: begin SIO0_out = SIOn_in; QIO0_out = QIOn_in; end
                4'hB: begin SIO0_out = MC; QIO0_out = 0; end
                4'hC: begin SIO0_out = QIOn_in; QIO0_out = MC; ld = 1; MC_d = SIOn_in; end
                4'hD: begin SIO0_out = QIOn_in; QIO0_out = SIOn_in; ld = 1; MC_d = SIOn_in; end
                4'hE: begin SIO0_out = QIOn_in; QIO0_out = MC; end
                default: begin SIO0_out = QIOn_in; QIO0_out = SIOn_in; end
            endcase
        end
        MC_load = ld && !SE_n;                   // note 2: only while SE is LOW
    end
endmodule
