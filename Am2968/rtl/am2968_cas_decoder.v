`default_nettype none
// Am2968 CAS decoder (CAS Output Function Table): with CASI HIGH, the CAS
// picked by the bank counter in refresh with scrubbing (MC 01), the one picked
// by the bank latch in Read/Write with CS LOW, otherwise all HIGH.
module am2968_cas_decoder (
    input  wire       CASI,
    input  wire       CS_n,
    input  wire [1:0] MC,
    input  wire [1:0] BANK_L,
    input  wire [1:0] BANK_C,
    output wire [3:0] CAS_n
);
    assign CAS_n = !CASI ? 4'hF :
                   MC == 2'b01 ? ~(4'd1 << BANK_C) :
                   MC == 2'b10 && !CS_n ? ~(4'd1 << BANK_L) : 4'hF;
endmodule
