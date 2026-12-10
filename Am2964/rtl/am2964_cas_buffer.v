`default_nettype none
// Am2964 CAS buffer: CAS is inhibited during refresh.
module am2964_cas_buffer (
    input  wire CASI_n,
    input  wire RFSH_n,
    output wire CASO_n
);
    assign CASO_n = !RFSH_n || CASI_n;
endmodule
