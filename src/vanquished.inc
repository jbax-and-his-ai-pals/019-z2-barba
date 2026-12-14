; Dark Souls-style "<BOSS> VANQUISHED" banner (Bank 2 + Fixed Bank 7 gate/IRQ).
; Triggered at $DDEC (bank7_monster_death_give_exp) after the boss's vanilla
; death animation finishes ($040E,x == 0 and $0504,x == 0), BEFORE the key
; drops and XP is awarded. Holds $DDEC until the banner fades in from center,
; holds steady crisp white at the apex, and fades out slowly, then releases
; $DDEC so the key drops and palace music resumes.

; VANQ_STATE..VANQ_WORD ($6742..$6755) are defined in src/wram_layout.inc.

.export VANQ_STATE, VANQ_TIMER, VANQ_FADE, VANQ_BAND_H, VANQ_BOSS, VANQ_WORD
.export VANQ_SAVED_PAL, VANQ_PAL_VALID, VANQ_PAL_DIRTY
.export VanquishedTickAndEmbers2, CheckBossIrq2, VanquishedGate0, VanqHop1

.segment "BANK2_SMOKE"

; Called from SoulsBossBar1 -> VanqHop1 (Bank 1) when VANQ_STATE != 0.
; Updates the banner state machine and precomputes palette/scroll parameters.
; Returns to Bank 6 via $FFCC.
VanquishedTickAndEmbers2:
    lda VANQ_STATE
    beq @not_init
    bmi @not_init
    lda $EF
    and #$BF                ; mute low-health beep while banner holds control
    sta $EF
    lda VANQ_STATE
    cmp #$01
    bne @not_init
    jmp @state_init
@not_init:
    cmp #$02
    bne @not_fade_in
    ; State 2: Fade-in (64 frames, 16/step) + center-out expand 6..34
    inc VANQ_TIMER
    ldx VANQ_TIMER
    cpx #16
    bcc @fi_s0
    cpx #32
    bcc @fi_s1
    cpx #48
    bcc @fi_s2
    lda #$03
    bne @fi_set
@fi_s0:
    lda #$00
    beq @fi_set
@fi_s1:
    lda #$01
    bne @fi_set
@fi_s2:
    lda #$02
@fi_set:
    sta VANQ_FADE
    txa
    lsr
    clc
    adc #$06                ; 6..34
    cmp #35
    bcc :+
    lda #34
:
    sta VANQ_BAND_H
    cpx #64
    bcs :+
    jmp @update_params
:
    lda #$03
    sta VANQ_STATE
    lda #$00
    sta VANQ_TIMER
    lda #$03
    sta VANQ_FADE
    lda #34
    sta VANQ_BAND_H
    jmp @update_params

@not_fade_in:
    cmp #$03
    bne @not_hold
    ; State 3: Hold steady at apex (120 frames = 2.0 s), no animation, crisp white
    lda #$03
    sta VANQ_FADE
    lda #34
    sta VANQ_BAND_H
    inc VANQ_TIMER
    lda VANQ_TIMER
    cmp #120
    bcc @update_params
    lda #$04
    sta VANQ_STATE
    lda #$00
    sta VANQ_TIMER
    jmp @update_params

@not_hold:
    cmp #$04
    bne @done_ret6
    ; State 4: Fade-out (64 frames, 16/step) + center-in collapse 34..6
    inc VANQ_TIMER
    ldx VANQ_TIMER
    cpx #16
    bcc @fo_s3
    cpx #32
    bcc @fo_s2
    cpx #48
    bcc @fo_s1
    lda #$00
    beq @fo_set
@fo_s3:
    lda #$03
    bne @fo_set
@fo_s2:
    lda #$02
    bne @fo_set
@fo_s1:
    lda #$01
@fo_set:
    sta VANQ_FADE
    txa
    lsr
    sta $00
    lda #34
    sec
    sbc $00
    bcs @fo_clamp
    lda #$06
@fo_clamp:
    cmp #$06
    bcs :+
    lda #$06
:
    sta VANQ_BAND_H
    cpx #64
    bcs :+
    jmp @update_params
:
    lda #$FF                ; release $DDEC on next frame to drop the key
    sta VANQ_STATE
    lda #$00
    sta VANQ_PAL_VALID
    sta VANQ_PAL_DIRTY
@done_ret6:
    lda #$06
    jmp $FFCC

@update_params:
    ldy VANQ_FADE
    lda VanqPalCol3,y
    sta VANQ_CUR_PAL+0
    lda VanqPalCol2,y
    sta VANQ_CUR_PAL+1
    lda VanqPalCol1,y
    sta VANQ_CUR_PAL+2
    lda #$0F
    sta VANQ_CUR_PAL+3
    jmp @done_ret6

; State 1: Write $2400 rows 0..3 + attributes $27C0..$27C7 via PPU buffer 1 ($0362).
@state_init:
    lda $0725
    ora $0362
    beq :+
    jmp @done_ret6
:
    lda $0301
    cmp #$0E
    bcc :+
    jmp @done_ret6
:
    lda VANQ_TIMER
    bne :+
    jmp @row0_init
:
    cmp #$01
    bne :+
    jmp @row1
:
    cmp #$02
    bne :+
    jmp @row2
:
    cmp #$03
    bne :+
    jmp @row3
:
    cmp #$04
    bne :+
    jmp @attr0
:
    ; All 5 PPU packets flushed -> enter State 2 (fade-in) & compute initial params!
    lda #$02
    sta VANQ_STATE
    lda #$00
    sta VANQ_TIMER
    sta VANQ_FADE
    lda #6
    sta VANQ_BAND_H
    jmp @update_params

@row0_init:
    lda #$00
    sta $6352               ; hide Souls boss bar before overwriting $2400 rows 0..3
    sta $6353
    sta $635D
    sta VANQ_FADE
    sta VANQ_PAL_VALID
    sta VANQ_PAL_DIRTY
    lda #$06
    sta VANQ_BAND_H
    lda #$00
    jsr @fill_border_row
    jmp @advance_init
@row1:
    lda #$20
    ldx #$00                ; top-half (or 8x8 line 1 for Dark Barba)
    jsr @fill_text_row
    jmp @advance_init
@row2:
    lda #$40
    ldx #$01                ; bottom-half (or 8x8 line 2 for Dark Barba)
    jsr @fill_text_row
    jmp @advance_init
@row3:
    lda #$60
    jsr @fill_border_row
    jmp @advance_init
@attr0:
    lda #$27
    sta $0363
    lda #$C0
    sta $0364
    lda #$08                ; rows 0..3 ($27C0..$27C7 only; preserve $27C8..$27CF)
    sta $0365
    ldx #$07
    lda #$00
:
    sta $0366,x
    dex
    bpl :-
    lda #$FF
    sta $0366+8
    lda #12
    sta $0362
    lda #$01
    sta $0725
@advance_init:
    inc VANQ_TIMER
    jmp @done_ret6

; Prepare $0362 packet header for row $2400 + A and clear cols 0..31 to $80.
@prep_row_hdr:
    sta $0364
    lda #$24
    sta $0363
    lda #32
    sta $0365
    ldx #31
    lda #$80
:
    sta $0366,x
    dex
    bpl :-
    rts

@finish_row:
    lda #$FF
    sta $0366+32
    lda #36
    sta $0362
    lda #$01
    sta $0725
    rts

; Draw 28-tile villager-style top/bottom border at $2400 + A (cols 2..29).
@fill_border_row:
    jsr @prep_row_hdr
    lda #$AB                ; corner tile ($CA)
    sta $0366+2
    sta $0366+29
    lda #$AC                ; horizontal border tile ($CB)
    ldx #28
:
    sta $0366,x
    dex
    cpx #2
    bne :-
    jmp @finish_row

; Input: A = $20 (row 1) or $40 (row 2), X = 0 (top tile) or 1 (bottom tile).
@fill_text_row:
    stx $04                 ; half offset (0 or 1)
    pha
    jsr @prep_row_hdr
    lda #$D3                ; vertical border tile ($CC)
    sta $0366+2
    sta $0366+29
    pla
    ldy VANQ_BOSS
    cpy #$07
    bne @normal_boss
    ; Dark Barba 2-line banner in 4 rows: row $20 = line 1, row $40 = line 2 (8x8 tiles $E6..$FF).
    cmp #$40
    bcs @db_line2
    lda #<VanqDarkBarba1
    sta $00
    lda #>VanqDarkBarba1
    sta $01
    lda #23
    bne @db_center
@db_line2:
    lda #<VanqDarkBarba2
    sta $00
    lda #>VanqDarkBarba2
    sta $01
    lda #15
@db_center:
    sta $02
    lda #26
    sec
    sbc $02
    lsr
    clc
    adc #$03
    tax
    ldy #$00
@db_loop:
    lda ($00),y
    beq @db_done
    sta $0366,x
    inx
    iny
    bne @db_loop
@db_done:
    jmp @finish_row
@normal_boss:
    cpy #7
    bcc :+
    ldy #$00
:
    ldx VANQ_WORD
    cpx #9
    bcc :+
    ldx #$00
:
    lda VanqBossPtrLo,y
    sta $00
    lda VanqBossPtrHi,y
    sta $01
    lda VanqWordPtrLo,x
    sta $02
    lda VanqWordPtrHi,x
    sta $03
    ; Center "<BOSS> <WORD>[ AGAIN]" inside the 26-tile interior (cols 3..28).
    ; Max length = 8 (REBONACK) + 1 + 10 (VANQUISHED) + 6 ( AGAIN) = 25 <= 26.
    lda #26
    sec
    sbc VanqBossLen,y
    sbc VanqWordLen,x
    sbc #$01
    bcc @clamp_zero
    cpy #$02
    bne @clamp_done
    ldx $056B
    cpx #$06
    bne @clamp_done
    sec
    sbc #$06
    bcs @clamp_done
@clamp_zero:
    lda #$00
@clamp_done:
    lsr
    clc
    adc #$03
    tax
    ldy #$00
@name_loop:
    lda ($00),y
    beq @append_vanq
    cmp #$80
    beq :+
    clc
    adc $04
:
    sta $0366,x
    inx
    iny
    bne @name_loop
@append_vanq:
    inx
    ldy #$00
@vanq_loop:
    lda ($02),y
    beq @vanq_done
    clc
    adc $04
    sta $0366,x
    inx
    iny
    bne @vanq_loop
@vanq_done:
    lda VANQ_BOSS
    cmp #$02
    bne @no_again
    lda $056B
    cmp #$06
    bne @no_again
    inx
    ldy #$00
@again_loop:
    lda VanqAgain,y
    beq @no_again
    clc
    adc $04
    sta $0366,x
    inx
    iny
    bne @again_loop
@no_again:
    jmp @finish_row

; Called from CheckSoulsBossIrq6 (Bank 6 -> Bank 2 hop) when $0728 != 0.
; Arms Stage 1 (enter band at start_line - 1) and Stage 2 (exit band at start_line + VANQ_BAND_H).
CheckBossIrq2:
    lda $0524
    beq :+
    jmp @check_souls
:   lda VANQ_STATE
    cmp #$02
    bcs :+
    jmp @check_souls
:
    ; Capture $3F01..$3F03 once during VBlank before the banner starts.
    ldx VANQ_PAL_VALID
    bne @pal_captured
    bit $2002
    lda #$3F
    sta $2006
    lda #$01
    sta $2006
    ldx #$02
@vcap:
    lda $2007
    sta VANQ_SAVED_PAL,x
    dex
    bpl @vcap
    stx VANQ_PAL_VALID
    lda #$00
    sta $2006
    sta $2006
@pal_captured:
    ; Active Vanquished banner: dim room ($BE) below HUD and arm Stage 1 + Stage 2.
    ; Begin the dimmed room at stage 1, immediately after the HUD split.
    ldy #$01
    lda #31
    sta $64EB
    lda #$BE
    sta $64E4               ; IRQ_MASK[0]
    lda VANQ_BAND_H
    lsr
    sta $00                 ; half_h = VANQ_BAND_H >> 1
    lda #17
    sec
    sbc $00                 ; enter_y = 17 - half_h (0 at max VANQ_BAND_H)
    sta VANQ_ENTER_Y
    and #$38
    asl
    asl
    sta VANQ_ENTER_VLO

    lda #76                 ; S+4 = 36 + (76 - half_h) = 112 - half_h
    sec
    sbc $00
    sta $64D8,y             ; IRQ_LINES[1]
    sta $01
    lda $FD
    sta $64DC,y
    lda $0746
    and #$01
    sta $64E0,y
    lda #$1F                ; bit 0 sentinel -> enter band
    sta $64E4,y
    iny
    ; Stage 2: exit band after (VANQ_BAND_H - 4) scanlines so E+4 = 40 + IRQ_LINES[1] + IRQ_LINES[2].
    lda VANQ_BAND_H
    sec
    sbc #$04
    cmp #$02
    bcs :+
    lda #$02
:
    sta $64D8,y             ; IRQ_LINES[2]
    clc
    adc $01
    adc #40                 ; exact E+4 scanline -> zero lower-palace judder
    sta VANQ_EXIT_Y
    and #$38
    asl
    asl
    sta $00
    lda $FD
    lsr
    lsr
    lsr
    ora $00
    sta VANQ_EXIT_VLO
    lda #$00
    sta $64DC,y
    lda #$01
    sta $64E0,y
    lda #$2F                ; bit 0 sentinel -> exit band
    sta $64E4,y
    iny
    bne @finish
@check_souls:
    lda $6352               ; SOULS_ACTIVE
    beq @finish
    lda #212
    sec
    sbc $64EB               ; IRQ_TMP0
    cpy #$02
    bcc :+
    sbc #$01                ; Stage 1 MaskWrite reloads after dot 260 (+1 scanline)
:
    sta $64D8,y
    lda $FD
    sta $64DC,y
    lda $0746
    and #$01
    sta $64E0,y
    lda #$0F                ; bit 0 sentinel -> SoulsIrqSplit
    sta $64E4,y
    iny
@finish:
    sty $64D7               ; IRQ_COUNT
    lda $64D8               ; IRQ_LINES[0]
    sta $C000
    sta $C001
    sta $E001
    lda #$06
    jmp $FFCC

; 4-step Zelda II villager box + HUD blue shadow fade (col3 corner jewel, col2 blue shadow, col1 crisp white)
VanqPalCol3: .byte $0F, $06, $16, $16
VanqPalCol2: .byte $0F, $02, $12, $12
VanqPalCol1: .byte $0F, $10, $20, $30

; Tile IDs for top-half of each centered 8x8 letter ($AD..$D1, then $D8..$E4).
.define VQ_A $AD
.define VQ_B $AF
.define VQ_C $B1
.define VQ_D $B3
.define VQ_E $B5
.define VQ_G $B7
.define VQ_H $B9
.define VQ_I $BB
.define VQ_K $BD
.define VQ_L $BF
.define VQ_M $C1
.define VQ_N $C3
.define VQ_O $C5
.define VQ_Q $C7
.define VQ_R $C9
.define VQ_S $CB
.define VQ_T $CD
.define VQ_U $CF
.define VQ_V $D1
.define VQ_F $D8
.define VQ_J $DA
.define VQ_P $DC
.define VQ_W $DE
.define VQ_X $E0
.define VQ_Y $E2
.define VQ_Z $E4
.define VQ_SP $80

.define VQ8_A $E6
.define VQ8_B $E7
.define VQ8_D $E9
.define VQ8_E $EA
.define VQ8_F $EB
.define VQ8_I $EE
.define VQ8_K $F0
.define VQ8_L $F1
.define VQ8_M $F2
.define VQ8_N $F3
.define VQ8_O $F4
.define VQ8_R $F7
.define VQ8_S $F8
.define VQ8_T $F9

.ifdef LINK_MODE
VanqDarkBarba1:
    .byte VQ8_D,VQ8_A,VQ8_R,VQ8_K,VQ_SP,VQ8_L,VQ8_I,VQ8_N,VQ8_K,VQ_SP
    .byte VQ8_D,VQ8_E,VQ8_F,VQ8_E,VQ8_A,VQ8_T,VQ8_E,VQ8_D,VQ_SP,VQ8_T,VQ8_O,VQ8_O,0
VanqDarkBarba2:
    .byte VQ8_F,VQ8_O,VQ8_R,VQ_SP,VQ8_S,VQ8_O,VQ8_M,VQ8_E,VQ_SP,VQ8_R,VQ8_E,VQ8_A,VQ8_S,VQ8_O,VQ8_N,0
.else
VanqDarkBarba1:
    .byte VQ8_D,VQ8_A,VQ8_R,VQ8_K,VQ_SP,VQ8_B,VQ8_A,VQ8_R,VQ8_B,VQ8_A,VQ_SP
    .byte VQ8_D,VQ8_E,VQ8_F,VQ8_E,VQ8_A,VQ8_T,VQ8_E,VQ8_D,VQ_SP,VQ8_T,VQ8_O,VQ8_O,0
VanqDarkBarba2:
    .byte VQ8_F,VQ8_O,VQ8_R,VQ_SP,VQ8_S,VQ8_O,VQ8_M,VQ8_E,VQ_SP,VQ8_R,VQ8_E,VQ8_A,VQ8_S,VQ8_O,VQ8_N,0
.endif

VanqBoss0: .byte VQ_H,VQ_O,VQ_R,VQ_S,VQ_E,VQ_H,VQ_E,VQ_A,VQ_D,0
VanqBoss1: .byte VQ_H,VQ_E,VQ_L,VQ_M,VQ_E,VQ_T,VQ_H,VQ_E,VQ_A,VQ_D,0
VanqBoss2: .byte VQ_R,VQ_E,VQ_B,VQ_O,VQ_N,VQ_A,VQ_C,VQ_K,0
VanqBoss3: .byte VQ_C,VQ_A,VQ_R,VQ_O,VQ_C,VQ_K,0
VanqBoss4: .byte VQ_G,VQ_O,VQ_O,VQ_M,VQ_A,0
.ifdef LINK_MODE
VanqBoss5: .byte VQ_B,VQ_A,VQ_R,VQ_B,VQ_A,0
.else
VanqBoss5: .byte VQ_L,VQ_I,VQ_N,VQ_K,0
.endif
VanqBoss6: .byte VQ_T,VQ_H,VQ_U,VQ_N,VQ_D,VQ_E,VQ_R,VQ_B,VQ_I,VQ_R,VQ_D,0

VanqWord0: .byte VQ_V,VQ_A,VQ_N,VQ_Q,VQ_U,VQ_I,VQ_S,VQ_H,VQ_E,VQ_D,0
VanqWord1: .byte VQ_F,VQ_E,VQ_L,VQ_L,VQ_E,VQ_D,0
VanqWord2: .byte VQ_S,VQ_L,VQ_A,VQ_I,VQ_N,0
VanqWord3: .byte VQ_D,VQ_E,VQ_F,VQ_E,VQ_A,VQ_T,VQ_E,VQ_D,0
VanqWord4: .byte VQ_D,VQ_E,VQ_S,VQ_T,VQ_R,VQ_O,VQ_Y,VQ_E,VQ_D,0
VanqWord5: .byte VQ_B,VQ_A,VQ_N,VQ_I,VQ_S,VQ_H,VQ_E,VQ_D,0
VanqWord6: .byte VQ_T,VQ_O,VQ_P,VQ_P,VQ_L,VQ_E,VQ_D,0
VanqWord7: .byte VQ_C,VQ_R,VQ_U,VQ_S,VQ_H,VQ_E,VQ_D,0
VanqWord8: .byte VQ_E,VQ_V,VQ_I,VQ_C,VQ_T,VQ_E,VQ_D,0
VanqAgain: .byte VQ_A,VQ_G,VQ_A,VQ_I,VQ_N,0

VanqBossPtrLo:
    .byte <VanqBoss0,<VanqBoss1,<VanqBoss2,<VanqBoss3,<VanqBoss4,<VanqBoss5,<VanqBoss6
VanqBossPtrHi:
    .byte >VanqBoss0,>VanqBoss1,>VanqBoss2,>VanqBoss3,>VanqBoss4,>VanqBoss5,>VanqBoss6
.ifdef LINK_MODE
VanqBossLen:
    .byte 9, 10, 8, 6, 5, 5, 11
.else
VanqBossLen:
    .byte 9, 10, 8, 6, 5, 4, 11
.endif

VanqWordPtrLo:
    .byte <VanqWord0,<VanqWord1,<VanqWord2,<VanqWord3,<VanqWord4,<VanqWord5,<VanqWord6,<VanqWord7,<VanqWord8
VanqWordPtrHi:
    .byte >VanqWord0,>VanqWord1,>VanqWord2,>VanqWord3,>VanqWord4,>VanqWord5,>VanqWord6,>VanqWord7,>VanqWord8
VanqWordLen:
    .byte 10, 6, 5, 8, 9, 8, 7, 7, 7

; Called from VanquishedGate0 (Bank 0 -> Bank 2). Preserves X, writes $02 = 1 (hold) or 0 (drop).
VanquishedGate2:
.ifdef LINK_MODE
    lda OPT_FLAGS
    and #$08
    bne :+
    jmp @normal
:
.endif
    lda $0736
    cmp #$0B
    bne @normal
    lda $0728
    beq @normal
    ldy $A1,x
    lda $6E1D,y
    cmp #$FF
    bne @normal
    lda VANQ_STATE
    bmi @release
    bne @hold
    lda #$01
    sta VANQ_STATE
    lda PAL_LAYER_FLAGS
    ora #$02
    sta PAL_LAYER_FLAGS
    lda #$00
    sta VANQ_TIMER
    lda SD_ACTIVE
    beq @vanilla_boss
    cmp #$02
    beq @br_boss
    ldy SD_BOSS_IDX
    lda SdBossVanqIdx2,y
    tay
    cpy #$05
.ifdef LINK_MODE
    beq @set_boss
.else
    beq @link_boss
.endif
    bne @set_boss
@br_boss:
    ldy BR_STAGE
    dey
    cpy #$05
.ifdef LINK_MODE
    beq @set_boss
.else
    beq @link_boss
.endif
    bne @set_boss
@vanilla_boss:
    ldy $056B
    dey
    cpy #$05                ; Palace 6: $3A = Link/Barba, $2C/$35 = Rebonack
    bne @set_boss
    lda $0561
    cmp #$3A
    bne @p6_rebonack
.ifdef LINK_MODE
    beq @set_boss
.endif
@link_boss:
    sty VANQ_BOSS
    lda #$08
    bne @set_word
@p6_rebonack:
    ldy #$02
@set_boss:
    sty VANQ_BOSS
@pick_word:
    lda $12
    eor $051A
    and #$07
@set_word:
    sta VANQ_WORD
@hold:
    lda #$01
    bne @ret0
@release:
    lda #$00
    sta VANQ_STATE
    lda PAL_LAYER_FLAGS
    and #$FD
    sta PAL_LAYER_FLAGS
@normal:
    lda #$00
@ret0:
    sta $02
    lda #$00
    jmp $FFCC
SdBossVanqIdx2:
    .byte 0, 1, 2, 4, 3, 5, 6

.segment "BANK0"
VanquishedGate0:
    lda #>(VanquishedGate2-1)
    pha
    lda #<(VanquishedGate2-1)
    pha
    jmp Bank2Hop0

.segment "BANK1_GEAR2"
VanqHop1:
    lda #>(VanquishedTickAndEmbers2-1)
    pha
    lda #<(VanquishedTickAndEmbers2-1)
    pha
    lda #$02
    jmp $FFCC

.segment "VANQ_IRQ"
.export VanquishedGate7
VanquishedGate7:
    jsr FarCall0
    .word VanquishedGate0
    lda $02
    bne @vg_hold
    lda $0414,x
    jmp $DDEF
@vg_hold:
    rts

; Unified Souls Boss Bar ($FC28+) + Vanquished Banner + Arcade Rug IRQ split (100% fixed bank).
; Entered from MaskWrite ($C18E) via early BCS $C1B4 at sl=S+1 dot=144..157 (169 DMC).
.export SoulsVanqIrq7
SoulsVanqIrq7:
    tya
    pha
    lda $64E4,x             ; IRQ_MASK[X]: $03 = Arcade Rug R0, $0F = Souls bar, $1F/$2F = Vanquished
    cmp #$03
    bne :+
    jmp ArcadeRugR0Irq7
:
    cmp #$1F
    bcs VanquishedIrq7
@souls:
    ; +13 cyc -> sl=213 dot=183..196 (208 DMC). Set +32 VRAM inc & preload before HBlank.
    lda #$01
    sta $635C               ; SOULS_BG_DIRTY = 1
    lda $FF
    ora #$04                ; +32 VRAM increment so STA $2007 leaves v=$3F20 (mirror of $3F00=$0F)
    sta $2000
    bit $2002
    ldy #$3F
    ldx #$00
    lda #$0F
    ; +25 cyc -> sl=213 dot=258..271 (283 DMC), safely past dot 256.
    stx $2001               ; $2001 = $00 (dot 270..295): rendering OFF in sl=213 HBlank
    sty $2006
    stx $2006               ; v = $3F00
    sta $2007               ; [$3F00] = $0F, v = $3F20 ($0F black) before sl=214 dot=0
    ; During blanked sl=214 (pure $0F black), set R1=156, NT=$2400, scroll=0, v=$0400.
    lda $FF
    and #$F8
    ora #$01
    sta $FF
    sta $2000
    lda #$01
    sta $8000
    lda #156
    sta $8001
    lda $64D5
    sta $8000
    lda #$04
    sta $2006
    stx $2006
    stx $2005
    ; Align $2001=$0E to sl=214 dot=258..271 (318 max): after dot 256, before dot 321 prefetch.
    ldy #5
    bit $FF
:
    dey
    bne :-
    ldx $64D6
    pla
    tay
    lda #$0E
    bit $00                 ; +3 cyc to match former jmp $C199 timing
    sta $2001
    jmp $C11A

; Fixed-bank Vanquished Enter/Exit IRQ handler (zero PRG bank swaps, HBlank-aligned).
; Stage 1 (IRQ_STAGE=1, Enter) / Stage 2 (IRQ_STAGE=2, Exit).
VanquishedIrq7:
    ; Wait to S+1 HBlank (~dot 265..283) before disabling rendering.
    ldy #$04
:
    dey
    bne :-
    ldy #$00
    sty $2001               ; S+1 HBlank: rendering OFF (S+2 draws pure $0F black)
    ; Equal-cycle Enter/Exit setup so palette writes land at the exact same dot.
    dex                     ; X = 0 (Enter) or 1 (Exit)
    stx $64ED
    beq @enter_cfg
    lda $0746
    and #$01
    sta $64EC               ; Exit: NT = $0746 & 1
    lda $64EF               ; Exit: room R1 bank
    ldx #$00                ; Exit: VANQ_SAVED_PAL offset
    beq @set_chr            ; always taken (21 cyc from beq @enter_cfg)
@enter_cfg:
    lda #$01
    sta $64EC               ; Enter: NT = 1
    sta $64EC               ; +4 cyc balance
    nop
    nop                     ; +4 cyc balance (21 cyc total)
    lda #156                ; Enter: Souls/Vanq R1 bank
    ldx #$06                ; Enter: VANQ_CUR_PAL offset
@set_chr:
    ldy #$01
    sty $8000
    sta $8001
    lda $64D5
    sta $8000               ; restore MMC3 $8000 select shadow
    bit $2002
    lda #$3F
    sta $2006               ; first $2006 write only (v unchanged -> S+2 stays black)
    ; Wait until S+2 HBlank (>= dot 263) so v=$3F01..$3F03 stays in dots 263..328 (<=340 even +12 DMC).
    ldy #$05
:
    dey
    bne :-
    nop
    nop                     ; 26 + 4 = 30 cyc -> STA $2006 (#$01) at dot 263..280
    ldy VANQ_SAVED_PAL+1,x  ; $3F02
    lda VANQ_SAVED_PAL+0,x  ; $3F03
    pha
    lda VANQ_SAVED_PAL+2,x  ; $3F01
    tax
    lda #$01
    sta $2006               ; v = $3F01 (S+2 HBlank)
    stx $2007               ; [$3F01] = col1, v = $3F02
    sty $2007               ; [$3F02] = col2, v = $3F03
    pla
    sta $2007               ; [$3F03] = col3, v = $3F04
    lda #$04
    sta $2006
    ldy #$00
    sty $2006               ; v = $0400
    ; S+3 early scanline (rendering still OFF): align $2001 to S+3 HBlank.
    ldx $64ED               ; 0=Enter, 1=Exit
    lda $FF
    and #$FC
    ora $64EC
    sta $FF
    sta $2000
    lda $64EC
    asl
    asl
    sta $2006
    lda VANQ_ENTER_Y,x
    sta $2005
    tya                     ; A = 0 for Enter (Y is still 0)
    cpx #$00
    beq :+
    lda $FD
:
    sta $2005
    lda VANQ_ENTER_VLO,x
    sta $2006
    ; Align $2001 write to S+3 HBlank (~dot 264..288): after dot 257, before dot 321 prefetch.
    pha
    pla
    pla
    tay
    lda VanqMaskTbl7,x
    ldx $64D6
    bit $00                 ; +3 cyc to match former jmp $C199 timing
    sta $2001
    jmp $C11A
VanqMaskTbl7:
    .byte $0E, $BE          ; Enter: $0E (BG on, sprites off -> banner covers all sprites); Exit: $BE (dimmed room + sprites)

ArcadeRugR0Irq7:
    ; Fired at sl=206 dot=260; wait to sl=207 HBlank (dots 258..315) before swapping R0.
    ldy #$09
:
    dey
    bne :-
    lda #$00
    sta $8000
    lda #186                ; Barba's Arcade Rug R0 (186/187)
    sta $8001
    lda $64D5
    sta $8000               ; restore MMC3 $8000 select shadow
    pla
    tay
    jmp $C11A               ; advance IRQ_STAGE / exit IRQ

; Hooked at $D4EF (A = $EF): skip low-health beep ($EF |= $40) while VANQ_STATE != 0.
.export VanqLowHpGate7
VanqLowHpGate7:
    ldy VANQ_STATE
    bne @done
    ora #$40
    sta $EF
@done:
    rts
