`default_nettype none
// Master/slave comparator: the chip's own (pre-output-buffer) values against
// the pins (post-output-buffer). Y and PY are compared only when OE-Y is LOW.
module am29332_ms_comparator (
    input  wire        OEY_n,
    input  wire [31:0] Y_pre,
    input  wire [31:0] Y_pin,
    input  wire [3:0]  PY_pre,
    input  wire [3:0]  PY_pin,
    input  wire [4:0]  ST_pre,
    input  wire [4:0]  ST_pin,
    input  wire        PERR_pre,
    input  wire        PERR_pin,
    output wire        MSERR
);
    assign MSERR = (!OEY_n && (Y_pre != Y_pin || PY_pre != PY_pin)) ||
                   ST_pre != ST_pin || PERR_pre != PERR_pin;
endmodule
