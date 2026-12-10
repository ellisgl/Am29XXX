`default_nettype none
// Am29112 command register: CR(0) inhibits the acknowledge when the stack
// is nearly full, CR(1) enables multiway branching, CR(2) = 0 selects the
// interrupt postdelay. Loaded from D2..D0 by LDCMD; RST and JZ set it to
// {1, LSS, 1}.
module am29112_command_register (
    input  wire       CP,
    input  wire       RESET,
    input  wire       LSS,
    input  wire       LOAD,
    input  wire [2:0] D,
    output reg  [2:0] CR
);
    always @(posedge CP)
        if (RESET)
            CR <= {1'b1, LSS, 1'b1};
        else if (LOAD)
            CR <= D;
endmodule
