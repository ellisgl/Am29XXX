`default_nettype none
// Am2964 refresh counter (the state of the refresh address generator). CLR
// LOW clears it asynchronously. It advances when a refresh cycle ends: "the
// LOW-to-HIGH transition of RFSH or RASI, whichever occurs first", the
// rising edge of RFSH_n | RASI_n.
module am2964_refresh_counter (
    input  wire       RFSH_n,
    input  wire       RASI_n,
    input  wire       CLR_n,
    output reg  [7:0] CNT
);
    wire rfc = RFSH_n | RASI_n;              // LOW while a refresh RAS cycle runs
    always @(posedge rfc or negedge CLR_n) begin
        if (!CLR_n)
            CNT <= 8'h00;
        else
            CNT <= CNT + 8'd1;
    end
endmodule
