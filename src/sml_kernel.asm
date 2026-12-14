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

.include "sml_gen.inc"

.segment "BANK31"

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

    ; Unlock FK23C MMC3 mode ($5FF0..$5FF2), enable MMC3 WRAM ($A001 = $80) & vertical mirroring ($A000 = 0)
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

    jmp gb_b0_0100

; HRAM OAM DMA routine ($FFB6): copy 40 GB OAM entries from $C000 -> NES OAM $0200
gb_b0_FFB6:
    lda #$C0
    sta GB_VAL
    lda #$46
    sta GB_PTR_L
    lda #$FF
    sta GB_PTR_H
    jmp GbIoWrite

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
    lda GB_PTR_H
    bpl @rom
    cmp #$C0
    bcc @vram
    cmp #$DB
    bcc @wram_lo
    cmp #$DF
    beq @wram_df
    cmp #$FE
    bcc @ret_zero
    cmp #$FF
    bcs @not_oam_r
    jmp @oam
@wram_df:
    lda #$7D                ; $DFxx -> $7Dxx (sound engine WRAM)
    bne @wram_rd
@wram_lo:
    sec
    sbc #$60
@wram_rd:
    sta GB_PTR_H
    ldy #$00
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
    cmp #$40
    bcs @romx
    ; Bank 0 ($0000-$3FFF) -> R6 = 0 or 1
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a                   ; 0 if <$2000, 1 if $2000-$3FFF
    jmp @read_r6
@romx:
    ; Bank 1..3 ($4000-$7FFF) -> R6 = GB_BANK*2 + (0 or 1)
    sec
    sbc #$40
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    sta GB_TMP
    lda GB_BANK
    asl a
    ora GB_TMP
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
    ldy #$00
    lda (GB_PTR_L), y
    rts
@vram:
    cmp #$98
    bcc @vram_zero
    cmp #$9A
    bcc @vram_lo
    cmp #$9C
    bcs @vram_zero
    sec
    sbc #$21                ; $9A..$9B -> $7B..$7C
    bne @vram_rd
@vram_lo:
    sec
    sbc #$92                ; $98..$99 -> $06..$07
@vram_rd:
    sta GB_PTR_H
    ldy #$00
    lda (GB_PTR_L), y
    rts
@vram_zero:
    lda #$00
    rts
@oam:
    ldx GB_PTR_L
    lda $0500, x
    rts

; Note: clean ROM read using preserved GB_PTR_H
; Patch @read_r6 above cleanly: we'll use GB_TMP + 16-bit indirect at GB_TMP_PTR
GbWriteBC:
    sta GB_VAL
    lda GB_C
    sta GB_PTR_L
    lda GB_B
    sta GB_PTR_H
    lda GB_VAL
    jmp GbWritePtr
GbWriteDE:
    sta GB_VAL
    lda GB_E
    sta GB_PTR_L
    lda GB_D
    sta GB_PTR_H
    lda GB_VAL
    jmp GbWritePtr
GbWriteHL:
    sta GB_VAL
    lda GB_L
    sta GB_PTR_L
    lda GB_H
    sta GB_PTR_H
    lda GB_VAL
GbWritePtr:
    sta GB_VAL
    lda GB_PTR_H
    bpl @wr_rom
    cmp #$C0
    bcc @wr_vram
    cmp #$DB
    bcc @wram_wr_lo
    cmp #$DF
    beq @wram_wr_df
    cmp #$FE
    bcc @ret
    cmp #$FF
    bcs @not_oam
    jmp @oam
@wram_wr_df:
    lda #$7D
    bne @wram_wr_go
@wram_wr_lo:
    sec
    sbc #$60
@wram_wr_go:
    sta GB_PTR_H
    ldy #$00
    lda GB_VAL
    sta (GB_PTR_L), y
    rts
@wr_rom:
    cmp #$20
    bcc @ret
    cmp #$40
    bcc @mbc1
    rts
@wr_vram:
    cmp #$98
    bcs @not_chr
    jmp @vram_chr           ; $8000-$97FF -> CHR-RAM
@not_chr:
    cmp #$9C
    bcs @ret
    jmp @vram_map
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
@ret:
    rts
@mbc1:
    lda GB_VAL
    and #$03
    bne @mbc_ok
    lda #$01
@mbc_ok:
    sta GB_BANK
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
    ldy GB_VAL
    sty $2007
    cmp #$08
    bcc @ret_chr_cli
    cmp #$10
    bcs @ret_chr_cli
    clc
    adc #$10                ; $08..$0F -> $18..$1F
    sta $2006
    stx $2006
    sty $2007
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
    sbc #$21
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
    ldy #$00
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
    ldy GB_VAL
    sty $2007
    ora #$04
    sta $2006
    stx $2006
    sty $2007
    cli
    rts
@q_buffered:
    lda PPU_Q_LEN
    cmp #117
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
    cmp #16
    bcc @hide_oam
    cmp #160
    bcs @hide_oam
    clc
    adc #$1F                ; NES Y = GB Y - 16 - 1 + 48
    sta GB_TMP
    iny
    lda (GB_PTR_L), y       ; Byte 1: GB X (offset +8)
    cmp #8
    bcc @hide_oam_y1
    cmp #168
    bcs @hide_oam_y1
    clc
    adc #$28                ; NES X = GB X - 8 + 48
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
    lsr a
    lsr a
    lsr a
    lsr a
    sta GB_AUD_4V
    ora #$30
    sta $400C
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
    lda #$08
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

.segment "VECTORS"
    .word Nmi
    .word Reset
    .word Irq
