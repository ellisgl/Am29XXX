`default_nettype none
// Am29334 write enable gates (one set per side): a byte is written while the
// common write enable WEC and its byte enable (WEL bits 0-8, WEH bits 9-17)
// are both LOW.
module am29334_write_enable (
    input  wire       WEC_n,
    input  wire       WEL_n,
    input  wire       WEH_n,
    output wire [1:0] BE          // {high byte, low byte}
);
    assign BE = {!WEC_n && !WEH_n, !WEC_n && !WEL_n};
endmodule
