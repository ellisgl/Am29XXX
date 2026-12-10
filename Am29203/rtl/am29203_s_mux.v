`default_nettype none
// Am29203 S multiplexer (Table 1) and the DB port: S is Q when I0 is HIGH,
// otherwise the DB port. DB carries the RAM B port while OEB is LOW; the
// chip then reads its own output back, as the original does.
module am29203_s_mux (
    input  wire       I0,
    input  wire       OEB_n,
    input  wire [3:0] RAM_B,
    input  wire [3:0] DB_in,
    input  wire [3:0] Q,
    output wire [3:0] DB_out,
    output wire       DB_oe,
    output wire [3:0] S
);
    assign DB_oe  = !OEB_n;
    assign DB_out = RAM_B;
    wire [3:0] db_pin = DB_oe ? RAM_B : DB_in;
    assign S = I0 ? Q : db_pin;
endmodule
