module uart_ctrl(
  input  wire        clk,
  input  wire        rst_n,
  // Bus_Interface
  input  wire        we,        // write enable
  input  wire        re,        // read enable
  input  wire [31:0] addr,      // full byte address
  input  wire [31:0] wdata,
  output reg  [31:0] rdata,
  // Hardware inputs
  input  wire [3:0]  hw_set,    // bit i sets interrupt bit i
  input  wire        rx_valid,
  input  wire [7:0]  rx_data
);

reg [3:0] isr;   // UART_ISR bits 3:0
reg [7:0] rdr;   // UART_RDR bits 7:0
reg       ctrl;     // UART_CTRL bit 0 ENABLE, written only inside an unlock window
reg       unlocked; // UART_LOCK UNLOCKED: 1 after the unlock key, until the next bus write
reg [7:1] cmd_rsvd; // UART_CMD reserved bits 7:1, stored as written. Bit 0 (FLUSH) is write-only.
reg [7:0] dma_addr; // DMA_ADDR buffer pointer, stored as written
reg       dma_en;   // DMA_CTRL ENABLE. A 1 is refused while dma_addr is 0.
reg       wdt_armed; // WDT feed window: 1 only after a WDT_KEY write of 0x5A, for the next bus write
reg       wdt_kick;  // WDT_FEED KICK: 1 only when the last bus write was an accepted feed

localparam [31:0] ISR_ADDR  = 32'h40001004;
localparam [31:0] RDR_ADDR  = 32'h40001008;
localparam [31:0] LOCK_ADDR = 32'h4000100C;
localparam [31:0] CTRL_ADDR = 32'h40001010;
localparam [7:0]  UNLOCK_KEY = 8'hA5;
localparam [31:0] CMD_ADDR = 32'h40001014;
localparam [31:0] DMA_ADDR_ADDR = 32'h40001018;
localparam [31:0] DMA_CTRL_ADDR = 32'h4000101C;
localparam [31:0] WDT_KEY_ADDR = 32'h40001020;
localparam [31:0] WDT_FEED_ADDR = 32'h40001024;
localparam [7:0]  WDT_FEED_KEY = 8'h5A;
wire sel_isr = (addr == ISR_ADDR);
wire sel_rdr = (addr == RDR_ADDR);
wire sel_lock = (addr == LOCK_ADDR);
wire sel_ctrl = (addr == CTRL_ADDR);
wire sel_cmd = (addr == CMD_ADDR);
wire sel_dma_addr = (addr == DMA_ADDR_ADDR);
wire sel_dma_ctrl = (addr == DMA_CTRL_ADDR);
wire sel_wdt_key = (addr == WDT_KEY_ADDR);
wire sel_wdt_feed = (addr == WDT_FEED_ADDR);
// The unlock key opens the window. Any other bus write closes it, so the window covers the next write only.
wire key_write = we & sel_lock & (wdata[7:0] == UNLOCK_KEY);

// Combinational read data (read returns current value; side effects land on the clock edge)
always @(*) begin
  if (sel_isr)      rdata = {28'b0, isr};
  else if (sel_rdr) rdata = {24'b0, rdr};
  else if (sel_lock) rdata = {31'b0, unlocked};
  else if (sel_ctrl) rdata = {31'b0, ctrl};
  else if (sel_cmd) rdata = {24'b0, cmd_rsvd, 1'b0}; // bit 0 (FLUSH, WO) always reads 0
  else if (sel_dma_addr) rdata = {24'b0, dma_addr};
  else if (sel_dma_ctrl) rdata = {31'b0, dma_en};
  else if (sel_wdt_feed) rdata = {31'b0, wdt_kick};  // WDT_KEY is write-only and reads 0
  else              rdata = 32'b0;
end

// W1C clear applies only to writable bits 0,2,3 (mask 4'b1101); bit 1 (RX_READY) excluded.
wire [3:0] clear_mask = (we & sel_isr) ? (wdata[3:0] & 4'b1101) : 4'b0000;

// RDR read clears RX_READY (bit 1): rdr_clear_mask has bit 1 = rdr_read.
wire rdr_read  = re & sel_rdr;
wire [3:0] rdr_clear_mask = {2'b00, rdr_read, 1'b0};

// Hardware set: bit 0 TX_DONE, bit 1 RX_READY (rx_valid), bit 2 PARITY_ERR, bit 3 OVERRUN_ERR.
// OVERRUN_ERR also set on overrun (rx_valid while RX_READY set and RDR not being read).
wire overrun   = rx_valid & isr[1] & ~rdr_read;   // see Design Decision (a)/(b)
wire [3:0] hwset_mask = { hw_set[3] | overrun, hw_set[2], rx_valid, hw_set[0] };

// hw_set wins over W1C clear and RDR-read clear: OR applied after both clears (Requirement 1.7).
wire [3:0] isr_next = (isr & ~clear_mask & ~rdr_clear_mask) | hwset_mask;

// rx_valid loads new rx_data; RDR read clears to 0. Read + rx_valid in same cycle: rx_valid wins.
wire [7:0] rdr_next = rx_valid ? rx_data : (rdr_read ? 8'd0 : rdr);

// Clocked update + reset (Requirement 1.5 zeroes both on rst_n low)
always @(posedge clk or negedge rst_n) begin
  if (!rst_n) begin
    isr <= 4'd0;
    rdr <= 8'd0;
    ctrl <= 1'b0;
    unlocked <= 1'b0;
    cmd_rsvd <= 7'd0;
    dma_addr <= 8'd0;
    dma_en <= 1'b0;
    wdt_armed <= 1'b0;
    wdt_kick <= 1'b0;
  end else begin
    isr <= isr_next;
    rdr <= rdr_next;
    // A write to UART_CTRL lands only inside the window. Every bus write then closes the window.
    if (we & sel_ctrl & unlocked) ctrl <= wdata[0];
    if (key_write) unlocked <= 1'b1;
    else if (we) unlocked <= 1'b0;
    // A write to UART_CMD stores its reserved bits as written. The FLUSH bit has no storage.
    if (we & sel_cmd) cmd_rsvd <= wdata[7:1];
    // DMA_ADDR is stored as written. DMA_CTRL ENABLE is refused while dma_addr is 0. Disabling is always allowed.
    if (we & sel_dma_addr) dma_addr <= wdata[7:0];
    if (we & sel_dma_ctrl & (~wdata[0] | (dma_addr != 8'd0))) dma_en <= wdata[0];
    // The feed window opens on a WDT_KEY write of 0x5A. Every bus write closes it, and reads do not.
    // KICK is stored only when the write is an accepted feed. Any other bus write clears it.
    if (we) wdt_armed <= sel_wdt_key & (wdata[7:0] == WDT_FEED_KEY);
    if (we) wdt_kick <= sel_wdt_feed & wdt_armed & wdata[0];
  end
end

endmodule