`default_nettype none
// Am2904 machine status register (MSR), Table 2 / Map 2, plus the MC load of
// the shift linkage (Table 6 note 3: it overrides I5-0, CEM and EC).
module am2904_machine_sr (
    input  wire       CP,
    input  wire       CEM_n,    // LOW: the MSR may change
    input  wire [3:0] E_n,      // per-bit enables {EOVR, EN, EC, EZ}
    input  wire [5:0] I,        // I5..I0
    input  wire [3:0] ST,       // direct status inputs {IOVR, IN, IC, IZ}
    input  wire [3:0] U,        // uSR contents
    input  wire [3:0] Y,        // Y pins (an input for I5-0 = 00)
    input  wire       SH_LOAD,  // the shift linkage loads MC ...
    input  wire       SH_MC,    // ... with this
    output reg  [3:0] M
);
    localparam C = 1, OVR = 3;
    reg [3:0] d, nx;
    always @* begin
        d = ST;                                  // all other codes: load direct
        case (I)
            6'o00: d = Y;                        // load Y to MSR
            6'o01: d = 4'b1111;                  // set
            6'o02: d = U;                        // register swap
            6'o03: d = 4'b0000;                  // reset
            6'o05: d = ~M;                       // invert
            6'o04: begin d[C] = M[OVR]; d[OVR] = M[C]; end   // shift through overflow
            6'o10, 6'o11, 6'o30, 6'o31, 6'o50, 6'o51, 6'o70, 6'o71: d[C] = ~ST[C];
            default: ;
        endcase
        nx = CEM_n ? M : (E_n & M) | (~E_n & d);
        if (SH_LOAD) nx[C] = SH_MC;
    end
    always @(posedge CP) M <= nx;
endmodule
