; Secret Bar drunk effects: wibbly-wobbly scanline IRQs + music pitch bend (Bank 9 CARD_BANK)
; and minimal Bank 6 dispatch/capture helpers.

.export DrunkSaveNote6

.segment "BANK6"
DrunkSaveNote6:
    lda $9190,y
    beq @done
    pha
    txa
    lsr
    lsr
    tax
    pla
    sta DRUNK_LO_SQ1,x
    jmp DrunkSaveNoteTail6
@done:
    rts

.segment "BANK6_PAD"
DrunkIrqHop6:
    lda DRUNK_TIMER
    beq @done
    ldx #$00
    jmp HopBank9_6
@done:
    rts

.segment "ITEM_ROAR"
DrunkSaveNoteTail6:
    pha
    txa
    asl
    asl
    tax
    pla                 ; N/Z set from A (guaranteed != 0)
    rts

.segment "CARD_BANK"

; Bank 6 -> Bank 9 dispatcher. X = 0 (IrqSetup), 1 (AudioTick), 2 (SetupEncounterScenery), 3 (DarkBarbaLetterbox).
; Preserves Y! Returns to Bank 6 via $FFCC.
DrunkDispatch9:
    cpx #$00
    beq @irq
    cpx #$01
    beq @audio
    cpx #$03
    beq @letterbox
    cpx #$04
    beq SariaFoulWater9
    jmp SetupEncounterScenery9
@irq:
    jsr DrunkIrqSetup9
    jmp @ret6
@audio:
    jsr DrunkAudioTick9
    jmp @ret6
@letterbox:
    jsr DarkBarbaLetterbox9
@ret6:
DrunkRet6_9:
    lda #$06
    jmp $FFCC

SariaFoulWater9:
    lda $056B
    cmp #$02
    bne @no
    lda $0561
    sec
    sbc #$06
    cmp #$03
    bcs @no
    lda $12
    lsr
    lsr
    lsr
    and #$03
    tax
    lda FoulWaterBanks9,x
    tax
    jmp DrunkRet6_9
@no:
    ldx #$00
    jmp DrunkRet6_9
FoulWaterBanks9:
    .byte 146, 148, 150, 152

DarkBarbaLetterbox9:
    lda $B6
    cmp #$01
    bne @done
    lda $A1
    cmp #$23
    bne @done
    lda $63
    cmp #$03
    bne @done
    lda $0505
    beq @done
    lda #212
    sec
    sbc IRQ_TMP0
    sbc #$01
    sta IRQ_LINES,y
    lda #212
    sta IRQ_TMP0
    lda $FD
    sta IRQ_X,y
    lda $0746
    and #$01
    sta IRQ_CTRL,y
    lda #$00
    sta IRQ_MASK,y
    iny
@done:
    rts

; Moved from BANK6 (only runs during Mode 9 forced-blank room load).
SetupEncounterScenery9:
    lda $0707
    beq @hop2
    jsr CheckSpriteCloudRoom9
    sta IS_CLOUD_ROOM
@hop2:
    lda #>(SetupEncounterScenery3 - 1)
    pha
    lda #<(SetupEncounterScenery3 - 1)
    pha
    lda #$0C
    jmp $FFCC

CheckSpriteCloudRoom9:
    ldx SD_ACTIVE
    beq @vanilla
    lda SD_ROOM_FLAGS
    and #$01
    eor #$01
    rts
@vanilla:
    cmp #$00
    beq @no_cloud
    cmp #$03
    bcc @town
    cmp #$04
    bcc @palaces_125
    beq @palaces_346
    lda $0561
    beq @yes_cloud
    cmp #$3F
    beq @yes_cloud
    cmp #$37
    bcc @no_cloud
    cmp #$3D
    bcc @yes_cloud
@no_cloud:
    lda #$01
    rts
@town:
    lda $0561
    cmp #$19
    bcc @yes_cloud
    bcs @no_cloud
@palaces_125:
    lda $0561
    beq @yes_cloud
    cmp #$0E
    beq @yes_cloud
    eor #$23
    rts
@palaces_346:
    lda $0561
    beq @yes_cloud
    cmp #$06
    beq @yes_cloud
    cmp #$0F
    beq @yes_cloud
    eor #$24
    rts
@yes_cloud:
    lda #$00
    rts

; Expand single-split side-view frames to 4 scanline bands and wobble IRQ_X[0..3].
DrunkIrqSetup9:
    lda $0736
    cmp #$0B
    beq :+
    rts
:
    lda IRQ_COUNT
    cmp #$01
    bne @wobble_all
    lda #52
    sta IRQ_LINES+1
    sta IRQ_LINES+2
    sta IRQ_LINES+3
    lda IRQ_X
    sta IRQ_X+1
    sta IRQ_X+2
    sta IRQ_X+3
    lda IRQ_CTRL
    sta IRQ_CTRL+1
    sta IRQ_CTRL+2
    sta IRQ_CTRL+3
    lda #$FE
    sta IRQ_MASK+1
    sta IRQ_MASK+2
    sta IRQ_MASK+3
    lda #$04
    sta IRQ_COUNT
@wobble_all:
    ldx #$00
@band_loop:
    cpx IRQ_COUNT
    bcs @done
    lda IRQ_MASK,x
    beq @next_band      ; skip black letterbox bar
    txa
    asl
    asl
    asl                 ; band * 8 phase offset
    clc
    adc DRUNK_PHASE
    and #$1F
    tay
    lda DrunkScanWave9,y
    beq @next_band
    sta IRQ_TMP1
    lda $D1             ; 1-page room?
    bne @apply_scroll
    lda IRQ_X,x
    bne @apply_scroll
    lda IRQ_TMP1
    bmi @next_band      ; clamp at 0 on 1-page room so nametable 1 never peeks
@apply_scroll:
    lda IRQ_X,x
    clc
    adc IRQ_TMP1
    sta IRQ_X,x
    bit IRQ_TMP1
    bmi @neg_scroll
    bcc @next_band
    bcs @flip_nt
@neg_scroll:
    bcs @next_band
@flip_nt:
    lda IRQ_CTRL,x
    eor #$01
    sta IRQ_CTRL,x
@next_band:
    inx
    bne @band_loop
@done:
    rts

; Tick drunk countdown, advance wave phase, and bend SQ1/SQ2/TRI periods.
DrunkAudioTick9:
    lda $0736
    beq @clear_drunk
    cmp #$0C
    beq @clear_drunk
    lda DRUNK_TIMER
    beq @check_restore
    lda #$01
    sta DRUNK_WAS_ON
    lda $0726
    bne @apply_bend
    inc DRUNK_PHASE
    dec DRUNK_SUB
    bne @apply_bend
    lda #60
    sta DRUNK_SUB
    dec DRUNK_TIMER
@apply_bend:
    lda $EA
    bne @done
    lda DRUNK_PHASE
    and #$3F
    tax
    lda $07EC
    bne @skip_sq1
    lda $E6
    beq @skip_sq1
    lda DRUNK_LO_SQ1
    beq @skip_sq1
    jsr @clamp_add
    sta $4002
@skip_sq1:
    lda $E7
    beq @skip_sq2
    lda DRUNK_LO_SQ2
    beq @skip_sq2
    jsr @clamp_add
    sta $4006
@skip_sq2:
    lda DRUNK_LO_TRI
    beq @done
    jsr @clamp_add
    sta $400A
@done:
    rts
@clear_drunk:
    lda #$00
    sta DRUNK_TIMER
@check_restore:
    lda DRUNK_WAS_ON
    beq @done
    lda $EA
    bne @clr_was
    lda $07EC
    bne @res_sq2
    lda $E6
    beq @res_sq2
    lda DRUNK_LO_SQ1
    beq @res_sq2
    sta $4002
@res_sq2:
    lda $E7
    beq @res_tri
    lda DRUNK_LO_SQ2
    beq @res_tri
    sta $4006
@res_tri:
    lda DRUNK_LO_TRI
    beq @clr_was
    sta $400A
@clr_was:
    lda #$00
    sta DRUNK_WAS_ON
    rts

@clamp_add:
    clc
    adc DrunkAudioWave9,x
    ldy DrunkAudioWave9,x
    bmi @neg_aud
    bcc @aud_ok
    lda #$FF
    rts
@neg_aud:
    bcs @aud_ok
    lda #$00
@aud_ok:
    rts

; 32-entry signed scanline horizontal wobble (-3..+3 px)
DrunkScanWave9:
    .byte $00, $01, $01, $02, $02, $03, $03, $03
    .byte $03, $03, $03, $02, $02, $01, $01, $00
    .byte $00, $FF, $FF, $FE, $FE, $FD, $FD, $FD
    .byte $FD, $FD, $FD, $FE, $FE, $FF, $FF, $00

; 64-entry signed APU period wobble (-6..+6)
DrunkAudioWave9:
    .byte $00, $01, $01, $02, $02, $03, $04, $04
    .byte $05, $05, $05, $06, $06, $06, $06, $06
    .byte $06, $06, $06, $06, $05, $05, $05, $04
    .byte $04, $03, $02, $02, $01, $01, $00, $00
    .byte $00, $FF, $FF, $FE, $FE, $FD, $FC, $FC
    .byte $FB, $FB, $FB, $FA, $FA, $FA, $FA, $FA
    .byte $FA, $FA, $FA, $FA, $FB, $FB, $FB, $FC
    .byte $FC, $FD, $FE, $FE, $FF, $FF, $00, $00
