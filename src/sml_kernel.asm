; Super Mario Land (GB -> NES) Static-Translated Runtime Kernel
; Target: MMC3 (Mapper 4) / Mapper 176
;
; Memory Map:
;   $0000-$00FF : Zero Page (GB CPU regs + NES runtime state)
;   $0100-$01FF : 6502 Hardware Stack (JSR/RTS)
;   $0200-$02FF : NES Shadow OAM ($4014 DMA)
;   $0300-$037F : VBlank PPU Transfer Queue (3 bytes/entry: hi, lo, val)
;   $0380-$03FF : GB HRAM ($FF80-$FFFF)
;   $0400-$04FF : GB Software Stack (PUSH/POP indexed by GB_SP)
;   $0500-$059F : GB OAM Mirror ($FE00-$FE9F)
;   $6000-$7EFF : GB WRAM ($C000-$DEFF)
;   $7F00-$7FFF : Barba Edition Portal State
;   $8000-$9FFF : R6 window -> sml.gb verbatim 8KB banks (0..7)
;   $A000-$BFFF : R7 window -> extra translated banks
;   $C000-$DFFF : BANK30 -> Translated Bank 0 code (sml_gen.inc)
;   $E000-$FFFF : BANK31 -> Fixed Runtime Kernel + Vectors

.segment "ZEROPAGE"
GB_A:           .res 1
GB_F:           .res 1  ; bit7=Z, bit6=N, bit5=H, bit4=C
GB_B:           .res 1
GB_C:           .res 1
GB_D:           .res 1
GB_E:           .res 1
GB_H:           .res 1
GB_L:           .res 1
GB_SP:          .res 1
GB_BANK:        .res 1
GB_IME:         .res 1
GB_IE:          .res 1
GB_IF:          .res 1
GB_LCDC:        .res 1
GB_STAT:        .res 1
GB_SCY:         .res 1
GB_SCX:         .res 1
GB_LY:          .res 1
GB_LYC:         .res 1
GB_PTR_L:       .res 1
GB_PTR_H:       .res 1
GB_VAL:         .res 1
GB_TMP:         .res 1
GB_TMP2:        .res 1
GB_VBLANK_REQ:  .res 1
GB_DIV:         .res 1
NES_PPUCTRL:    .res 1
NES_PPUMASK:    .res 1
NES_PAD1:       .res 1
NES_PAD1_PREV:  .res 1
PPU_Q_LEN:      .res 1
P1_KEY_SEL:     .res 1
IN_VBLANK_CB:   .res 1
CUR_CODE_BANK:  .res 1
GB_JMP_L:       .res 1
GB_JMP_H:       .res 1
GB_AUD_1D:      .res 1
GB_AUD_1V:      .res 1
GB_AUD_1L:      .res 1
GB_AUD_1HP:     .res 1
GB_AUD_2D:      .res 1
GB_AUD_2V:      .res 1
GB_AUD_2L:      .res 1
GB_AUD_2HP:     .res 1
GB_AUD_3L:      .res 1
GB_AUD_3HP:     .res 1
GB_AUD_3ON:     .res 1
GB_AUD_4V:      .res 1
CUR_R6_BANK:    .res 1
GB_BANK_X2:     .res 1

.include "sml_gen.inc"

.segment "BANK31"

PORTAL_MODE     = $7FFD
PORTAL_WIN_FLAG = $7FFE
PORTAL_DEBOUNCE = $7FFF

; $E000: Portal entry point (called by Barba PortalTramp)
    jmp PortalBoot

; ---------------------------------------------------------------------------
; Reset & Initialization
; ---------------------------------------------------------------------------
Reset:
    sei
    cld
    ldx #$40
    stx $4017               ; disable APU frame IRQ
    ldx #$FF
    txs
    inx
    stx $2000               ; disable NMI
    stx $2001               ; disable rendering
    stx $4010               ; disable DMC IRQ

@vbl1:
    bit $2002
    bpl @vbl1

    ; Clear internal RAM $0000-$07FF (skip $0100-$01FF stack)
    lda #$00
    tax
@clr_ram:
    sta $0000, x
    sta $0200, x
    sta $0300, x
    sta $0400, x
    sta $0500, x
    sta $0600, x
    sta $0700, x
    inx
    bne @clr_ram

    ; Unlock FK23C MMC3 mode ($5FF0..$5FF2), enable MMC3 WRAM ($A001 = $A0) & vertical mirroring ($A000 = 0)
    lda #$80
    sta $A001
    lda #$01
    sta $5FF0
    lda #$00
    sta $5FF1
    sta $5FF2
    sta $5FF3
    sta $A000
    lda #$A0
    sta $A001
    lda #$00
    sta PORTAL_MODE
    sta PORTAL_WIN_FLAG
    sta PORTAL_DEBOUNCE
    beq _SmlCommonInit

PortalBoot:
    sei
    cld
    ldx #$40
    stx $4017
    ldx #$FF
    txs
    inx
    stx $2000
    stx $2001
    stx $4010
@pvbl1:
    bit $2002
    bpl @pvbl1
    lda #$00
    tax
@pclr_ram:
    sta $0000, x
    sta $0200, x
    sta $0300, x
    sta $0400, x
    sta $0500, x
    sta $0600, x
    sta $0700, x
    inx
    bne @pclr_ram
    lda #$00
    sta $A000               ; vertical mirroring (preserve $5FF0/$5FF1/$A001)
    sta PORTAL_WIN_FLAG
    lda #$01
    sta PORTAL_MODE
    lda #60
    sta PORTAL_DEBOUNCE

_SmlCommonInit:

    ; Default PRG banks: R6=0 ($8000-$9FFF), R7=8 ($A000-$BFFF)
    lda #$00
    sta CUR_R6_BANK
    lda #$06
    sta $8000
    lda #$00
    sta $8001
    lda #$08
    sta CUR_CODE_BANK
    lda #$07
    sta $8000
    lda #$08
    sta $8001

@vbl2:
    bit $2002
    bpl @vbl2

    ; Clear VRAM tilemap mirror ($0600-$07FF, $7B00-$7CFF) & sound WRAM ($7D00-$7DFF)
    lda #$00
    tax
@clr_vram_mirror:
    sta $0600, x
    sta $0700, x
    sta $7B00, x
    sta $7C00, x
    sta $7D00, x
    inx
    bne @clr_vram_mirror

    ; Clear Nametable $2000-$2FFF to SML blank tile $2C
    bit $2002
    lda #$20
    sta $2006
    lda #$00
    sta $2006
    ldx #$10
    ldy #$00
    lda #$2C
@clr_nt:
    sta $2007
    iny
    bne @clr_nt
    dex
    bne @clr_nt

    ; Load 4-shade DMG Olive-Green Palette into $3F00-$3F1F
    lda #$3F
    sta $2006
    lda #$00
    sta $2006
    ldx #$00
@load_pal:
    lda DmgPalette, x
    sta $2007
    inx
    cpx #$20
    bcc @load_pal

    ; Init OAM offscreen
    lda #$FE
    ldx #$00
@clr_oam:
    sta $0200, x
    inx
    inx
    inx
    inx
    bne @clr_oam

    ; Init GB CPU state
    lda #$FF
    sta GB_SP
    lda #$01
    sta GB_BANK
    lda #$02
    sta GB_BANK_X2
    lda #$91
    sta GB_LCDC
    lda #$90
    sta NES_PPUCTRL
    lda #$1E
    sta NES_PPUMASK

    ; Enable NMI, rendering, APU & MMC3 scanline IRQ
    lda #$0F
    sta $4015
    lda #$08
    sta $4001
    sta $4005
    lda NES_PPUCTRL
    sta $2000
    lda NES_PPUMASK
    sta $2001
    cli
    ldy #$00
    jmp gb_b0_0100

; HRAM OAM DMA routine ($FFB6): copy 40 GB OAM entries from $C000 -> NES OAM $0200
gb_b0_FFB6:
    ldx #$00
@dma_c0:
    lda $6000, x            ; Byte 0: GB Y (+16)
    cmp #$A0                ; >= $A0 (including $B4 empty) -> offscreen
    bcs @hide_c0
    sec
    sbc #$10
    bcc @hide_c0            ; < $10 -> offscreen above
    adc #$2E                ; C=1 guaranteed -> NES Y = (GB Y - 16) + 47 = GB Y + $1F
    sta GB_TMP
    lda $6001, x            ; Byte 1: GB X (+8)
    sec
    sbc #$08
    cmp #160
    bcs @hide_c0
    adc #$30                ; C=0 guaranteed by bcs -> NES X = (GB X - 8) + 48
    sta $0203, x
    lda GB_TMP
    sta $0200, x
    lda $6002, x            ; Byte 2: GB Tile
    sta $0201, x
    lda $6003, x            ; Byte 3: GB Attr
    asl a
    and #$C0
    sta $0202, x
    inx
    inx
    inx
    inx
    cpx #160
    bcc @dma_c0
    rts
@hide_c0:
    lda #$FE
    sta $0200, x
    inx
    inx
    inx
    inx
    cpx #160
    bcc @dma_c0
    rts

; Native override for SML 0:3ED1: HL = $9800 + ((($FFAD-$10)>>3)*32) + (($FFAE-$08)>>3),
; stored to ($FFAF/$FFB0 = $03AF/$03B0). Replaces 32x ADD HL, DE loop.
SmlHook_3ED1:
    lda $03AD
    sec
    sbc #$10
    lsr a
    lsr a
    lsr a
    tay
    lsr a
    lsr a
    lsr a
    clc
    adc #$98
    sta GB_H
    sta $03B0
    tya
    asl a
    asl a
    asl a
    asl a
    asl a
    sta GB_L
    lda $03AE
    sec
    sbc #$08
    lsr a
    lsr a
    lsr a
    sta GB_E
    ora GB_L
    sta GB_L
    sta $03AF
    sta GB_A
    lda #$00
    sta GB_D
    sta GB_B
    ldy #$00
    rts

; Native override for SML 0:3EFE: convert VRAM ptr ($03B0/$03AF) -> screen (Y=$03AD, X=$03AE)
SmlHook_3EFE:
    lda $03B0
    sta GB_D
    lda $03AF
    sta GB_E
    lda GB_F
    and #$10
    cmp #$10                ; C = GB_F.C
    ror GB_D
    ror GB_E
    lsr GB_D
    ror GB_E
    lsr GB_D
    ror GB_E
    lsr GB_D
    ror GB_E
    lda GB_E
    sec
    sbc #$84
    and #$FE
    asl a
    bcc @r1
    ora #$01
@r1:
    asl a
    bcc @r2
    ora #$01
@r2:
    clc
    adc #$08
    sta $03AD
    lda $03AF
    and #$1F
    asl a
    asl a
    asl a
    clc
    adc #$08
    sta $03AE
    sta GB_A
    lda #$00
    sta GB_B
    php
    lda #$00
    bcc @nc
    ora #$10
@nc:
    plp
    bne @nz
    ora #$80
@nz:
    sta GB_F
    rts

; Native override for SML 0:0153: compute VRAM ptr (3ED1) and read tile once from NES VRAM mirror
SmlHook_0153:
    jsr SmlHook_3ED1
    lda GB_L
    sta GB_PTR_L
    ldx GB_H
    lda RdPageHi, x
    sta GB_PTR_H
    lda (GB_PTR_L), y
    sta GB_B
    sta GB_A
    tax
    lda #$20
    cpx #$00
    bne @nz
    ora #$80
@nz:
    sta GB_F
    rts

; Native override for SML 0:25A7: fill GB OAM Y ($C0xx..$C09C, step 4) with $B4
SmlHook_25A7:
    ldx GB_L
    cpx #$A0
    bcs @done
    lda #$B4
@loop:
    sta $6000, x
    inx
    inx
    inx
    inx
    cpx #$A0
    bcc @loop
    stx GB_L
@done:
    stx GB_A
    lda #$40
    cpx #$A0
    bne @nz
    ora #$80
@nz:
    sta GB_F
    rts

; Native override for SML 3:4823 (OAM metasprite drawer)
; Maps GB Bank 3 contiguously into $8000-$BFFF (R6=6 for $4000-$5FFF, R7=7 for $6000-$7FFF)
; and restores R7=CUR_CODE_BANK on exit so every Bank 3 table read is a direct 5-cycle load.
SmlHook_3_4823:
    ldy #$06
    sty $8000
    sty $8001
    sty CUR_R6_BANK
    iny                     ; Y = 7
    sty $8000
    sty $8001               ; R7 = 7 ($A000-$BFFF = GB $6000-$7FFF)
    ldy #$00
@slot_loop:
    lda GB_L
    sta $0397
    sta GB_PTR_L
    lda GB_H
    sta $0396
    cmp #$C0
    bcc @slot_rd_slow
    cmp #$DB
    bcs @slot_rd_slow
    sbc #$5F
    sta GB_PTR_H
    lda (GB_PTR_L), y
    jmp @slot_rd_done
@slot_rd_slow:
    jsr GbReadHL
@slot_rd_done:
    cmp #$00
    beq @draw_slot
    cmp #$80
    bne @next_slot
    sta $0395
    bne @draw_slot
@next_slot:
    lda $0397
    clc
    adc #$10
    sta GB_L
    lda $0396
    adc #$00
    sta GB_H
    dec $038F
    bne @slot_loop
    lda #$07
    sta $8000
    lda CUR_CODE_BANK
    sta $8001
    ldy #$00
    rts
@done_draw:
    lda #$00
    sta $0395
    beq @next_slot
@draw_slot:
    lda GB_H
    cmp #$C0
    bcc @cp7_slow
    cmp #$DB
    bcs @cp7_slow
    sbc #$5F
    sta GB_PTR_H
    lda GB_L
    sta GB_PTR_L
    ldy #$00
@cp7_fast:
    lda (GB_PTR_L), y
    sta $0386, y
    iny
    cpy #$07
    bcc @cp7_fast
    ldy #$00
    lda GB_L
    clc
    adc #$07
    sta GB_L
    bcc @after_cp7
    inc GB_H
    jmp @after_cp7
@cp7_slow:
    ldx #$00
@cp7_sl_lp:
    stx GB_TMP2
    jsr GbReadHL
    ldx GB_TMP2
    sta $0386, x
    inc GB_L
    bne @cp7_ni
    inc GB_H
@cp7_ni:
    inx
    cpx #$07
    bcc @cp7_sl_lp
@after_cp7:
    lda $0389
    asl a
    clc
    adc #$37
    sta GB_L
    lda #$4C
    adc #$00
    sta GB_H
    jsr @b3_read_hl
    sta GB_E
    inc GB_L
    bne @ni1
    inc GB_H
@ni1:
    jsr @b3_read_hl
    sta GB_D
    jsr @b3_read_de
    sta GB_L
    inc GB_E
    bne @ni2
    inc GB_D
@ni2:
    jsr @b3_read_de
    sta GB_H
    inc GB_E
    bne @ni3
    inc GB_D
@ni3:
    jsr @b3_read_de
    sta $0390
    inc GB_E
    bne @ni4
    inc GB_D
@ni4:
    jsr @b3_read_de
    sta $0391
    inc GB_E
    bne @ni5
    inc GB_D
@ni5:
    jsr @b3_read_hl
    sta GB_E
    inc GB_L
    bne @ni6
    inc GB_H
@ni6:
    jsr @b3_read_hl
    sta GB_D
    lda GB_H
    cmp #$40
    bcc @go_slow_tiles
    cmp #$80
    bcs @go_slow_tiles
    lda GB_D
    cmp #$40
    bcc @go_slow_tiles
    cmp #$80
    bcs @go_slow_tiles
    lda $038D
    cmp #$C0
    beq @use_fast_tiles
@go_slow_tiles:
    jmp @tile_loop
@use_fast_tiles:
    lda GB_H
    clc
    adc #$40
    sta GB_PTR_H
    lda GB_L
    sta GB_PTR_L
    lda GB_D
    clc
    adc #$40
    sta GB_JMP_H
    lda GB_E
    sta GB_JMP_L
@fast_tile_loop:
    inc GB_PTR_L
    bne @f_ni7
    inc GB_PTR_H
@f_ni7:
    lda (GB_PTR_L), y
    cmp #$FF
    bne @f_not_ff
    jmp @done_draw
@f_not_ff:
    cmp #$FD
    bne @f_not_fd
    lda $038C
    eor #$10
    sta $038C
    sta $0394
    jmp @fast_tile_loop
@f_not_fd:
    cmp #$FE
    bne @f_got_tile
    lda GB_JMP_L
    clc
    adc #$02
    sta GB_JMP_L
    bcc @fast_tile_loop
    inc GB_JMP_H
    jmp @fast_tile_loop
@f_got_tile:
    sta $0389
    lda (GB_JMP_L), y
    sta GB_C
    inc GB_JMP_L
    bne @f_ni8
    inc GB_JMP_H
@f_ni8:
    lda $038B
    and #$40
    bne @f_y_flip
    lda $0390
    clc
    adc $0387
    adc GB_C
    jmp @f_y_done
@f_y_flip:
    lda $0387
    sec
    sbc $0390
    sbc GB_C
    sbc #$08
@f_y_done:
    sta $0393
    lda (GB_JMP_L), y
    sta GB_C
    inc GB_JMP_L
    bne @f_ni9
    inc GB_JMP_H
@f_ni9:
    lda $038B
    and #$20
    bne @f_x_flip
    lda $0391
    clc
    adc $0388
    adc GB_C
    jmp @f_x_done
@f_x_flip:
    lda $0388
    sec
    sbc $0391
    sbc GB_C
    sbc #$08
@f_x_done:
    ldx $038E
    sta $6001, x
    lda $0395
    beq @f_vis_y
    lda #$FF
    bne @f_wr_y
@f_vis_y:
    lda $0393
@f_wr_y:
    sta $6000, x
    lda $0389
    sta $6002, x
    lda $038C
    ora $038B
    ora $038A
    sta $6003, x
    txa
    clc
    adc #$04
    sta $038E
    bcs @f_oam_hi
    jmp @fast_tile_loop
@f_oam_hi:
    inc $038D
    jmp @done_draw

@tile_loop:
    inc GB_L
    bne @ni7
    inc GB_H
@ni7:
    lda $038C
    sta $0394
    jsr @b3_read_hl
    cmp #$FF
    bne @not_ff
    jmp @done_draw
@not_ff:
    cmp #$FD
    bne @not_fd
    lda $038C
    eor #$10
    sta $038C
    sta $0394
    jmp @tile_loop
@not_fd:
    cmp #$FE
    bne @got_tile
    lda GB_E
    clc
    adc #$02
    sta GB_E
    bcc @tile_loop
    inc GB_D
    jmp @tile_loop
@got_tile:
    sta $0389
    lda $0387
    sta GB_B
    jsr @b3_read_de
    sta GB_C
    lda $038B
    and #$40
    bne @y_flip
    lda $0390
    clc
    adc GB_B
    adc GB_C
    jmp @y_done
@y_flip:
    lda GB_B
    sec
    sbc $0390
    sbc GB_C
    sbc #$08
@y_done:
    sta $0393
    lda $0388
    sta GB_B
    inc GB_E
    bne @ni8
    inc GB_D
@ni8:
    jsr @b3_read_de
    sta GB_C
    inc GB_E
    bne @ni9
    inc GB_D
@ni9:
    lda $038B
    and #$20
    bne @x_flip
    lda $0391
    clc
    adc GB_B
    adc GB_C
    jmp @x_done
@x_flip:
    lda GB_B
    sec
    sbc $0391
    sbc GB_C
    sbc #$08
@x_done:
    sta $0392
    lda $038D
    sec
    sbc #$60
    sta GB_PTR_H
    lda $038E
    sta GB_PTR_L
    ldy #$00
    lda $0395
    beq @vis_y
    lda #$FF
    bne @wr_y
@vis_y:
    lda $0393
@wr_y:
    sta (GB_PTR_L), y
    iny
    lda $0392
    sta (GB_PTR_L), y
    iny
    lda $0389
    sta (GB_PTR_L), y
    iny
    lda $0394
    ora $038B
    ora $038A
    sta (GB_PTR_L), y
    ldy #$00
    lda $038E
    clc
    adc #$04
    sta $038E
    bcc @ni_oam
    inc $038D
@ni_oam:
    jmp @tile_loop

@b3_read_hl:
    lda GB_H
    cmp #$40
    bcc @b3_hl_s
    cmp #$80
    bcs @b3_hl_s
    adc #$40
    sta GB_PTR_H
    lda GB_L
    sta GB_PTR_L
    lda (GB_PTR_L), y
    rts
@b3_hl_s:
    jmp GbReadHL

@b3_read_de:
    lda GB_D
    cmp #$40
    bcc @b3_de_s
    cmp #$80
    bcs @b3_de_s
    adc #$40
    sta GB_PTR_H
    lda GB_E
    sta GB_PTR_L
    lda (GB_PTR_L), y
    rts
@b3_de_s:
    jmp GbReadDE

; Native overrides for SML 0:2CDC (slot->HRAM), 0:2CEE (HRAM->slot), 0:2CE2, 0:2CF4
SmlHook_2CDC:
    lda GB_A
    asl a
    asl a
    asl a
    asl a
    sta GB_TMP
    lda GB_A
    lsr a
    lsr a
    lsr a
    lsr a
    ora GB_TMP
    sta GB_L
    lda #$D1
    sta GB_H
SmlHook_2CE2:
    ldx GB_H
    lda RdPageHi, x
    sta GB_PTR_H
    lda GB_L
    sta GB_PTR_L
    ldy #$0C
@loop:
    lda (GB_PTR_L), y
    sta $03C0, y
    dey
    bpl @loop
    jmp _SmlHook_2CE2_Exit

SmlHook_2CEE:
    lda GB_A
    asl a
    asl a
    asl a
    asl a
    sta GB_TMP
    lda GB_A
    lsr a
    lsr a
    lsr a
    lsr a
    ora GB_TMP
    sta GB_L
    lda #$D1
    sta GB_H
SmlHook_2CF4:
    ldx GB_H
    lda WrPageHi, x
    sta GB_PTR_H
    lda GB_L
    sta GB_PTR_L
    ldy #$0C
@loop:
    lda $03C0, y
    sta (GB_PTR_L), y
    dey
    bpl @loop
_SmlHook_2CE2_Exit:
    lda GB_L
    clc
    adc #$0D
    sta GB_L
    bcc @no_c
    inc GB_H
@no_c:
    lda #$CD
    sta GB_E
    lda #$FF
    sta GB_D
    lda #$00
    sta GB_B
    lda $03CC
    sta GB_A
    lda GB_F
    and #$10
    ora #$C0
    sta GB_F
    iny                     ; Y=$FF -> $00
    rts

; Native overrides for SML 0:0837 and 0:084C: scan enemy slots $D190..$D100 ($7190..$7100)
SmlHook_0837:
    lda $039C
    beq @no_dec
    dec $039C
@no_dec:
    lda #$0A
    sta GB_B
    ldx #$90
    stx GB_L
    bne _SmlHook_08_scan
SmlHook_084C:
    dec GB_B
    beq _SmlHook_08_done
    lda GB_L
    sec
    sbc #$10
    sta GB_L
    tax
_SmlHook_08_scan:
    lda $7100, x
    cmp #$FF
    bne _SmlHook_08_found
    dec GB_B
    beq _SmlHook_08_done
    txa
    sec
    sbc #$10
    sta GB_L
    tax
    bcs _SmlHook_08_scan
_SmlHook_08_done:
    lda #$00
    sta GB_B
    lda #$FF
    sta GB_D
    lda #$F0
    sta GB_E
    sta GB_L
    lda #$D0
    sta GB_H
    lda GB_F
    and #$10
    ora #$C0
    sta GB_F
    rts
_SmlHook_08_found:
    sta GB_A
    lda #$D1
    sta GB_H
    lda #$FF
    sta GB_D
    lda #$F0
    sta GB_E
    jmp SmlTramp_0851

; Native overrides for SML 0:0AE1 and 0:0AF4: Superball collision slot scan $D100..$D190
SmlHook_0AE1:
    lda $6207
    sta GB_A
    cmp #$01
    beq @ok_ae
    lda #$40
    bcs @nb_ae
    ora #$10
@nb_ae:
    sta GB_F
    rts
@ok_ae:
    lda #$0A
    sta GB_B
    ldx #$00
    stx GB_L
    beq _SmlHook_AE_scan
SmlHook_0AF4:
    dec GB_B
    beq _SmlHook_AE_done
    lda GB_L
    clc
    adc #$10
    sta GB_L
    tax
_SmlHook_AE_scan:
    lda $7100, x
    cmp #$FF
    bne _SmlHook_AE_found
    dec GB_B
    beq _SmlHook_AE_done
    txa
    clc
    adc #$10
    sta GB_L
    tax
    bcc _SmlHook_AE_scan
_SmlHook_AE_done:
    lda #$00
    sta GB_B
    sta GB_D
    lda #$10
    sta GB_E
    lda #$A0
    sta GB_L
    lda #$D1
    sta GB_H
    lda GB_F
    and #$10
    ora #$C0
    sta GB_F
    rts
_SmlHook_AE_found:
    sta GB_A
    lda #$D1
    sta GB_H
    lda #$00
    sta GB_D
    lda #$10
    sta GB_E
    jmp SmlTramp_0AF9

; Native override for SML 0:255F: scan enemy OAM slots $D100..$D190, skip $FF in 12 cycles
SmlHook_255F:
    lda #$00
    sta $7013
    sta GB_C
@slot_lp:
    lda $7013
    cmp #$14
    bcs @done_slots
    lda GB_C
    asl a
    asl a
    asl a
    asl a
    tax
    lda $7100, x
    cmp #$FF
    beq @next_slot
    lda GB_C
    sta GB_A
    jsr SmlHook_2CDC
    lda $03C3
    cmp #$E0
    bcs @despawn
    lda $03C2
    cmp #$C0
    bcs @despawn
    sta GB_A
    lda #$50
    sta GB_F
    lda GB_B
    pha
    lda GB_C
    pha
    jsr SmlTramp_25B7
    pla
    sta GB_C
    pla
    sta GB_B
    jmp @next_slot
@despawn:
    lda #$FF
    sta $03C0
    lda GB_C
    sta GB_A
    jsr SmlHook_2CEE
@next_slot:
    inc GB_C
    lda GB_C
    cmp #$0A
    bcc @slot_lp
@done_slots:
    lda $7013
    asl a
    asl a
    clc
    adc #$50
    sta GB_L
    lda #$C0
    sta GB_H
    jmp SmlHook_25A7

; Native override for SML 0:263F: scan enemy AI slots $D100..$D190, skip $FF in 9 cycles
SmlHook_263F:
    lda #$00
    sta GB_L
    lda #$D1
    sta GB_H
@slot_lp:
    ldx GB_L
    lda $7100, x
    cmp #$FF
    bne @active
    txa
    clc
    adc #$10
    sta GB_L
    cmp #$A0
    bcc @slot_lp
    lda #$A0
    sta GB_A
    lda #$C0
    sta GB_F
    rts
@active:
    lda GB_F
    and #$10
    sta GB_F
    ldx GB_SP
    lda #$D1
    sta $0400, x
    dex
    lda GB_L
    sta $0400, x
    dex
    stx GB_SP
    jsr SmlHook_2CE2
    lda #$01
    cmp CUR_R6_BANK
    beq @r6_ok
    sta CUR_R6_BANK
    ldx #$06
    stx $8000
    sta $8001
@r6_ok:
    lda $03C0
    asl a
    clc
    adc #$95
    sta GB_PTR_L
    lda #$94
    adc #$00
    sta GB_PTR_H
    lda (GB_PTR_L), y
    sta GB_E
    sta GB_L
    inc GB_PTR_L
    bne @ni
    inc GB_PTR_H
@ni:
    lda (GB_PTR_L), y
    sta GB_D
    sta GB_H
    sta GB_A
    jsr SmlTramp_266D
    ldx GB_SP
    inx
    lda $0400, x
    sta GB_L
    inx
    lda $0400, x
    sta GB_H
    stx GB_SP
    jsr SmlHook_2CF4
    lda GB_L
    clc
    adc #$03                ; SmlHook_2CF4 exited via _SmlHook_2CE2_Exit (+$0D) -> total +$10
    sta GB_L
    cmp #$A0
    bcs @done_263f
    jmp @slot_lp
@done_263f:
    sta GB_A
    lda #$C0
    sta GB_F
    rts

; Native override for SML 0:1E9B: subtract GB_B from 8 OAM X bytes ($C031..$C04D, step 4)
SmlHook_1E9B:
    ldx #$31
@lp:
    lda $6000, x
    sec
    sbc GB_B
    sta $6000, x
    inx
    inx
    inx
    inx
    cpx #$51
    bcc @lp
    sta GB_A
    stx GB_L
    lda #$C0
    sta GB_H
    lda #$04
    sta GB_E
    lda #$00
    sta GB_D
    sta GB_C
    lda #$C0
    sta GB_F
    rts

; Native override for SML 0:2C96: subtract GB_B from $03C3 and 10 enemy X coords ($D103..$D193, step $10)
SmlHook_2C96:
    lda GB_B
    beq @zero
    lda $03C3
    sec
    sbc GB_B
    sta $03C3
    ldx #$03
@lp:
    lda $7100, x
    sec
    sbc GB_B
    sta $7100, x
    txa
    clc
    adc #$10
    tax
    cmp #$A0
    bcc @lp
    sta GB_A
    lda #$40
    sta GB_F
    rts
@zero:
    sta GB_A
    lda #$A0
    sta GB_F
    rts

DmgPalette:
    ; BG palettes (4x4): $39=lightest DMG, $29=light, $19=dark, $0F=black
    .byte $39, $29, $19, $0F
    .byte $39, $29, $19, $0F
    .byte $39, $29, $19, $0F
    .byte $39, $29, $19, $0F
    ; OBJ palettes (4x4): $39=transparent, $29=light, $19=dark, $0F=black
    .byte $39, $29, $19, $0F
    .byte $39, $29, $19, $0F
    .byte $39, $29, $19, $0F
    .byte $39, $29, $19, $0F

; ---------------------------------------------------------------------------
; NMI & IRQ
; ---------------------------------------------------------------------------
Nmi:
    pha
    txa
    pha
    tya
    pha

    ; OAM DMA
    lda #$00
    sta $2003
    lda #$02
    sta $4014

    ; Flush VBlank PPU queue ($0300..$0300+PPU_Q_LEN)
    ldx PPU_Q_LEN
    beq @no_ppu_q
    bit $2002
    ldy #$00
@ppu_q_loop:
    lda $0300, y
    sta $2006
    iny
    lda $0300, y
    sta $2006
    iny
    lda $0300, y
    sta $2007
    iny
    cpy PPU_Q_LEN
    bcc @ppu_q_loop
    lda #$00
    sta PPU_Q_LEN
@no_ppu_q:

    ; Apply centered scroll: X=208 ($D0) on $2400 -> GB X=0 at NES X=48, Y=0 -> GB row 0 at NES row 6 (Y=48)
    bit $2002
    lda #208
    sta $2005
    lda #$00
    sta $2005
    lda NES_PPUCTRL
    ora #$01
    sta $2000
    lda NES_PPUMASK
    sta $2001
    beq @no_irq
    sta $E000
    lda #64                 ; 48px top border + 16px HUD = scanline 64
    sta $C000
    sta $C001
    sta $E001
@no_irq:

    ; Read NES Pad 1 -> NES_PAD1 (bits: A B Sel St U D L R)
    lda NES_PAD1
    sta NES_PAD1_PREV
    lda #$01
    sta $4016
    lda #$00
    sta $4016
    ldx #$08
@pad_loop:
    lda $4016
    lsr a
    rol NES_PAD1
    dex
    bne @pad_loop

    inc GB_DIV
    lda #$94
    sta GB_LY
    lda #$01
    sta GB_VBLANK_REQ

    lda PORTAL_MODE
    beq @no_portal_nmi
    lda $03B3               ; GB HRAM $FFB3 (SML STATE): $05/$06 = World 1-1 clear
    cmp #$05
    beq @set_win
    cmp #$06
    beq @set_win
    ldx PORTAL_WIN_FLAG
    beq @chk_debounce
    cmp #$12                ; $12 / $02 after clear -> World 1-1 beaten! Auto-return
    beq @auto_win_ret
    cmp #$02
    bne @chk_debounce
@auto_win_ret:
    jmp PortalReturn
@set_win:
    lda #$01
    sta PORTAL_WIN_FLAG
@chk_debounce:
    lda PORTAL_DEBOUNCE
    beq @chk_exit
    dec PORTAL_DEBOUNCE
    bne @no_portal_nmi
@chk_exit:
    lda NES_PAD1
    and #$30
    cmp #$30
    bne @no_portal_nmi
    jmp PortalReturn
@no_portal_nmi:

    pla
    tay
    pla
    tax
    pla
    rti

Irq:
    pha
    sta $E000               ; ack/disable MMC3 IRQ for this frame
    lda $60A5               ; $C0A5 != 0 -> use GB_SCX
    bne @use_gb_scx
    lda $03A4               ; HRAM $FFA4 -> SML playfield SCX
    jmp @set_scx
@use_gb_scx:
    lda GB_SCX
@set_scx:
    sec
    sbc #48
    sta $2005
    lda #$00
    sta $2005
    lda NES_PPUCTRL
    bcs @nt0
    ora #$01                ; SCX < 48 -> start in $2400 so GB pixel SCX lands at NES X=48
    bne @set_ctrl
@nt0:
    and #$FE                ; SCX >= 48 -> start in $2000
@set_ctrl:
    sta $2000
    pla
    rti

; ---------------------------------------------------------------------------
; Far Call / Far Jump between $A000-$BFFF code banks (BANK8..BANK15)
; Usage:
;   jsr GbFarCall  ; .byte bank, .word addr
;   jsr GbFarJmp   ; .byte bank, .word addr (never returns to caller)
; ---------------------------------------------------------------------------
GbFarCall:
    pla
    sta GB_PTR_L
    pla
    sta GB_PTR_H
    ldy #$01
    lda (GB_PTR_L), y       ; target bank
    tax
    iny
    lda (GB_PTR_L), y       ; target lo
    sta GB_JMP_L
    iny
    lda (GB_PTR_L), y       ; target hi
    sta GB_JMP_H
    ; Push return addr + 3 (skip .byte + .word)
    lda GB_PTR_L
    clc
    adc #$03
    tay
    lda GB_PTR_H
    adc #$00
    pha
    tya
    pha
    ; Save CUR_CODE_BANK and switch R7
    lda CUR_CODE_BANK
    pha
    stx CUR_CODE_BANK
    lda #$07
    sta $8000
    stx $8001
    ldy #$00
    jsr @do_ind
    ; Restore CUR_CODE_BANK
    pla
    sta CUR_CODE_BANK
    ldx #$07
    stx $8000
    sta $8001
    rts
@do_ind:
    jmp (GB_JMP_L)

GbFarJmp:
    pla
    sta GB_PTR_L
    pla
    sta GB_PTR_H
    ldy #$01
    lda (GB_PTR_L), y       ; target bank
    tax
    iny
    lda (GB_PTR_L), y
    sta GB_JMP_L
    iny
    lda (GB_PTR_L), y
    sta GB_JMP_H
    stx CUR_CODE_BANK
    lda #$07
    sta $8000
    stx $8001
    ldy #$00
    jmp (GB_JMP_L)

; ---------------------------------------------------------------------------
; GbHalt: Wait for NMI VBlank, then invoke GB VBlank ($0040) if IME != 0
; ---------------------------------------------------------------------------
GbHalt:
    lda #$00
    sta GB_VBLANK_REQ
    lda #$94
    sta GB_LY               ; signal VBlank for any LY polls
@wait:
    lda GB_VBLANK_REQ
    beq @wait
    lda #$00
    sta GB_LY
    lda GB_IME
    beq @done
    lda IN_VBLANK_CB
    bne @done
    inc IN_VBLANK_CB
    jsr gb_b0_0040
    jsr gb_b0_0050
    dec IN_VBLANK_CB
@done:
    rts

; ---------------------------------------------------------------------------
; Software Stack (PUSH / POP at $0400-$04FF)
; ---------------------------------------------------------------------------
GbPush:
    ldx GB_SP
    sta $0400, x
    dec GB_SP
    rts

GbPop:
    inc GB_SP
    ldx GB_SP
    lda $0400, x
    rts

; ---------------------------------------------------------------------------
; 16-bit Register Helpers
; ---------------------------------------------------------------------------
GbIncBC:
    inc GB_C
    bne @d
    inc GB_B
@d: rts
GbDecBC:
    lda GB_C
    bne @d
    dec GB_B
@d: dec GB_C
    rts

GbIncDE:
    inc GB_E
    bne @d
    inc GB_D
@d: rts
GbDecDE:
    lda GB_E
    bne @d
    dec GB_D
@d: dec GB_E
    rts

GbIncHL:
    inc GB_L
    bne @d
    inc GB_H
@d: rts
GbDecHL:
    lda GB_L
    bne @d
    dec GB_H
@d: dec GB_L
    rts

GbAddHL_BC:
    lda GB_L
    clc
    adc GB_C
    sta GB_L
    lda GB_H
    adc GB_B
    sta GB_H
    jmp _SetCarryFrom6502
GbAddHL_DE:
    lda GB_L
    clc
    adc GB_E
    sta GB_L
    lda GB_H
    adc GB_D
    sta GB_H
    jmp _SetCarryFrom6502
GbAddHL_HL:
    lda GB_L
    asl a
    sta GB_L
    lda GB_H
    rol a
    sta GB_H
    jmp _SetCarryFrom6502
GbAddHL_SP:
    rts

_SetCarryFrom6502:
    lda GB_F
    and #$80
    bcc @nc
    ora #$10
@nc:
    sta GB_F
    rts

; ---------------------------------------------------------------------------
; Memory Read / Write Shims
; ---------------------------------------------------------------------------
GbReadBC:
    lda GB_C
    sta GB_PTR_L
    lda GB_B
    sta GB_PTR_H
    jmp GbReadPtr
GbReadDE:
    lda GB_E
    sta GB_PTR_L
    lda GB_D
    sta GB_PTR_H
    jmp GbReadPtr
GbReadHL:
    lda GB_L
    sta GB_PTR_L
    lda GB_H
    sta GB_PTR_H
GbReadPtr:
    ldx GB_PTR_H
    lda RdPageHi, x
    beq @rom
    bmi @not_oam_r
    cmp #$01
    beq @ret_zero
    sta GB_PTR_H
    lda (GB_PTR_L), y
    rts
@ret_zero:
    lda #$00
    rts
@not_oam_r:
    ; $FF00-$FFFF
    lda GB_PTR_L
    cmp #$80
    bcc @io_read
    tax
    lda $0300, x
    rts
@io_read:
    jmp GbIoRead
@rom:
    lda RomR6Tbl, x
    bpl @read_r6
    and #$01
    ora GB_BANK_X2
@read_r6:
    cmp CUR_R6_BANK
    beq @r6_ready
    sta CUR_R6_BANK
    ldx #$06
    stx $8000
    sta $8001
@r6_ready:
    lda GB_PTR_H
    and #$1F
    ora #$80
    sta GB_PTR_H
    lda (GB_PTR_L), y
    rts

GbWriteBC:
    sta GB_VAL
    lda GB_C
    sta GB_PTR_L
    lda GB_B
    sta GB_PTR_H
    jmp _GbWritePtrVal
GbWriteDE:
    sta GB_VAL
    lda GB_E
    sta GB_PTR_L
    lda GB_D
    sta GB_PTR_H
    jmp _GbWritePtrVal
GbWriteHL:
    sta GB_VAL
    lda GB_L
    sta GB_PTR_L
    lda GB_H
    sta GB_PTR_H
    jmp _GbWritePtrVal
GbWritePtr:
    sta GB_VAL
_GbWritePtrVal:
    ldx GB_PTR_H
    lda WrPageHi, x
    bmi @wr_special
    beq @wr_rom
    cmp #$01
    beq @ret
    sta GB_PTR_H
    lda GB_VAL
    sta (GB_PTR_L), y
@ret:
    rts
@wr_special:
    cmp #$FF
    beq @not_oam
    cmp #$80
    bne @wr_vram_map
    jmp @vram_chr           ; $8000-$97FF -> CHR-RAM
@wr_vram_map:
    lda GB_PTR_H
    jmp @vram_map
@wr_rom:
    txa
    cmp #$20
    bcc @ret
    cmp #$40
    bcc @mbc1
    rts
@not_oam:
    ; $FF00-$FFFF
    lda GB_PTR_L
    cmp #$80
    bcs @hram
    jmp GbIoWrite
@hram:
    tax
    lda GB_VAL
    sta $0300, x
    rts
@mbc1:
    lda GB_VAL
    and #$03
    bne @mbc_ok
    lda #$01
@mbc_ok:
    sta GB_BANK
    asl a
    sta GB_BANK_X2
    rts
@vram_chr:
    ; Convert GB 2bpp (lo0,hi0..lo7,hi7) -> NES planar 2bpp (lo0..7, hi0..7)
    lda GB_PTR_L
    and #$0E
    lsr a
    sta GB_TMP              ; row (0..7)
    lda GB_PTR_L
    and #$01
    asl a
    asl a
    asl a
    ora GB_TMP              ; plane|row (0..15)
    sta GB_TMP
    lda GB_PTR_L
    and #$F0
    ora GB_TMP
    sta GB_TMP              ; nes_chr_lo
    lda GB_PTR_H
    sec
    sbc #$80
    sta GB_TMP2             ; nes_chr_hi ($00..$17)
    lda NES_PPUMASK
    bne @chr_buffered
    ; LCD off: write directly to PPU (guard against NMI clobbering $2006 latch)
    sei
    bit $2002
    lda GB_TMP2
    sta $2006
    ldx GB_TMP
    stx $2006
    lda GB_VAL
    sta $2007
    lda GB_TMP2
    cmp #$08
    bcc @ret_chr_cli
    cmp #$10
    bcs @ret_chr_cli
    clc
    adc #$10                ; $08..$0F -> $18..$1F
    sta $2006
    stx $2006
    lda GB_VAL
    sta $2007
@ret_chr_cli:
    cli
@ret_chr:
    rts
@chr_buffered:
    ; LCD on: queue into $0300+PPU_Q_LEN (drop if queue full inside VBlank callback)
    lda PPU_Q_LEN
    cmp #90
    bcc @chr_q_push
    lda IN_VBLANK_CB
    bne @ret_chr
    jsr GbHalt
@chr_q_push:
    ldx PPU_Q_LEN
    lda GB_TMP2
    sta $0300, x
    inx
    lda GB_TMP
    sta $0300, x
    inx
    lda GB_VAL
    sta $0300, x
    inx
    stx PPU_Q_LEN
    rts
@vram_map:
    ; Mirror $9800-$99FF -> $0600-$07FF, $9A00-$9BFF -> $7B00-$7CFF
    cmp #$9A
    bcc @vram_m_lo
    sec
    sbc #$1F                ; $9A..$9B -> $7B..$7C
    bne @vram_m_wr
@vram_m_lo:
    sec
    sbc #$92
@vram_m_wr:
    sta GB_TMP2
    lda GB_PTR_H
    pha
    lda GB_TMP2
    sta GB_PTR_H
    lda GB_VAL
    sta (GB_PTR_L), y
    pla
    sta GB_PTR_H
    ; Map GB $9800-$9A3F (rows 0..17) -> NES $20C0-$22FF & $24C0-$26FF (centered at Y=48)
    cmp #$9A
    bcc @q_ok
    bne @vram_done
    lda GB_PTR_L
    cmp #$40
    bcc @q_ok
@vram_done:
    rts
@q_ok:
    ; Clip HUD rows 0..1 ($9800-$983F) columns 20..31 so HUD side margins stay blank
    lda GB_PTR_H
    cmp #$98
    bne @not_hud_clip
    lda GB_PTR_L
    cmp #$40
    bcs @not_hud_clip
    and #$1F
    cmp #20
    bcs @vram_done
@not_hud_clip:
    lda GB_PTR_L
    clc
    adc #$C0
    sta GB_TMP              ; nes_nt_lo
    lda GB_PTR_H
    adc #$88                ; $98 + $88 + C = $20 (+ carry)
    sta GB_TMP2             ; nes_nt_hi ($20..$22)
    lda NES_PPUMASK
    bne @q_buffered
    ; LCD/rendering is OFF: write directly to both $2000 and $2400 nametables
    sei
    bit $2002
    lda GB_TMP2
    sta $2006
    ldx GB_TMP
    stx $2006
    lda GB_VAL
    sta $2007
    lda GB_TMP2
    ora #$04
    sta $2006
    stx $2006
    lda GB_VAL
    sta $2007
    cli
    rts
@q_buffered:
    lda PPU_Q_LEN
    cmp #121
    bcc @q_push
    lda IN_VBLANK_CB
    bne @vram_done
    jsr GbHalt
@q_push:
    ldx PPU_Q_LEN
    lda GB_TMP2
    sta $0300, x
    inx
    lda GB_TMP
    sta $0300, x
    inx
    lda GB_VAL
    sta $0300, x
    inx
    lda GB_TMP2
    ora #$04
    sta $0300, x
    inx
    lda GB_TMP
    sta $0300, x
    inx
    lda GB_VAL
    sta $0300, x
    inx
    stx PPU_Q_LEN
    rts
@oam:
    ldx GB_PTR_L
    lda GB_VAL
    sta $0500, x
    rts
@io_write:
    jmp GbIoWrite

; ---------------------------------------------------------------------------
; GB I/O Shims ($FF00-$FF7F)
; ---------------------------------------------------------------------------
GbIoRead:
    lda GB_PTR_L
    beq @joypad
    cmp #$04
    beq @div
    cmp #$40
    beq @lcdc
    cmp #$41
    beq @stat
    cmp #$42
    beq @scy
    cmp #$43
    beq @scx
    cmp #$44
    beq @ly
    cmp #$45
    beq @lyc
    lda #$00
    rts
@div:
    inc GB_DIV
    lda GB_DIV
    rts
@lcdc:
    lda GB_LCDC
    rts
@stat:
    lda #$00                ; Mode 0 HBlank ready
    rts
@scy:
    lda GB_SCY
    rts
@scx:
    lda GB_SCX
    rts
@ly:
    lda GB_LY
    rts
@lyc:
    lda GB_LYC
    rts
@joypad:
    ; Active-low GB joypad: P14 ($10)=0 -> D-pad, P15 ($20)=0 -> A/B/Sel/St
    ; NES_PAD1 bits: 7=A, 6=B, 5=Sel, 4=St, 3=U, 2=D, 1=L, 0=R
    lda #$0F
    sta GB_TMP
    lda P1_KEY_SEL
    and #$10
    bne @chk_btn
    ; D-pad: GB bit3=Down, bit2=Up, bit1=Left, bit0=Right
    lda NES_PAD1
    and #$01                ; Right
    beq @no_r
    lda GB_TMP
    and #$FE
    sta GB_TMP
@no_r:
    lda NES_PAD1
    and #$02                ; Left
    beq @no_l
    lda GB_TMP
    and #$FD
    sta GB_TMP
@no_l:
    lda NES_PAD1
    and #$08                ; Up
    beq @no_u
    lda GB_TMP
    and #$FB
    sta GB_TMP
@no_u:
    lda NES_PAD1
    and #$04                ; Down
    beq @chk_btn
    lda GB_TMP
    and #$F7
    sta GB_TMP
@chk_btn:
    lda P1_KEY_SEL
    and #$20
    bne @jp_done
    ; Buttons: GB bit3=Start, bit2=Select, bit1=B, bit0=A
    lda NES_PAD1
    and #$80                ; A
    beq @no_a
    lda GB_TMP
    and #$FE
    sta GB_TMP
@no_a:
    lda NES_PAD1
    and #$40                ; B
    beq @no_b
    lda GB_TMP
    and #$FD
    sta GB_TMP
@no_b:
    lda NES_PAD1
    and #$20                ; Select
    beq @no_sel
    lda GB_TMP
    and #$FB
    sta GB_TMP
@no_sel:
    lda NES_PAD1
    and #$10                ; Start
    beq @jp_done
    lda GB_TMP
    and #$F7
    sta GB_TMP
@jp_done:
    lda GB_TMP
    ora P1_KEY_SEL
    rts

GbIoWrite:
    lda GB_PTR_L
    beq @joypad
    cmp #$10
    bcc @ret_io
    cmp #$27
    bcs @not_aud
    jmp GbAudioWrite
@not_aud:
    cmp #$40
    beq @lcdc
    cmp #$41
    beq @stat
    cmp #$42
    beq @scy
    cmp #$43
    beq @scx
    cmp #$45
    beq @lyc
    cmp #$46
    beq @oam_dma
@ret_io:
    rts
@joypad:
    lda GB_VAL
    and #$30
    sta P1_KEY_SEL
    rts
@lcdc:
    lda GB_VAL
    sta GB_LCDC
    and #$80
    beq @lcd_off
    lda #$1E
    sta NES_PPUMASK
    rts
@lcd_off:
    lda #$00
    sta NES_PPUMASK
    sta $2001
    rts
@stat:
    lda GB_VAL
    sta GB_STAT
    rts
@scy:
    lda GB_VAL
    sta GB_SCY
    rts
@scx:
    lda GB_VAL
    sta GB_SCX
    rts
@lyc:
    lda GB_VAL
    sta GB_LYC
    rts
@oam_dma:
    ; Convert 40 GB OAM entries from (GB_VAL << 8) to NES OAM ($0200)
    lda GB_VAL
    sec
    sbc #$60
    sta GB_PTR_H
    lda #$00
    sta GB_PTR_L
    tay
    tax
@dma_loop:
    lda (GB_PTR_L), y       ; Byte 0: GB Y (offset +16)
    sec
    sbc #$10
    cmp #144
    bcs @hide_oam
    clc
    adc #$2F                ; NES Y = (GB Y - 16) - 1 + 48
    sta GB_TMP
    iny
    lda (GB_PTR_L), y       ; Byte 1: GB X (offset +8)
    sec
    sbc #$08
    cmp #160
    bcs @hide_oam_y1
    clc
    adc #$30                ; NES X = (GB X - 8) + 48
    sta $0203, x
    lda GB_TMP
    sta $0200, x
    iny
    lda (GB_PTR_L), y       ; Byte 2: GB Tile
    sta $0201, x
    iny
    lda (GB_PTR_L), y       ; Byte 3: GB Attr
    asl a                   ; shift GB bit6->bit7 (V-flip), bit5->bit6 (H-flip)
    and #$C0                ; clear behind-BG bit
    sta $0202, x
    iny
    bne @next_oam
@hide_oam:
    iny
@hide_oam_y1:
    iny
    iny
    iny
    lda #$FE
    sta $0200, x
@next_oam:
    inx
    inx
    inx
    inx
    cpy #160
    bcc @dma_loop
    ldy #$00
    rts

; ---------------------------------------------------------------------------
; ALU & Rotate Helpers (A = operand on entry)
; ---------------------------------------------------------------------------
GbAlu_ADD:
    sta GB_TMP
    eor GB_A
    sta GB_TMP2
    lda GB_A
    clc
    adc GB_TMP
    sta GB_A
    jmp _AluFlagsAdd
GbAlu_ADC:
    sta GB_TMP
    eor GB_A
    sta GB_TMP2
    lda GB_F
    and #$10
    beq @nc
    sec
    bcs @do_adc
@nc:
    clc
@do_adc:
    lda GB_A
    adc GB_TMP
    sta GB_A
_AluFlagsAdd:
    lda #$00
    bcc @no_c
    ora #$10
@no_c:
    sta GB_F
    lda GB_TMP2
    eor GB_A
    and #$10
    beq @no_h
    lda GB_F
    ora #$20
    sta GB_F
@no_h:
    ldx GB_A
    bne @no_z
    lda GB_F
    ora #$80
    sta GB_F
@no_z:
    rts

GbAlu_SUB:
    sta GB_TMP
    eor GB_A
    sta GB_TMP2
    lda GB_A
    sec
    sbc GB_TMP
    sta GB_A
    jmp _AluFlagsSub
GbAlu_SBC:
    sta GB_TMP
    eor GB_A
    sta GB_TMP2
    lda GB_F
    and #$10
    beq @c
    clc
    bcc @do_sbc
@c:
    sec
@do_sbc:
    lda GB_A
    sbc GB_TMP
    sta GB_A
_AluFlagsSub:
    lda #$40                ; N=1
    bcs @no_b
    ora #$10                ; C=1 (borrow)
@no_b:
    sta GB_F
    lda GB_TMP2
    eor GB_A
    and #$10
    beq @no_h
    lda GB_F
    ora #$20
    sta GB_F
@no_h:
    ldx GB_A
    bne @no_z
    lda GB_F
    ora #$80
    sta GB_F
@no_z:
    rts

GbAlu_CP:
    sta GB_TMP
    lda GB_A
    sec
    sbc GB_TMP
    php
    lda #$40
    bcs @no_b
    ora #$10
@no_b:
    plp
    bne @done
    ora #$80
@done:
    sta GB_F
    rts

GbAlu_AND:
    and GB_A
    sta GB_A
    lda #$20                ; H=1
    bne _AluLogicZ
GbAlu_XOR:
    eor GB_A
    sta GB_A
    lda #$00
    beq _AluLogicZ
GbAlu_OR:
    ora GB_A
    sta GB_A
    lda #$00
_AluLogicZ:
    ldx GB_A
    bne @nz
    ora #$80
@nz:
    sta GB_F
    rts

GbRlca:
    lda GB_A
    asl a
    bcc @nc
    ora #$01
    sta GB_A
    lda #$10
    sta GB_F
    rts
@nc:
    sta GB_A
    lda #$00
    sta GB_F
    rts

GbRrca:
    lda GB_A
    lsr a
    bcc @nc
    ora #$80
    sta GB_A
    lda #$10
    sta GB_F
    rts
@nc:
    sta GB_A
    lda #$00
    sta GB_F
    rts

GbRla:
    lda GB_F
    and #$10
    cmp #$10                ; C = GB_F.C
    rol GB_A
    lda #$00
    bcc @nc
    lda #$10
@nc:
    sta GB_F
    rts

GbRra:
    lda GB_F
    and #$10
    cmp #$10
    ror GB_A
    lda #$00
    bcc @nc
    lda #$10
@nc:
    sta GB_F
    rts

GbCb_RLC:
    asl a
    bcc @nc
    ora #$01
    jmp _CbCarryZ
@nc:
    clc
    jmp _CbCarryZ
GbCb_RRC:
    lsr a
    bcc @nc
    ora #$80
    jmp _CbCarryZ
@nc:
    clc
    jmp _CbCarryZ
GbCb_RL:
    sta GB_TMP
    lda GB_F
    and #$10
    cmp #$10
    lda GB_TMP
    rol a
    jmp _CbCarryZ
GbCb_RR:
    sta GB_TMP
    lda GB_F
    and #$10
    cmp #$10
    lda GB_TMP
    ror a
    jmp _CbCarryZ
GbCb_SLA:
    asl a
    jmp _CbCarryZ
GbCb_SRA:
    cmp #$80
    ror a
    jmp _CbCarryZ
GbCb_SRL:
    lsr a
    jmp _CbCarryZ
GbCb_SWAP:
    sta GB_TMP
    asl a
    asl a
    asl a
    asl a
    sta GB_TMP2
    lda GB_TMP
    lsr a
    lsr a
    lsr a
    lsr a
    ora GB_TMP2
    clc
_CbCarryZ:
    tax
    lda #$00
    bcc @nc
    ora #$10
@nc:
    cpx #$00
    bne @nz
    ora #$80
@nz:
    sta GB_F
    txa
    rts

GbDaa:
    ; Standard LR35902 BCD adjustment for GB_A after ADD/ADC/SUB/SBC
    lda GB_A
    sta GB_TMP
    lda GB_F
    and #$40
    bne @sub
    lda GB_F
    and #$20                ; H flag?
    bne @add06
    lda GB_TMP
    and #$0F
    cmp #$0A
    bcc @chk_hi
@add06:
    lda GB_TMP
    clc
    adc #$06
    sta GB_TMP
    bcc @chk_hi
    lda GB_F
    ora #$10
    sta GB_F
@chk_hi:
    lda GB_F
    and #$10
    bne @add60
    lda GB_TMP
    cmp #$A0
    bcc @done_nc
@add60:
    lda GB_TMP
    clc
    adc #$60
    sta GB_TMP
    lda #$10
    bne @set_f
@done_nc:
    lda #$00
    beq @set_f
@sub:
    lda GB_F
    and #$20                ; H flag?
    beq @sub_chk_c
    lda GB_TMP
    sec
    sbc #$06
    sta GB_TMP
@sub_chk_c:
    lda GB_F
    and #$10                ; C flag?
    beq @done_sub
    lda GB_TMP
    sec
    sbc #$60
    sta GB_TMP
@done_sub:
    lda GB_F
    and #$50                ; preserve N=1 and C, clear H
@set_f:
    ldx GB_TMP
    stx GB_A
    bne @nz
    ora #$80
@nz:
    sta GB_F
    rts

; ---------------------------------------------------------------------------
; 2A03 Audio Bridge ($FF10-$FF26 -> NES APU $4000-$4015)
; ---------------------------------------------------------------------------
GbAudioWrite:
    ; GB_PTR_L is $10..$26
    sec
    sbc #$10
    asl a
    tax
    lda GbAudTbl, x
    sta GB_JMP_L
    lda GbAudTbl+1, x
    sta GB_JMP_H
    jmp (GB_JMP_L)
GbAudNoop:
    rts
GbAudTbl:
    .word GbAudNoop, @nr11, @nr12, @nr13, @nr14
    .word GbAudNoop, @nr21, @nr22, @nr23, @nr24
    .word @nr30, GbAudNoop, @nr32, @nr33, @nr34
    .word GbAudNoop, GbAudNoop, @nr42, @nr43, @nr44
    .word GbAudNoop, GbAudNoop, @nr52
@nr11:
    lda GB_VAL
    and #$C0
    sta GB_AUD_1D
    ora #$30
    ora GB_AUD_1V
    sta $4000
    rts
@nr12:
    lda GB_VAL
    and #$F8
    beq @nr12_mute
    lda GB_VAL
    lsr a
    lsr a
    lsr a
    lsr a
    sta GB_AUD_1V
    ora #$30
    ora GB_AUD_1D
    sta $4000
    rts
@nr12_mute:
    lda #$00
    sta GB_AUD_1V
    lda #$30
    sta $4000
    rts
@nr13:
    lda GB_VAL
    sta GB_AUD_1L
    rts
@nr14:
    lda GB_VAL
    and #$07
    sta GB_TMP2
    lda GB_AUD_1L
    jsr _GbFreqToNes
    sta $4002
    lda GB_VAL
    bmi @nr14_trig
    lda GB_TMP2
    cmp GB_AUD_1HP
    beq @nr14_done
@nr14_trig:
    lda GB_TMP2
    sta GB_AUD_1HP
    ora #$08
    sta $4003
@nr14_done:
    rts
@nr21:
    lda GB_VAL
    and #$C0
    sta GB_AUD_2D
    ora #$30
    ora GB_AUD_2V
    sta $4004
    rts
@nr22:
    lda GB_VAL
    and #$F8
    beq @nr22_mute
    lda GB_VAL
    lsr a
    lsr a
    lsr a
    lsr a
    sta GB_AUD_2V
    ora #$30
    ora GB_AUD_2D
    sta $4004
    rts
@nr22_mute:
    lda #$00
    sta GB_AUD_2V
    lda #$30
    sta $4004
    rts
@nr23:
    lda GB_VAL
    sta GB_AUD_2L
    rts
@nr24:
    lda GB_VAL
    and #$07
    sta GB_TMP2
    lda GB_AUD_2L
    jsr _GbFreqToNes
    sta $4006
    lda GB_VAL
    bmi @nr24_trig
    lda GB_TMP2
    cmp GB_AUD_2HP
    beq @nr24_done
@nr24_trig:
    lda GB_TMP2
    sta GB_AUD_2HP
    ora #$08
    sta $4007
@nr24_done:
    rts
@nr30:
    lda GB_VAL
    and #$80
    sta GB_AUD_3ON
    bne @nr30_done
    lda #$00
    sta $4008
@nr30_done:
    rts
@nr32:
    lda GB_AUD_3ON
    beq @nr32_mute
    lda GB_VAL
    and #$60
    beq @nr32_mute
    lda #$FF
    sta $4008
    rts
@nr32_mute:
    lda #$00
    sta $4008
    rts
@nr33:
    lda GB_VAL
    sta GB_AUD_3L
    rts
@nr34:
    lda GB_VAL
    and #$07
    sta GB_TMP2
    lda GB_AUD_3L
    jsr _GbFreqToNes
    sta $400A
    lda GB_VAL
    bmi @nr34_trig
    lda GB_TMP2
    cmp GB_AUD_3HP
    beq @nr34_done
@nr34_trig:
    lda GB_TMP2
    sta GB_AUD_3HP
    ora #$08
    sta $400B
@nr34_done:
    rts
@nr42:
    lda GB_VAL
    and #$F8
    beq @nr42_mute
    lda GB_VAL
    and #$07
    bne @nr42_env
    lda GB_VAL
    lsr a
    lsr a
    lsr a
    lsr a
    sta GB_AUD_4V
    ora #$10                ; L=0 (length counter enabled), C=1 (constant vol)
    sta $400C
    rts
@nr42_env:
    sta GB_AUD_4V
    sta $400C               ; L=0, C=0 (hardware envelope decay to 0)
    rts
@nr42_mute:
    lda #$00
    sta GB_AUD_4V
    lda #$30
    sta $400C
    rts
@nr43:
    ; Map GB NR43 (SSSS W DDD) -> NES $400E (M000 PPPP)
    lda GB_VAL
    lsr a
    lsr a
    lsr a
    lsr a
    clc
    adc #$02
    cmp #16
    bcc @nr43_ok
    lda #15
@nr43_ok:
    sta GB_TMP
    lda GB_VAL
    and #$08
    beq @nr43_no7
    lda #$80
    ora GB_TMP
    bne @nr43_wr
@nr43_no7:
    lda GB_TMP
@nr43_wr:
    sta $400E
    rts
@nr44:
    lda GB_VAL
    bpl @nr44_done
    lda #$38                ; short 6-frame NES length counter so noise never hangs
    sta $400F
@nr44_done:
    rts
@nr52:
    lda GB_VAL
    bmi @nr52_on
    lda #$00
    sta $4015
    rts
@nr52_on:
    lda #$0F
    sta $4015
    rts

; Input: A = freq_lo, GB_TMP2 = freq_hi (0..7)
; Output: A = T_NES_lo, GB_TMP2 = T_NES_hi (0..7)
;   diff = 2047 - F_GB = (7 - freq_hi, ~freq_lo)
;   T_NES = diff - (diff >> 3) - (diff >> 6)
_GbFreqToNes:
    eor #$FF
    sta GB_TMP              ; diff_lo
    lda #$07
    sec
    sbc GB_TMP2
    sta GB_TMP2             ; diff_hi
    pha                     ; push diff_hi
    lda GB_TMP
    pha                     ; push diff_lo
    lda GB_TMP2
    lsr a
    ror GB_TMP
    lsr a
    ror GB_TMP
    lsr a
    ror GB_TMP              ; A = diff_hi >> 3, GB_TMP = diff_lo >> 3
    tax                     ; X = (diff >> 3)_hi
    pla                     ; diff_lo
    sec
    sbc GB_TMP
    sta GB_TMP              ; T_lo
    pla                     ; diff_hi
    stx GB_TMP2
    sbc GB_TMP2
    sta GB_TMP2             ; T_hi
    lda GB_TMP
    rts

RdPageHi:
    .repeat 128
        .byte $00
    .endrepeat
    .repeat 24
        .byte $01
    .endrepeat
    .byte $06, $07, $7B, $7C
    .repeat 36
        .byte $01
    .endrepeat
    .repeat 27, i
        .byte $60 + i
    .endrepeat
    .byte $01, $01, $01, $01
    .byte $7D
    .repeat 30
        .byte $01
    .endrepeat
    .byte $05
    .byte $FF

WrPageHi:
    .repeat 128
        .byte $00
    .endrepeat
    .repeat 24
        .byte $80
    .endrepeat
    .repeat 4
        .byte $81
    .endrepeat
    .repeat 36
        .byte $01
    .endrepeat
    .repeat 27, i
        .byte $60 + i
    .endrepeat
    .byte $01, $01, $01, $01
    .byte $7D
    .repeat 30
        .byte $01
    .endrepeat
    .byte $05
    .byte $FF

RomR6Tbl:
    .repeat 32
        .byte $00
    .endrepeat
    .repeat 32
        .byte $01
    .endrepeat
    .repeat 32
        .byte $80
    .endrepeat
    .repeat 32
        .byte $81
    .endrepeat

.export PortalTrampSlot
PortalReturn:
    sei
    lda #$00
    sta $2000
    sta $2001
    sta $4015
    sta $E000
    ldx PORTAL_WIN_FLAG
    ldy #63
@cp_tramp:
    lda PortalTrampSlot, y
    sta $0300, y
    dey
    bpl @cp_tramp
    jmp $0300
PortalTrampSlot:
    .res 64, $EA

.segment "VECTORS"
    .word Nmi
    .word Reset
    .word Irq
