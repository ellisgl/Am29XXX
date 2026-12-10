`default_nettype none
// Test mux: one of sixteen tests, S = 0-B for T0-T11, C-F for the test logic.
module am29331_test_mux (
    input  wire [3:0]  S,
    input  wire [11:0] T,
    input  wire [3:0]  TL,
    output wire        TEST
);
    wire [15:0] tests = {TL, T};
    assign TEST = tests[S];
endmodule
