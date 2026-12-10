`default_nettype none
// Am29323 hard error detector: compares the P, PP and PRERR pins with the
// values this chip produces for them. In master mode that catches contention
// and shorts on the pins it drives; in slave mode (all three ports inputs)
// it checks the master. P and PP are compared only while the output select
// and OE enable them; PRERR always.
module am29323_hard_error (
    input  wire        CMP_P,        // the P and PP ports are enabled
    input  wire [31:0] P_int,
    input  wire [31:0] P_pin,
    input  wire [3:0]  PP_int,
    input  wire [3:0]  PP_pin,
    input  wire        PRERR_int,
    input  wire        PRERR_pin,
    output wire        HDERR
);
    assign HDERR = (CMP_P && (P_pin != P_int || PP_pin != PP_int)) ||
                   (PRERR_pin != PRERR_int);
endmodule
