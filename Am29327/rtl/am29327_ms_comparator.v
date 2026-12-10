// Am29C327 master/slave comparator and output drivers. SLAVE LOW selects
// slave mode: F and the flags are not driven. Each output group whose enable
// (OEF, OES) is LOW is compared with the value on its pins; MSERR goes HIGH on
// a difference.
module am29327_ms_comparator (
    input  wire        SLAVE,
    input  wire        OEF_n,
    input  wire        OES_n,
    input  wire [31:0] f,            // internal values
    input  wire [6:0]  fl,
    input  wire [31:0] F_in,         // pin values
    input  wire [6:0]  FL_in,
    output wire        F_oe,
    output wire        FL_oe,
    output wire        MSERR
);
    assign F_oe  = !OEF_n && SLAVE;
    assign FL_oe = !OES_n && SLAVE;
    assign MSERR = (!OEF_n && F_in != f) || (!OES_n && FL_in != fl);
endmodule
