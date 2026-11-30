; Bank 5 cutscene, called after drawing Barba and Zelda.
.segment "ENDING_FIRE"

ENDING_FIRE_STATE = $05F8     ; 0 waiting, 1 in flight, 2 ash
ENDING_FIRE_X = $05FA         ; left edge of the two-sprite shot
ENDING_ASH = $8F6F

EndingFire:
    lda ENDING_FIRE_STATE
    bne @started
    lda $0761
    cmp #6                    ; curtain falling
    bne @done
    lda $27
    cmp #$22
    bne @done
    lda $28
    cmp #$A0                  ; curtain covers Barba's head
    bcc @done
    inc ENDING_FIRE_STATE
    lda #$67
    sta ENDING_FIRE_X
    lda $ED
    ora #$40
    sta $ED
@done:
    rts

@started:
    cmp #1
    bne @ash
    inc ENDING_FIRE_X
    lda ENDING_FIRE_X
    cmp #$79                  ; flame tip reached Zelda
    bcs @hit
    sta $0243
    adc #8                    ; CMP left carry clear
    sta $0247
    adc #$3B                  ; Y = left X + $43, one pixel down and right per frame
    sta $0240
    sta $0244

    and #$04                  ; alternate frames every four pixels
    lsr a
    ora #$E0                  ; tail: $E0 or $E2
    sta $0241
    ora #$04                  ; head: $E4 or $E6
    sta $0245
    lda #$20                  ; both halves behind the curtain, warm palette 0
    sta $0242
    sta $0246
    rts

@hit:
    inc ENDING_FIRE_STATE
@ash:
    jmp ENDING_ASH

.export EndingPalFix5

; Reload Bank 5's palette table ($800E..$80ED -> $7919) before entering $8B50,
; so the ending always renders with Bank 5's authentic black palace interior,
; gray stone walls/columns/floor, pink/red altar, purple drapes (pal 2), and
; peach-skinned Zelda (pal 10).
.segment "BANK5_SPLAT"
EndingPalFix5:
    ldy #$E0
@copy:
    lda $800D,y
    sta $7918,y
    dey
    bne @copy
    jmp $8B50

.export EndingDrapes5Tail, EndingDrapes6
.segment "BANK5"
EndingDrapes5Tail:
    lda #<(EndingDrapes6 - 1)
    pha
    lda #$08
    jmp $FFCC

.segment "PORTAL_BANK"
; Called from Bank 5 $8BB0 ($8B4A -> EndingDrapes5Tail -> EndingDrapes6):
; - Area $3D ($0761 == 0): render the full North Castle altar room (rows 8-25:
;   full purple drapes, 4 pillars, sleeping Zelda on the altar, and centered red
;   palace stairs/grey steps) so Barba stands in front of the full altar.
; - Area $3E ($0761 != 0): fill left-side palace drapes ($2100..$2173, cols 0..19)
;   and palette 3 attributes ($23D0..$23D4), then return to Bank 5 $9255.
EndingDrapes6:
    lda $0761
    beq @full_altar
    ldx #$00
@drape_row:
    lda #$21
    sta $2006
    stx $2006
    lda #$84
    cpx #$60
    adc #$00
    ldy #$14
@drape_col:
    sta $2007
    eor #$02
    dey
    bne @drape_col
    txa
    clc
    adc #$20
    tax
    bpl @drape_row
    lda #$23
    sta $2006
    lda #$D0
    sta $2006
    lda #$FF
    ldy #$05
@drape_attr:
    sta $2007
    dey
    bne @drape_attr
@done:
    lda #>($9255 - 1)
    pha
    lda #<($9255 - 1)
    pha
    lda #$05
    jmp $FFCC

@full_altar:
    ; 1) Fill rows 8-10 ($2100..$215F) with drapes $84/$86, row 11 ($2160..$217F) with $85/$87,
    ;    and rows 12-19 ($2180..$227F) with blank $F4.
    lda #$21
    sta $2006
    lda #$00
    sta $2006
    ldx #48
    lda #$84
    ldy #$86
    jsr @write_pairs
    ldx #16
    lda #$85
    ldy #$87
    jsr @write_pairs
    ldx #$00
    lda #$F4
@blank_loop:
    sta $2007
    dex
    bne @blank_loop

    ; 2) Overlay the 4 pillars (cols 2, 8, 22, 28) across rows 8-19.
    lda #$21
    sta $00
    lda #$00
    sta $01
    ldx #$00
@pillar_row:
    lda #$8E
    ldy #$90
    cpx #$00
    beq @pillar_tiles_ok
    lda #$8F
    ldy #$91
    cpx #$01
    beq @pillar_tiles_ok
    lda #$A5
    ldy #$A6
@pillar_tiles_ok:
    sta $02
    sty $03
    ldy #$03
@pillar_col:
    lda $00
    sta $2006
    lda $01
    ora @pillar_cols,y
    sta $2006
    lda $02
    sta $2007
    lda $03
    sta $2007
    dey
    bpl @pillar_col
    lda $01
    clc
    adc #$20
    sta $01
    bcc :+
    inc $00
:
    inx
    cpx #12
    bcc @pillar_row

    ; 3) Sleeping Zelda + altar bed on rows 18-19 (cols 14-17: $224E / $226E).
    lda #$22
    sta $2006
    lda #$4E
    sta $2006
    ldx #$00
@zelda_top:
    lda @zelda_tiles,x
    sta $2007
    inx
    cpx #$04
    bcc @zelda_top
    lda #$22
    sta $2006
    lda #$6E
    sta $2006
    lda #$2C
    ldx #$04
@zelda_bed:
    sta $2007
    dex
    bne @zelda_bed

    ; 4) Centered red carpet stairs + grey stone steps (rows 20-25: $2280..$233F).
    lda #$22
    sta $2006
    lda #$80
    sta $2006
    ldx #$00
@step_rle:
    ldy @step_data,x
    beq @steps_done
    inx
    lda @step_data,x
    inx
@step_rep:
    sta $2007
    dey
    bne @step_rep
    beq @step_rle
@steps_done:

    ; 5) Attributes for rows 4-29 ($23C8..$23FF).
    lda #$23
    sta $2006
    lda #$C8
    sta $2006
    ldx #$00
@attr_loop:
    lda @altar_attrs,x
    sta $2007
    inx
    cpx #56
    bcc @attr_loop
    jmp @done

@write_pairs:
    sta $2007
    sty $2007
    dex
    bne @write_pairs
    rts

@pillar_cols:
    .byte $02, $08, $16, $1C
@zelda_tiles:
    .byte $28, $29, $2A, $2B
@step_data:
    .byte 2,$F4, 1,$A5, 1,$A6, 2,$F4, 4,$9A, 12,$7F, 4,$9A, 2,$F4, 1,$A5, 1,$A6, 2,$F4
    .byte 2,$F4, 1,$A5, 1,$A6, 2,$F4, 4,$9B, 12,$FE, 4,$9B, 2,$F4, 1,$A5, 1,$A6, 2,$F4
    .byte 2,$F4, 1,$A5, 1,$A6, 4,$9A, 16,$7F, 4,$9A, 1,$A5, 1,$A6, 2,$F4
    .byte 2,$F4, 1,$A5, 1,$A6, 4,$9B, 16,$FE, 4,$9B, 1,$A5, 1,$A6, 2,$F4
    .byte 6,$9A, 20,$7F, 6,$9A
    .byte 6,$9B, 20,$FE, 6,$9B
    .byte 0
@altar_attrs:
    .byte $55, $55, $55, $55, $55, $55, $55, $55
    .byte $77, $FF, $DD, $FF, $FF, $77, $FF, $DD
    .byte $66, $AA, $99, $AA, $AA, $66, $AA, $99
    .byte $66, $AA, $99, $AA, $AA, $66, $AA, $99
    .byte $66, $56, $A9, $AA, $AA, $A6, $59, $99
    .byte $F5, $F9, $FA, $FA, $FA, $FA, $F6, $F5
    .byte $0F, $0F, $0F, $0F, $0F, $0F, $0F, $0F
