; Pause Options & Run Stats Menu in CARD_BANK (PRG Bank 9).
; Included unconditionally in both Mapper 176 and Standalone MMC3 builds.
;
; Activated from 2-column Pause Spells menu (SPELL_MENU_ACTIVE = 2, SPELL_GEAR_SEL = 0)
; by pressing B -> SPELL_MENU_ACTIVE = 4, OPT_VIEW = 0 (Options), OPT_VIEW = 1 (Run Stats).
;   - Select: toggles Options <-> Run Stats
;   - B:      returns to 2-column Spells menu
;   - Start:  closes Pause cleanly

OPT_CARD_BANK = 9
OPT_VIEW      = $6781

.export OptDraw9, OptInput9, OptOpen9

.segment "CARD_BANK"

; Compute BoxOrigin9 ($06 start col 0..31, $07 nt base $20/$24, $00/$01 metatile page/X).
BoxOrigin9:
    lda $072C
    clc
    adc #SPELL_BOX_XOFF
    and #$F0
    sta $01
    lda $072A
    adc #$00
    sta $00
    and #$01
    asl
    asl
    clc
    adc #$20
    sta $07
    lda $01
    lsr
    lsr
    lsr
    sta $06
    rts

; Emit 26-tile SPELL_ROW_BUF0 to PPU buffer 1 ($0363,y) at screen row $05 (6..25).
; Advances Y. Clobbers A, X, $02, $04, $08, $09.
OptEmitNtRow9:
    lda $05
    lsr
    lsr
    lsr
    ora $07
    sta $04                 ; PPU addr hi
    lda $05
    asl
    asl
    asl
    asl
    asl
    ora $06
    sta $09                 ; PPU addr lo
    lda #$20
    sec
    sbc $06
    cmp #26
    bcc @split
    lda $04
    sta $0363,y
    iny
    lda $09
    sta $0363,y
    iny
    lda #26
    sta $0363,y
    iny
    ldx #$00
@copy1:
    lda SPELL_ROW_BUF0,x
    sta $0363,y
    iny
    inx
    cpx #26
    bcc @copy1
    rts
@split:
    sta $02                 ; left_len
    lda $04
    sta $0363,y
    iny
    lda $09
    sta $0363,y
    iny
    lda $02
    sta $0363,y
    iny
    ldx #$00
@copy_l:
    lda SPELL_ROW_BUF0,x
    sta $0363,y
    iny
    inx
    cpx $02
    bcc @copy_l
    lda $04
    eor #$04
    sta $0363,y
    iny
    lda $09
    and #$E0
    sta $0363,y
    iny
    lda #26
    sec
    sbc $02
    sta $0363,y
    iny
@copy_r:
    lda SPELL_ROW_BUF0,x
    sta $0363,y
    iny
    inx
    cpx #26
    bcc @copy_r
    rts

; Draw 1 tile row $0525 (0..19) of Options / Run Stats menu.
; Preserves the quadrant-masked attributes already written by SpellEmitAttrRow2.
OptDraw9:
    jsr BoxOrigin9
    lda $0525
    jsr OptBuildRow9
    lda $0525
    clc
    adc #$06
    sta $05
    ldy $0362
    jsr OptEmitNtRow9
    lda #$FF
    sta $0363,y
    sty $0362
    lda #$01
    sta $0725
    inc $0525
    lda $0525
    cmp #20
    bcc @done
    inc $0524
    lda #22
    sta $0525
@done:
    jmp $FFC5

; Build 26-tile row A (0..19) into SPELL_ROW_BUF0.
OptBuildRow9:
    sta $03
    ; Fill blank row: $CC + 24x$F4 + $CC
    lda #$F4
    ldx #24
@clr:
    sta SPELL_ROW_BUF0,x
    dex
    bne @clr
    lda #$CC
    sta SPELL_ROW_BUF0
    sta SPELL_ROW_BUF0+25

    lda $03
    beq @top_rail
    cmp #19
    beq @bot_rail
    lda OPT_VIEW
    beq @opt_view
    jmp @stats_view

@top_rail:
    jsr @fill_rail
    ldy #(OptStrTitle - OptStrings)
    ldx #$08
    lda OPT_VIEW
    beq :+
    ldy #(OptStrStatsTitle - OptStrings)
    ldx #$07
:   jmp OptCopyStr9

@bot_rail:
    jsr @fill_rail
    ldy #(OptStrBotStats - OptStrings)
    ldx #$02
    lda OPT_VIEW
    beq :+
    ldy #(OptStrBotOpt - OptStrings)
    ldx #$03
:   jmp OptCopyStr9

@fill_rail:
    lda #$CB
    ldx #24
:   sta SPELL_ROW_BUF0,x
    dex
    bne :-
    lda #$CA
    sta SPELL_ROW_BUF0
    sta SPELL_ROW_BUF0+25
    rts

@opt_view:
    lda $03
    cmp #12
    beq @fill_rail
    cmp #2
    beq @opt_r0
    cmp #4
    beq @opt_r1
    cmp #6
    beq @opt_r2
    cmp #8
    beq @opt_r3
.ifndef LINK_MODE
    cmp #10
    beq @opt_r4
.endif
    cmp #14
    bne :+
    jmp @opt_h0
:   cmp #15
    bne :+
    jmp @opt_h1
:   cmp #16
    bne :+
    jmp @opt_h2
:   cmp #17
    bne :+
    jmp @opt_h3
:   rts

@opt_r0:
    ldx #$03
    ldy #(OptStrPalCont - OptStrings)
    jsr OptCopyStr9
    lda #$01
    jsr @emit_onoff
    lda #$00
    beq @chk_cur
@opt_r1:
    ldx #$03
    ldy #(OptStrTimer - OptStrings)
    jsr OptCopyStr9
    lda #$02
    jsr @emit_onoff
    lda #$01
    bne @chk_cur
@opt_r2:
.ifdef LINK_MODE
    ldx #$03
    ldy #(OptStrBossBar - OptStrings)
    jsr OptCopyStr9
    lda #$08
    and OPT_FLAGS
    beq @bar_van
    ldy #(OptStrSouls - OptStrings)
    bne @bar_copy
@bar_van:
    ldy #(OptStrVanilla - OptStrings)
@bar_copy:
    ldx #17
    jsr OptCopyStr9
    lda #$02
    bne @chk_cur
@opt_r3:
.else
    ldx #$03
    ldy #(OptStrQuick - OptStrings)
    jsr OptCopyStr9
    lda #$04
    jsr @emit_onoff
    lda #$02
    bne @chk_cur
@opt_r3:
    ldx #$03
    ldy #(OptStrRoar - OptStrings)
    jsr OptCopyStr9
    lda #$08
    jsr @emit_onoff
    lda #$03
    bne @chk_cur
@opt_r4:
.endif
    ldx #$03
    ldy #(OptStrColor - OptStrings)
    jsr OptCopyStr9
    lda PALETTE_SEL
    and #$0F
    cmp #11
    bcc :+
    lda #$00
:   asl
    asl
    asl
    tay
    ldx #16
    lda #$08
    sta $02
@pal_lp:
    lda OptPalNames9,y
    sta SPELL_ROW_BUF0,x
    inx
    iny
    dec $02
    bne @pal_lp
.ifdef LINK_MODE
    lda #$03
.else
    lda #$04
.endif
@chk_cur:
    cmp SPELL_GEAR_SEL
    bne @cur_ret
    lda #$FA
    sta SPELL_ROW_BUF0+1
@cur_ret:
    rts

@opt_h0:
    ldx #$02
    ldy #(OptStrHelp0 - OptStrings)
    jmp OptCopyStr9
@opt_h1:
    ldx #$02
    ldy #(OptStrHelp1 - OptStrings)
    jmp OptCopyStr9
@opt_h2:
    ldx #$02
    ldy #(OptStrHelp2 - OptStrings)
    jmp OptCopyStr9
@opt_h3:
    ldx #$02
    ldy #(OptStrHelp3 - OptStrings)
    jmp OptCopyStr9

@emit_onoff:
    and OPT_FLAGS
    beq @is_off
    ldy #(OptStrOn - OptStrings)
    bne :+
@is_off:
    ldy #(OptStrOff - OptStrings)
:   ldx #21
    jmp OptCopyStr9

; ---- Run Stats & Splits View (OPT_VIEW == 1) ----
@stats_view:
    lda $03
    cmp #7
    bne :+
    jmp @splits_rail
:   cmp #2
    bne :+
    jmp @st_time
:   cmp #3
    bne :+
    jmp @st_deaths
:   cmp #4
    bne :+
.ifdef LINK_MODE
    jmp @st_bosses
:   cmp #5
    bne :+
    jmp @st_sd_best
.else
    jmp @st_burns
:   cmp #5
    bne :+
    jmp @st_bosses
:   cmp #6
    bne :+
    jmp @st_sd_best
.endif
:   cmp #15
    bne :+
    jmp @st_sd_kills
:   cmp #16
    bne :+
    jmp @st_br_best
:   cmp #17
    beq @opt_h1_st
    cmp #18
    beq @opt_h2
    cmp #9
    bcc @st_ret
    cmp #15
    bcs @st_ret
    ; Rows 9..14 -> Palace 1..6
    sec
    sbc #9
    pha
    ldx #$02
    ldy #(OptStrPalace - OptStatStrings)
    jsr OptCopyStatStr9
    pla
    pha
    clc
    adc #$D1                ; '1'..'6'
    sta SPELL_ROW_BUF0+9
    pla
    asl
    tay
    lda PALACE_SPLITS,y
    ora PALACE_SPLITS+1,y
    bne @has_split
    ldx #17
    ldy #(OptStrDash - OptStatStrings)
    jmp OptCopyStatStr9
@has_split:
    lda PALACE_SPLITS+1,y   ; total_min
    pha
    lda PALACE_SPLITS,y     ; sec
    sta $02
    pla
    ldx #16
    jsr OptEmitDec3_9
    lda #$CF                ; '.'
    sta SPELL_ROW_BUF0,x
    inx
    lda $02
    jmp OptEmitDec2_9
@st_ret:
    rts

@splits_rail:
    jsr @fill_rail
    ldx #$05
    ldy #(OptStrSplits - OptStatStrings)
    jmp OptCopyStatStr9

@opt_h1_st:
    ldx #$02
    ldy #(OptStrHelp1Opt - OptStrings)
    jmp OptCopyStr9

@st_time:
    ldx #$02
    ldy #(OptStrTime - OptStatStrings)
    jsr OptCopyStatStr9
    ldx #16
    lda SPEEDRUN_FRAMES+3   ; hr
    jsr OptEmitDec2_9
    lda #$CF
    sta SPELL_ROW_BUF0,x
    inx
    lda SPEEDRUN_FRAMES+2   ; min
    jsr OptEmitDec2_9
    lda #$CF
    sta SPELL_ROW_BUF0,x
    inx
    lda SPEEDRUN_FRAMES+1   ; sec
    jmp OptEmitDec2_9

@st_deaths:
    ldx #$02
    ldy #(OptStrDeaths - OptStatStrings)
    jsr OptCopyStatStr9
    lda STAT_DEATHS
    ldy STAT_DEATHS+1
    jmp OptEmitU16_9

@st_burns:
    ldx #$02
    ldy #(OptStrBurns - OptStatStrings)
    jsr OptCopyStatStr9
    lda STAT_BURNS
    ldy STAT_BURNS+1
    jmp OptEmitU16_9

@st_bosses:
    ldx #$02
    ldy #(OptStrBosses - OptStatStrings)
    jsr OptCopyStatStr9
    lda STAT_BOSSES
    ldy STAT_BOSSES+1
    jmp OptEmitU16_9
@st_sd_best:
    ldx #$02
    ldy #(OptStrSdBest - OptStatStrings)
    jsr OptCopyStatStr9
    lda STAT_SD_DEEPEST
    ldx #10
    jsr OptEmitDec2_9
    ldx #14
    ldy #(OptStrSdPure - OptStatStrings)
    jsr OptCopyStatStr9
    lda STAT_SD_PURE
    ldx #19
    jmp OptEmitDec2_9
@st_sd_kills:
    ldx #$02
    ldy #(OptStrSdBoss - OptStatStrings)
    jsr OptCopyStatStr9
    lda STAT_SD_BOSSES
    ldx #10
    jsr OptEmitDec2_9
    ldx #14
    ldy #(OptStrSdElite - OptStatStrings)
    jsr OptCopyStatStr9
    lda STAT_SD_ELITES
    ldx #20
    jmp OptEmitDec2_9
@st_br_best:
    ldx #$02
    ldy #(OptStrBrBest - OptStatStrings)
    jsr OptCopyStatStr9
    lda BOSS_RUSH_TIMES+0
    ora BOSS_RUSH_TIMES+1
    ora BOSS_RUSH_TIMES+2
    bne @br_has_time
    ldx #10
    ldy #(OptStrDash - OptStatStrings)
    jsr OptCopyStatStr9
    jmp @br_clr
@br_has_time:
    ldx #10
    lda BOSS_RUSH_TIMES+0
    jsr OptEmitDec2_9
    lda #$CF                ; '.'
    sta SPELL_ROW_BUF0,x
    inx
    lda BOSS_RUSH_TIMES+1
    jsr OptEmitDec2_9
@br_clr:
    ldx #16
    ldy #(OptStrBrClr - OptStatStrings)
    jsr OptCopyStatStr9
    lda BOSS_RUSH_TIMES+3
    ldx #20
    jmp OptEmitDec2_9
OptEmitU16_9:
    sta $00
    sty $01
    ldx #19
    ldy #$00
@u16_dig:
    lda #$D0
    sta $02
@u16_sub:
    lda $00
    sec
    sbc OptPow10Lo9,y
    pha
    lda $01
    sbc OptPow10Hi9,y
    bcc @u16_done
    sta $01
    pla
    sta $00
    inc $02
    bne @u16_sub
@u16_done:
    pla
    lda $02
    sta SPELL_ROW_BUF0,x
    inx
    iny
    cpy #$05
    bcc @u16_dig
    rts

; Emit A (0..99) as 2 digits at SPELL_ROW_BUF0,X. Advances X by 2.
OptEmitDec2_9:
    ldy #$D0
:   cmp #10
    bcc :+
    sbc #10
    iny
    bne :-
:   pha
    tya
    sta SPELL_ROW_BUF0,x
    inx
    pla
    ora #$D0
    sta SPELL_ROW_BUF0,x
    inx
    rts

; Emit A (0..254) as 3 digits at SPELL_ROW_BUF0,X. Advances X by 3.
OptEmitDec3_9:
    ldy #$D0
:   cmp #100
    bcc :+
    sbc #100
    iny
    bne :-
:   pha
    tya
    sta SPELL_ROW_BUF0,x
    inx
    pla
    jmp OptEmitDec2_9

OptCopyStr9:
    lda OptStrings,y
    cmp #$FF
    beq @cs_done
    sta SPELL_ROW_BUF0,x
    inx
    iny
    bne OptCopyStr9
@cs_done:
    rts

OptCopyStatStr9:
    lda OptStatStrings,y
    cmp #$FF
    beq @scs_done
    sta SPELL_ROW_BUF0,x
    inx
    iny
    bne OptCopyStatStr9
@scs_done:
    rts

; ---- Input Handler (State 5, SPELL_MENU_ACTIVE == 4) ----
OptOpen9:
    lda #$04
    sta SPELL_MENU_ACTIVE
    lda #$00
    sta OPT_VIEW
    sta SPELL_GEAR_SEL
    sta $0525
    dec $0524
    lda #$10
    sta $EF
    lda $F7
    sta $0744
    jmp $FFC5

OptInput9:
    ; Hide vanilla key-item sprites drawn by L9B19.
    lda #$F8
    ldx #$20
:   sta $0200,x
    dex
    dex
    dex
    dex
    bne :-

    lda $0744
    eor #$FF
    and $F7
    sta $00                 ; newly pressed buttons

    and #$10                ; Start -> close Pause
    beq @no_start
    lda #$02
    sta SPELL_MENU_ACTIVE
    lda #$00
    sta SPELL_GEAR_SEL
    inc $0524
    jmp $FFC5
@no_start:
    lda $00
    and #$40                ; B -> return to 2-col Spells menu
    beq @no_b
    lda #$02
    sta SPELL_MENU_ACTIVE
    lda #$00
    sta SPELL_GEAR_SEL
    sta $0525
    dec $0524
    lda #$10
    sta $EF
    jmp $FFC5
@no_b:
    lda $00
    and #$20                ; Select -> toggle Options <-> Run Stats
    beq @no_sel
    lda OPT_VIEW
    eor #$01
    sta OPT_VIEW
    lda #$00
    sta $0525
    dec $0524
    lda #$10
    sta $EF
    jmp $FFC5
@no_sel:
    lda OPT_VIEW
    beq :+
    jmp OptInputRet9
:   lda $00
    and #$0C                ; Up ($08) / Down ($04)
    beq @no_ud
    ldx SPELL_GEAR_SEL
    txa
    pha                     ; save old cursor index
@up_or_down:
    lda $00
    and #$08
    bne @up
    inx
.ifdef LINK_MODE
    cpx #$04
.else
    cpx #$05
.endif
    bcc @ud_set
    ldx #$00
    beq @ud_set
@up:
    dex
    bpl @ud_set
.ifdef LINK_MODE
    ldx #$03
.else
    ldx #$04
.endif
@ud_set:
    stx SPELL_GEAR_SEL
    jsr BoxOrigin9
    ldy $0362
    pla                     ; old cursor index
    ldx #$F4
    jsr OptEmitCursorTile9
    lda SPELL_GEAR_SEL
    ldx #$FA
    jsr OptEmitCursorTile9
    lda #$FF
    sta $0363,y
    sty $0362
    lda #$01
    sta $0725
    lda #$10
    sta $EF
    jmp $FFC5
@no_ud:
    lda $00
    and #$83                ; A ($80), Left ($02), Right ($01)
    bne :+
    jmp OptInputRet9
:   ldx SPELL_GEAR_SEL
.ifdef LINK_MODE
    cpx #$03
.else
    cpx #$04
.endif
    beq @chg_pal
    lda OPT_FLAGS
    eor OptBitMask9,x
    sta OPT_FLAGS
    jsr OptChecksum9
    jmp OptRedrawCurRow9
@chg_pal:
    lda $00
    and #$02                ; Left?
    bne @pal_dec
@pal_inc_lp:
    inc PALETTE_SEL
    lda PALETTE_SEL
    cmp #11
    bcc @chk_pal_unlock
    lda #$00
    sta PALETTE_SEL
    beq @pal_apply
@pal_dec:
@pal_dec_lp:
    dec PALETTE_SEL
    bpl @chk_pal_unlock_dec
    lda #10
    sta PALETTE_SEL
@chk_pal_unlock_dec:
    lda PALETTE_SEL
    jsr OptIsPalUnlocked9
    bne @pal_apply
    beq @pal_dec_lp
@chk_pal_unlock:
    jsr OptIsPalUnlocked9
    bne @pal_apply
    beq @pal_inc_lp
@pal_apply:
    cmp #$07
    bne @pal_no_shuf
    lda $051A
    eor $12
    and #$07
    cmp #$07
    bcc :+
    lda #$00
:   sta PAL_CUSTOM_IDX
@pal_no_shuf:
    jsr OptChecksum9
    ; Update $69D2/$69D8/$69DE and queue $3F11 PPU write if not shielded or unlit grotto.
    lda $070F
    beq :+
    jmp @pal_redraw
:   lda PALETTE_SEL
    and #$0F
    cmp #$07
    bne :+
    lda PAL_CUSTOM_IDX
    and #$07
    cmp #$07
    bcc :+
    lda #$00
:   tax
    lda OptPalC1_9,x
    sta $69D2
    lda OptPalC2_9,x
    sta $69D8
    lda OptPalC3_9,x
    sta $69DE
    lda CAVE_GLOW_ON
    bne @pal_redraw
    lda SD_ACTIVE
    beq @opt_vanilla_dark
    lda $0785
    bne @pal_queue
    lda SD_DARK_ROOM
    bne @pal_redraw
    beq @pal_queue
@opt_vanilla_dark:
    lda $0707
    bne @pal_queue
    lda $0785
    bne @pal_queue
    lda $07AF
    and #$38
    cmp #$08
    beq @pal_redraw
@pal_queue:
    ldy $0301
    lda #$3F
    sta $0302,y
    lda #$11
    sta $0303,y
    lda #$03
    sta $0304,y
    lda $69D2
    sta $0305,y
    lda $69D8
    sta $0306,y
    lda $69DE
    sta $0307,y
    lda #$FF
    sta $0308,y
    tya
    clc
    adc #$06
    sta $0301
@pal_redraw:
OptRedrawCurRow9:
    jsr BoxOrigin9
    lda SPELL_GEAR_SEL
    asl
    clc
    adc #$02                ; box row 2 + 2*sel
    pha
    jsr OptBuildRow9
    pla
    clc
    adc #$06                ; screen row 8 + 2*sel
    sta $05
    ldy $0362
    jsr OptEmitNtRow9
    lda SPELL_GEAR_SEL
    cmp #$01
    bne :+
    jsr OptEmitHudTimer9
:   lda #$FF
    sta $0363,y
    sty $0362
    lda #$01
    sta $0725
    lda #$10
    sta $EF
OptInputRet9:
    jmp $FFC5

; Append PPU buffer 1 packet ($2037, 8 tiles) for live SPEED TIMER preview while paused.
; Preserves $0363,y integrity; skips Overworld and Barba's Arcade (Rauru room $1C).
OptEmitHudTimer9:
    lda $0736
    cmp #$0B
    bne @done
    cpy #52
    bcs @done
.ifdef WALDO_PORTAL
    lda $0707
    cmp #$01
    bne @not_arcade
    lda $056B
    bne @not_arcade
    lda $0561
    cmp #$1C
    beq @done
    cmp #$2A
    beq @done
@not_arcade:
.endif
    lda #$20
    sta $0363,y
    lda #$37
    sta $0364,y
    lda #$08
    sta $0365,y
    iny
    iny
    iny
    lda OPT_FLAGS
    and #$02
    beq @erase
    tya
    pha
    ldx #$00
    lda SPEEDRUN_FRAMES+3
    jsr OptEmitDec2_9
    lda #$CF
    sta SPELL_ROW_BUF0,x
    inx
    lda SPEEDRUN_FRAMES+2
    jsr OptEmitDec2_9
    lda #$CF
    sta SPELL_ROW_BUF0,x
    inx
    lda SPEEDRUN_FRAMES+1
    sta HUD_TMR_LAST_SEC
    jsr OptEmitDec2_9
    pla
    tay
    ldx #$00
@cp:
    lda SPELL_ROW_BUF0,x
    sta $0363,y
    iny
    inx
    cpx #$08
    bcc @cp
    lda #$01
    sta HUD_TMR_DRAWN
@done:
    rts
@erase:
    lda #$F4
    ldx #$08
@er_lp:
    sta $0363,y
    iny
    dex
    bne @er_lp
    lda #$00
    sta HUD_TMR_DRAWN
    lda #$FF
    sta HUD_TMR_LAST_SEC
    rts

; Emit 1 cursor tile X ($F4 or $FA) for option index A (0..4) into $0363,y.
; Expects BoxOrigin9 already called ($06 = start_col, $07 = nt_base). Preserves $06/$07.
OptEmitCursorTile9:
    stx $02                 ; tile
    asl
    clc
    adc #$08                ; screen_row = 8 + 2*sel
    sta $05
    lsr
    lsr
    lsr
    ora $07
    sta $04                 ; PPU hi (assuming no X wrap yet)
    lda $06
    clc
    adc #$01
    cmp #$20
    bcc @no_wrap
    lda #$00
    sta $03                 ; col = 0
    lda $04
    eor #$04
    sta $04
    bne @col_ok
@no_wrap:
    sta $03
@col_ok:
    lda $05
    asl
    asl
    asl
    asl
    asl
    ora $03
    pha                     ; PPU lo
    lda $04
    sta $0363,y
    pla
    sta $0363+1,y
    lda #$01
    sta $0363+2,y
    lda $02
    sta $0363+3,y
    iny
    iny
    iny
    iny
    rts

OptChecksum9:
    lda #$A5
    ldx #(SAVE_EXT_END - OPT_FLAGS) - 1
@lp:
    eor OPT_FLAGS,x
    dex
    bpl @lp
    sta SAVE_EXT_CHK
    rts

.ifdef LINK_MODE
OptBitMask9: .byte $01, $02, $08, $00
OptPow10Lo9: .byte <10000, <1000, <100, <10, <1
OptPow10Hi9: .byte >10000, >1000, >100, >10, >1
OptPalC1_9:  .byte $18, $18, $18, $18, $18, $00, $0F, $18, $0F, $02, $0F
OptPalC2_9:  .byte $36, $36, $36, $36, $36, $36, $10, $36, $36, $36, $36
OptPalC3_9:  .byte $2A, $21, $16, $27, $24, $30, $00, $2A, $14, $3C, $28

OptPalNames9:
    .byte $DC,$E5,$DA,$EC,$EC,$E2,$DC,$F4 ; CLASSIC
    .byte $DB,$E5,$EE,$DE,$F4,$F4,$F4,$F4 ; BLUE
    .byte $EB,$DE,$DD,$F4,$F4,$F4,$F4,$F4 ; RED
    .byte $E0,$E8,$E5,$DD,$F4,$F4,$F4,$F4 ; GOLD
    .byte $E9,$EE,$EB,$E9,$E5,$DE,$F4,$F4 ; PURPLE
    .byte $F0,$E1,$E2,$ED,$DE,$F4,$F4,$F4 ; WHITE
    .byte $EC,$E1,$DA,$DD,$E8,$F0,$F4,$F4 ; SHADOW
    .byte $EC,$E1,$EE,$DF,$DF,$E5,$DE,$F4 ; SHUFFLE
    .byte $DA,$DB,$F2,$EC,$EC,$DA,$E5,$F4 ; ABYSSAL
    .byte $DA,$EC,$ED,$EB,$DA,$E5,$F4,$F4 ; ASTRAL
    .byte $EF,$E8,$E2,$DD,$E0,$E8,$E5,$DD ; VOIDGOLD
.else
OptBitMask9: .byte $01, $02, $04, $08
OptPow10Lo9: .byte <10000, <1000, <100, <10, <1
OptPow10Hi9: .byte >10000, >1000, >100, >10, >1
OptPalC1_9:  .byte $16, $06, $0F, $0A, $07, $01, $04
OptPalC2_9:  .byte $27, $16, $00, $1A, $27, $21, $14
OptPalC3_9:  .byte $30, $28, $26, $39, $38, $31, $34

OptPalNames9:
    .byte $DC,$E5,$DA,$EC,$EC,$E2,$DC,$F4 ; CLASSIC
    .byte $DE,$E6,$DB,$DE,$EB,$F4,$F4,$F4 ; EMBER
    .byte $E8,$DB,$EC,$E2,$DD,$E2,$DA,$E7 ; OBSIDIAN
    .byte $DE,$E6,$DE,$EB,$DA,$E5,$DD,$F4 ; EMERALD
    .byte $E0,$E8,$E5,$DD,$F4,$F4,$F4,$F4 ; GOLD
    .byte $DF,$EB,$E8,$EC,$ED,$F4,$F4,$F4 ; FROST
    .byte $EB,$E8,$F2,$DA,$E5,$F4,$F4,$F4 ; ROYAL
    .byte $EC,$E1,$EE,$DF,$DF,$E5,$DE,$F4 ; SHUFFLE
    .byte $DA,$DB,$F2,$EC,$EC,$DA,$E5,$F4 ; ABYSSAL
    .byte $DA,$EC,$ED,$EB,$DA,$E5,$F4,$F4 ; ASTRAL
    .byte $EF,$E8,$E2,$DD,$E0,$E8,$E5,$DD ; VOIDGOLD
.endif

OptIsPalUnlocked9:
    cmp #$08
    bcc @yes
    sec
    sbc #$07                ; 1, 2, 3
    tax
    lda #$01
:   asl
    dex
    bne :-
    and SD_REWARD_FLAGS
    rts
@yes:
    lda #$01
    rts

OptStrings:
OptStrTitle:
    .byte $F4,$E8,$E9,$ED,$E2,$E8,$E7,$EC,$F4,$FF ; " OPTIONS "
OptStrStatsTitle:
    .byte $F4,$EB,$EE,$E7,$F4,$EC,$ED,$DA,$ED,$EC,$F4,$FF ; " RUN STATS "
OptStrBotStats:
    .byte $F4,$EC,$DE,$E5,$DE,$DC,$ED,$F4,$DF,$E8,$EB,$F4,$EB,$EE,$E7,$F4,$EC,$ED,$DA,$ED,$EC,$F4,$FF ; " SELECT FOR RUN STATS "
OptStrBotOpt:
    .byte $F4,$EC,$DE,$E5,$DE,$DC,$ED,$F4,$DF,$E8,$EB,$F4,$E8,$E9,$ED,$E2,$E8,$E7,$EC,$F4,$FF ; " SELECT FOR OPTIONS "
OptStrPalCont:
    .byte $E9,$DA,$E5,$DA,$DC,$DE,$F4,$DC,$E8,$E7,$ED,$CF,$FF ; "PALACE CONT."
OptStrTimer:
    .byte $EC,$E9,$DE,$DE,$DD,$F4,$ED,$E2,$E6,$DE,$EB,$FF ; "SPEED TIMER"
.ifdef LINK_MODE
OptStrBossBar:
    .byte $DB,$E8,$EC,$EC,$F4,$DB,$DA,$EB,$FF ; "BOSS BAR"
OptStrSouls:
    .byte $F4,$F4,$EC,$E8,$EE,$E5,$EC,$FF ; "  SOULS"
OptStrVanilla:
    .byte $EF,$DA,$E7,$E2,$E5,$E5,$DA,$FF ; "VANILLA"
OptStrColor:
    .byte $ED,$EE,$E7,$E2,$DC,$F4,$DC,$E8,$E5,$E8,$EB,$FF ; "TUNIC COLOR"
.else
OptStrQuick:
    .byte $EA,$EE,$E2,$DC,$E4,$F6,$EC,$F0,$DA,$E9,$FF ; "QUICK-SWAP"
OptStrRoar:
    .byte $EC,$DA,$E6,$E9,$E5,$DE,$DD,$F4,$EB,$E8,$DA,$EB,$FF ; "SAMPLED ROAR"
OptStrColor:
    .byte $DD,$EB,$DA,$E0,$E8,$E7,$F4,$DC,$E8,$E5,$E8,$EB,$FF ; "DRAGON COLOR"
.endif
OptStrOn:
    .byte $F4,$E8,$E7,$FF ; " ON"
OptStrOff:
    .byte $E8,$DF,$DF,$FF ; "OFF"
OptStrHelp0:
    .byte $DA,$F4,$E8,$EB,$F4,$E5,$CE,$EB,$F4,$F4,$DC,$E1,$DA,$E7,$E0,$DE,$FF ; "A OR L/R  CHANGE"
OptStrHelp1:
    .byte $EC,$DE,$E5,$DE,$DC,$ED,$F4,$F4,$F4,$F4,$EB,$EE,$E7,$F4,$EC,$ED,$DA,$ED,$EC,$FF ; "SELECT    RUN STATS"
OptStrHelp1Opt:
    .byte $EC,$DE,$E5,$DE,$DC,$ED,$F4,$F4,$F4,$F4,$E8,$E9,$ED,$E2,$E8,$E7,$EC,$FF ; "SELECT    OPTIONS"
OptStrHelp2:
    .byte $DB,$F4,$F4,$F4,$F4,$F4,$F4,$F4,$F4,$F4,$EC,$E9,$DE,$E5,$E5,$EC,$FF ; "B         SPELLS"
OptStrHelp3:
    .byte $EC,$ED,$DA,$EB,$ED,$F4,$F4,$F4,$F4,$F4,$EB,$DE,$EC,$EE,$E6,$DE,$FF ; "START     RESUME"

OptStatStrings:
OptStrSplits:
    .byte $F4,$E9,$DA,$E5,$DA,$DC,$DE,$F4,$EC,$E9,$E5,$E2,$ED,$EC,$F4,$FF ; " PALACE SPLITS "
OptStrTime:
    .byte $ED,$E2,$E6,$DE,$FF ; "TIME"
OptStrDeaths:
    .byte $DD,$DE,$DA,$ED,$E1,$EC,$FF ; "DEATHS"
OptStrBurns:
    .byte $DB,$EE,$EB,$E7,$EC,$FF ; "BURNS"
OptStrBosses:
    .byte $DB,$E8,$EC,$EC,$DE,$EC,$FF ; "BOSSES"
OptStrPalace:
    .byte $E9,$DA,$E5,$DA,$DC,$DE,$F4,$FF ; "PALACE "
OptStrDash:
    .byte $F6,$F6,$CF,$F6,$F6,$FF ; "--.--"
OptStrSdBest:
    .byte $EC,$DD,$F4,$DB,$DE,$EC,$ED,$FF ; "SD BEST"
OptStrSdPure:
    .byte $E9,$EE,$EB,$DE,$FF ; "PURE"
OptStrSdBoss:
    .byte $EC,$DD,$F4,$DB,$E8,$EC,$EC,$FF ; "SD BOSS"
OptStrSdElite:
    .byte $DE,$E5,$E2,$ED,$DE,$FF ; "ELITE"
OptStrBrBest:
    .byte $DB,$EB,$F4,$DB,$DE,$EC,$ED,$FF ; "BR BEST"
OptStrBrClr:
    .byte $DC,$E5,$EB,$FF ; "CLR"
