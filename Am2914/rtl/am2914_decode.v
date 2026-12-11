`default_nettype none
// Am2914 microinstruction decode (1983 detailed logic description, Table 1
// and Figure 11). IE_n HIGH is the "instruction disable" row: hold everything.
//   mask   ABC  000 set, 001 clear, 010 bit clear, 011 load, 101 hold, 111 bit set
//   status FG   00 clear, 01 hold, 10 load vector + 1, 11 load from S (GE LOW) else clear
//   group  LM   00 update, 01 hold, 10 load from GAR, 11 load from GE
//   clear  JK   00 none, 01 the last vector read, 10 via M, 11 all
//   irpt request enable DE 00 disable, 01 enable, 1x hold
//   vector clear enable NR 00 clear, 01 hold, 10 load (N also loads the vector hold register)
//   S LOW: read vector (enables V);  H HIGH: status overflow flip-flop loads
module am2914_decode (
    input  wire       IE_n,
    input  wire [3:0] I,
    input  wire       PASS_ALL,     // F during read vector
    input  wire       VCE,          // K during clear last vector
    output reg  [2:0] ABC,
    output reg        OE_M,
    output reg  [1:0] FG,
    output reg        OE_S_n,
    output reg  [1:0] LM,
    output reg  [1:0] JK,
    output reg  [1:0] DE,
    output reg  [1:0] NR,
    output reg        S,
    output reg        H
);
    always @* begin
        // the common row (also IE HIGH): hold everything
        ABC = 3'b101; OE_M = 1'b0; FG = 2'b01; OE_S_n = 1'b1; LM = 2'b01;
        JK = 2'b00; DE = 2'b10; NR = 2'b01; S = 1'b1; H = 1'b0;
        if (!IE_n)
            case (I)
                4'd0: begin ABC = 3'b001; FG = 2'b00; LM = 2'b10; JK = 2'b11;  // master clear
                            DE = 2'b01; NR = 2'b00; H = 1'b1; end
                4'd1: begin JK = 2'b11; NR = 2'b00; end                    // clear all interrupts
                4'd2: JK = 2'b10;                                          // clear via M bus
                4'd3: begin OE_M = 1'b1; JK = 2'b10; end                   // clear via mask register
                4'd4: begin JK = {1'b0, VCE}; NR = 2'b00; end              // clear last vector
                4'd5: begin FG = {PASS_ALL, 1'b0}; LM = 2'b00; NR = 2'b10; // read vector
                            S = 1'b0; H = 1'b1; end
                4'd6: OE_S_n = 1'b0;                                       // read status
                4'd7: OE_M = 1'b1;                                         // read mask
                4'd8: ABC = 3'b000;                                        // set mask
                4'd9: begin FG = 2'b11; LM = 2'b11; H = 1'b1; end          // load status
                4'd10: ABC = 3'b010;                                       // bit clear mask
                4'd11: ABC = 3'b111;                                       // bit set mask
                4'd12: ABC = 3'b001;                                       // clear mask
                4'd13: DE = 2'b00;                                         // disable request
                4'd14: ABC = 3'b011;                                       // load mask
                default: DE = 2'b01;                                       // enable request
            endcase
    end
endmodule
