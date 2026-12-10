`default_nettype none
// Am2964 combinational logic, shared by the asynchronous am2964 and the
// clocked am2964_clk (../Am2964_CLK): the address multiplexer, the
// combinational part of the refresh address generator (inversion, terminal
// count), the RAS decoder and the CAS buffer.
// row, col, bank are the input latch outputs; cnt is the refresh counter.
module am2964_core (
    input  wire [7:0]  row,
    input  wire [7:0]  col,
    input  wire [1:0]  bank,
    input  wire [7:0]  cnt,
    input  wire        MSEL,
    input  wire        RFSH_n,
    input  wire        RASI_n,
    input  wire        CASI_n,
    input  wire        TC128,
    output wire [7:0]  Q,
    output wire [3:0]  RAS_n,
    output wire        CASO_n,
    output wire        TC_n
);
    wire [7:0] raddr;

    am2964_refresh_address u_raddr (.CNT(cnt), .TC128(TC128), .RADDR(raddr), .TC_n(TC_n));
    am2964_address_mux u_amux (.ROW(row), .COL(col), .RADDR(raddr), .MSEL(MSEL),
                               .RFSH_n(RFSH_n), .Q(Q));
    am2964_ras_decode u_ras (.BANK(bank), .RASI_n(RASI_n), .RFSH_n(RFSH_n), .RAS_n(RAS_n));
    am2964_cas_buffer u_cas (.CASI_n(CASI_n), .RFSH_n(RFSH_n), .CASO_n(CASO_n));
endmodule
