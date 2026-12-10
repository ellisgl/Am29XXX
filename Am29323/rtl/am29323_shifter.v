`default_nettype none
// Am29323 32-bit shifter: the product register value fed back to the adder
// (Table 1). PASS feeds back zero, ACCUMULATE the register, SHIFT AND
// ACCUMULATE the register shifted right 32 places with sign extension.
// ACC1 ACC0 = 10 is INVALID; this decode (ACC0 = accumulate, ACC1 = shift)
// treats it as PASS.
module am29323_shifter (
    input  wire        ACC0,
    input  wire        ACC1,
    input  wire [66:0] PR,
    output wire [66:0] Q
);
    wire [66:0] sh = {{32{PR[66]}}, PR[66:32]};
    assign Q = !ACC0 ? 67'd0 : (ACC1 ? sh : PR);
endmodule
