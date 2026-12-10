`default_nettype none
// Master/slave error check. For every output that would be driven (master
// or slave alike), ERROR is HIGH when the pin differs from the value the
// sequencer computes: contention or a failed driver on a master, a
// disagreement with the master on a slave.
module am29331_error_check (
    input  wire        EN_Y,
    input  wire        EN_D,
    input  wire        EN_C,      // INTA, A-FULL, EQUAL (enabled together)
    input  wire [15:0] Y_OWN,
    input  wire [15:0] Y_PIN,
    input  wire [15:0] D_OWN,
    input  wire [15:0] D_PIN,
    input  wire [2:0]  C_OWN,
    input  wire [2:0]  C_PIN,
    output wire        ERROR
);
    assign ERROR = (EN_Y && Y_OWN != Y_PIN) || (EN_D && D_OWN != D_PIN) ||
                   (EN_C && C_OWN != C_PIN);
endmodule
