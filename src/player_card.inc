; Barba's Arcade player card: replaces the 2-column spell pause menu in
; Rauru room $1C (SPELL_MENU_ACTIVE = 3, set by CardModeInit2 in bank 1).
; It reuses the spell box pipeline: BoxOrigin2/EmitNtRow2 draw the 26x20 box,
; SpellEmitAttrRow2 masks its attributes (CardAttr9 turns the stamp blue) and
; the restore path puts the room back.
;
; Card view (CARD_VIEW = 0), rows 0..19, cols 0..25:
;   0          top rail, labeled BARBA'S ARCADE
;   2..7       stamp frame at cols 2..7 (Barba's bust is five sprites, CardBust9)
;   2, 3       PLAYER CARD, save file name (col 9)
;   5, 6       FOUND n/N, CLEARED n/N (col 9); 7 = PAGE p/P
;   8          divider rail
;   9..18      CARD_PER_PAGE games x 2 rows: title + CLEAR, town + reward spell
;   19         bottom rail, labeled SELECT FOR SPELLS
; Left/Right turns the page when there are more than CARD_PER_PAGE portal slots.
;
; Spells view (CARD_VIEW = 1): the five active Arcade spells, each on two rows
; (2+3k, 3+3k): the spell name, then FROM <game> once earned, BEAT <game> while
; the game is found but not cleared. Row 17 says spells are cast outside the
; Arcade. The bottom rail reads SELECT FOR CARD.
;
; Select flips between the two views. The pause never reaches the casting menu
; here: SPELL_MENU_ACTIVE stays 3 until Start closes it.
;
; The card code lives in its own PRG bank 9 (CARD_BANK). Bank 8's portal tables
; are not visible from there, so CardSnap8 copies what the card needs into WRAM
; when the pause opens.

.ifndef CARD_PER_PAGE
CARD_PER_PAGE = 5
.endif
CARD_BANK_NUM = 9
CARD_PAGE     = SPELL_GEAR_SEL ; zeroed by SpellMenuInit2; gear is unused on the card
CARD_GAME_ROW = 9
CARD_COUNT    = $6760   ; PortalCount
CARD_SLOT_ID  = $6761   ; 16 bytes: game_id | $40 found | $80 cleared
CARD_SLOT_SUB = $6771   ; 16 bytes: HyruleTblSub (town 0..7)
CARD_VIEW     = $6781   ; 0 = player card, 1 = spells view (zeroed by CardSnap8)
CARD_FOUND    = $40
CARD_CLEARED  = $80
CARD_SPELLS   = 5       ; active Arcade spells (CardSpGame)

.segment "PORTAL_BANK"

; Tail of SpellMenuInit2 in Barba's Arcade: snapshot the portal slots.
CardSnap8:
    ldx PortalCount
    stx CARD_COUNT
@slot:
    dex
    bmi @done
    lda HyruleTblSub,x
    sta CARD_SLOT_SUB,x
    jsr IsSlotCleared8
    beq :+
    lda #CARD_CLEARED
:   sta $00
    jsr IsSlotDiscovered8
    beq :+
    lda #CARD_FOUND
:   ora $00
    ora PortalTblGameId,x
    sta CARD_SLOT_ID,x
    jmp @slot
@done:
    lda #$00
    sta CARD_VIEW           ; every pause opens on the card
    jmp $FFC5

.segment "CARD_BANK"

; Build box row $03 (0..19) into SPELL_ROW_BUF0. Keeps $06/$07 (BoxOrigin2).
CardRow9:
    ldx $03
    beq @rail
    cpx #$13
    beq @rail
    cpx #$08
    bne @blank
    lda CARD_VIEW           ; the divider rail is the card view's only
    beq @rail
@blank:
    lda #$F4
    ldy #$CC
    bne @fill
@rail:
    lda #$CB
    ldy #$CA
@fill:
    ldx #$18
:   sta SPELL_ROW_BUF0,x
    dex
    bne :-
    sty SPELL_ROW_BUF0
    sty SPELL_ROW_BUF0+25
    lda CARD_VIEW
    beq :+
    jmp SpellsRow9
:   lda $03
    bne :+
    ldx #$05                ; label on the top rail
    ldy #(CardStrArcade - CardStrings)
    bne @rail_text
:   cmp #$13
    bne :+
    ldx #$04                ; label on the bottom rail
    ldy #(CardStrSelect - CardStrings)
@rail_text:
    jsr CardText9
    jmp CardRowDone9
:   cmp #CARD_GAME_ROW
    bcc :+
    jmp CardGameRow9
:   cmp #$02
    bcc @to_done
    cmp #$08
    bcc @stamp_row
@to_done:
    jmp CardRowDone9
@stamp_row:
    ; Stamp: blue field framed by the card's own rail tiles
    ldx #$CA
    ldy #$CB
    cmp #$02
    beq @stamp
    cmp #$07
    beq @stamp
    ldx #$CC
    ldy #$FF
@stamp:
    stx SPELL_ROW_BUF0+2
    stx SPELL_ROW_BUF0+7
    sty SPELL_ROW_BUF0+3
    sty SPELL_ROW_BUF0+4
    sty SPELL_ROW_BUF0+5
    sty SPELL_ROW_BUF0+6
    ldx #$09
    cmp #$03
    bne @not_name
    ldy #$00
:   lda $07A1,y             ; save file name
    sta SPELL_ROW_BUF0,x
    inx
    iny
    cpy #$08
    bcc :-
    bcs CardRowDone9
@not_name:
    cmp #$02
    bne @not_head
    ldy #(CardStrPlayer - CardStrings)
    jsr CardText9
    jmp CardRowDone9
@not_head:
    cmp #$05
    bne @not_found
    ldy #(CardStrFound - CardStrings)
    jsr CardText9
    lda #CARD_FOUND
    bne @ratio
@not_found:
    cmp #$06
    bne @not_clear
    ldy #(CardStrCleared - CardStrings)
    jsr CardText9
    lda #CARD_CLEARED
@ratio:
    jsr CardCount9
    jsr CardNum9
    lda #$CE                ; '/'
    sta SPELL_ROW_BUF0,x
    inx
    lda CARD_COUNT
    jsr CardNum9
    jmp CardRowDone9
@not_clear:
    cmp #$07
    bne CardRowDone9
    jsr CardPages9
    cmp #$02
    bcc CardRowDone9
    pha
    ldx #$09
    ldy #(CardStrPage - CardStrings)
    jsr CardText9
    lda CARD_PAGE
    clc
    adc #$01
    jsr CardNum9
    lda #$CE
    sta SPELL_ROW_BUF0,x
    inx
    pla
    jsr CardNum9
CardRowDone9:
    lda #$01
    jmp $FFCC

; Game rows: each slot takes a title row and a detail row.
CardGameRow9:
    sbc #CARD_GAME_ROW      ; C=1
    lsr
    sta $04                 ; entry on this page
    ror $02                 ; bit 7 = detail row
    cmp #CARD_PER_PAGE
    bcs CardRowDone9
    ldx CARD_PAGE
:   dex
    bmi :+
    adc #CARD_PER_PAGE      ; C=0 (entry < CARD_PER_PAGE)
    bcc :-
:   cmp CARD_COUNT
    bcs CardRowDone9
    tay
    sty $05                 ; slot
    lda CARD_SLOT_ID,y
    sta $04
    and #CARD_FOUND
    bne @found
    bit $02
    bmi CardRowDone9
    lda #$34                ; '?'
    ldx #$0B
:   sta SPELL_ROW_BUF0+1,x
    dex
    bne :-
    beq CardRowDone9
@found:
    lda $04
    and #$0F
    sta $00                 ; game_id
    bit $02
    bmi @detail
    ; Title: 16 tiles at cols 2..17
    asl
    asl
    asl
    asl
    tay
    ldx #$00
:   lda CardTitles-16,y     ; game_id 1..10
    sta SPELL_ROW_BUF0+2,x
    iny
    inx
    cpx #$10
    bcc :-
    bit $04
    bpl CardRowDone9
    ldx #$05
:   lda CardStrClear-1,x
    sta SPELL_ROW_BUF0+18,x
    dex
    bne :-
    beq CardRowDone9
@detail:
    ; Town the game was found in, then the reward spell once cleared
    ldx #$03
    ldy $05
    lda CARD_SLOT_SUB,y
    cmp #$08
    bcs @reward
    tay
    lda CardTownOff,y
    tay
    jsr CardText9
@reward:
    bit $04
    bmi :+
    jmp CardRowDone9
:
    lda #$CF                ; dot leader
:   cpx #$12
    bcs :+
    sta SPELL_ROW_BUF0,x
    inx
    bne :-
:   lda $00
    asl
    sta $01
    asl
    adc $01                 ; game_id * 6
    tay
:   lda CardReward-6,y      ; game_id 1..10
    cmp #$F4
    bne :+
    lda #$CF                ; dot leader in place of right-align padding
:   sta SPELL_ROW_BUF0,x
    iny
    inx
    cpx #$18
    bcc :--
    jmp CardRowDone9

; Spells view row $03 (rails and borders are already in SPELL_ROW_BUF0).
SpellsRow9:
    lda $03
    bne @not_top
    ldx #$05
    ldy #(CardStrSpells - CardStrings)
    bne @text
@not_top:
    cmp #$13
    bne @not_bottom
    ldx #$04
    ldy #(CardStrSelCard - CardStrings)
    bne @text
@not_bottom:
    cmp #$11
    bne @not_hint
    ldx #$02
    ldy #(CardStrHint - CardStrings)
@text:
    jsr CardText9
@done:
    jmp CardRowDone9
@not_hint:
    sec
    sbc #$02
    bcc @done
    ldx #$FF
:   inx                     ; X = spell k = (row - 2) / 3
    sbc #$03
    bcs :-
    adc #$03                ; C=0: A = line within the entry (0..2)
    cpx #CARD_SPELLS
    bcs @done
    cmp #$02
    beq @done
    sta $02                 ; 0 = name, 1 = game
    stx $04
    lda CardSpGame,x
    sta $00                 ; game_id
    ; $01 = found/cleared bits of every portal slot holding this game
    lda #$00
    sta $01
    ldy CARD_COUNT
@slot:
    dey
    bmi @state
    lda CARD_SLOT_ID,y
    and #$0F
    cmp $00
    bne @slot
    lda CARD_SLOT_ID,y
    and #(CARD_FOUND | CARD_CLEARED)
    ora $01
    sta $01
    bne @slot
@state:
    lda $02
    bne @game
    ; Name row: the spell once earned (the cleared bit is the reward flag), else ??????
    ldx #$06
    lda #$34                ; '?'
    bit $01
    bpl @unknown
    lda $04
    asl
    sta $05
    asl
    adc $05                 ; k * 6
    tay
    ldx #$00
:   lda CardSpName,y
    sta SPELL_ROW_BUF0+2,x
    iny
    inx
    cpx #$06
    bcc :-
    bcs @done
@unknown:
:   sta SPELL_ROW_BUF0+1,x
    dex
    bne :-
    beq @done
@game:
    ; Game row: FROM <title> once earned, BEAT <title> while only found
    ldx #$03
    ldy #(CardStrFrom - CardStrings)
    lda $01
    bmi :+
    and #CARD_FOUND
    beq @done
    ldy #(CardStrClearIt - CardStrings)
:   jsr CardText9
    lda $00
    asl
    asl
    asl
    asl
    tay
    lda #$10
    sta $05
:   lda CardTitles-16,y     ; game_id 1..10
    sta SPELL_ROW_BUF0,x
    iny
    inx
    dec $05
    bne :-
    jmp CardRowDone9

; Copy $FF-terminated CardStrings+Y to SPELL_ROW_BUF0,X. Advances X.
CardText9:
    lda CardStrings,y
    cmp #$FF
    beq @end
    sta SPELL_ROW_BUF0,x
    inx
    iny
    bne CardText9
@end:
    rts

; A = number of slots whose CARD_SLOT_ID has any bit of mask A. Keeps X.
CardCount9:
    sta $00
    lda #$00
    ldy CARD_COUNT
@loop:
    dey
    bmi @end
    pha
    lda CARD_SLOT_ID,y
    and $00
    cmp #$01                ; C=1 if the bit is set
    pla
    adc #$00
    bcc @loop
@end:
    rts

; Write A (0..99) as 1-2 digits at SPELL_ROW_BUF0,X. Advances X.
CardNum9:
    ldy #$D0
:   cmp #10
    bcc :+
    sbc #10
    iny
    bne :-
:   cpy #$D0
    beq :+
    pha
    tya
    sta SPELL_ROW_BUF0,x
    inx
    pla
:   ora #$D0
    sta SPELL_ROW_BUF0,x
    inx
    rts

; A = number of card pages (CARD_COUNT / CARD_PER_PAGE, rounded up). Keeps X.
CardPages9:
    ldy #$00
    lda CARD_COUNT
@loop:
    beq @end
    iny
    sec
    sbc #CARD_PER_PAGE
    bcs @loop
@end:
    tya
    rts

; Pause input on the card: Start closes, Select flips between the card and the
; spells view, Left/Right turns the card's page.
CardInput9:
    lda $0744
    eor #$FF
    and $F7
    sta $00                 ; newly pressed buttons
    and #$10
    beq @no_start
    inc $0524
    bne @ret
@no_start:
    lda $00
    and #$20
    beq @no_select
    lda CARD_VIEW
    eor #$01
    sta CARD_VIEW
    lda #$00
    sta $0525               ; redraw every row (CardAttr9 sets the stamp palette)
    beq @redraw
@no_select:
    lda CARD_VIEW
    bne @ret                ; the spells view has one page
    lda $00
    and #$03
    beq @ret
    sta $00
    jsr CardPages9
    cmp #$02
    bcc @ret
    sta $01
    ldx CARD_PAGE
    lsr $00                 ; C = Right
    bcs @right
    dex
    bpl @set
    ldx $01
    dex
    bpl @set
@right:
    inx
    cpx $01
    bcc @set
    ldx #$00
@set:
    stx CARD_PAGE
    lda #$07                ; redraw rows 7..19 (page number and games)
    sta $0525
@redraw:
    lda #$10
    sta $EF                 ; cursor sound
    dec $0524               ; back to the row-draw state
@ret:
    jmp $FFC5

; Draw-mode attribute byte $0D for attr col X: the stamp's metatiles (box
; metatile cols/rows 1..3) use palette 2 (white, red, blue). Keeps X and Y.
CardAttr9:
    lda CARD_VIEW
    bne @ret                ; spells view: palette 0 throughout
    cpx #$03
    bcs @ret
    lda $0525
    lsr
    cmp #$05
    bcs @ret
    sty $07
    tay
    lda CardAttrRow9,y
    sta $08
    txa
    ldy $0B                 ; $10 when the box starts on an odd metatile
    beq :+
    adc #$03                ; C=0
:   tay
    lda CardAttrCol9,y
    and $08
    and #$AA
    ora $0D
    sta $0D
    ldy $07
@ret:
    lda #$01
    jmp $FFCC

; From SceneTail8 while the card is paused: hide the key-item sprites
; ($6504-$6520) and, once the stamp is on screen, draw Barba's bust inside it.
; Returns to SceneTail8's bank-6 caller.
CardBust9:
    lda #$F8
    ldx #$20
:   sta $6500,x
    dex
    dex
    dex
    dex
    bne :-
    lda CARD_VIEW
    bne @ret                ; spells view: no portrait
    lda $0524
    cmp #$05
    beq @show
    cmp #$04
    bne @ret
    lda $0525
    cmp #$08
    bcc @ret
@show:
    lda $072C
    clc
    adc #SPELL_BOX_XOFF
    and #$F0
    sec
    sbc $072C
    sta $00                 ; box left edge on screen
    ldx #$10
@spr:
    lda CardBustOam9,x
    sta $6504,x
    lda CardBustOam9+1,x
    sta $6505,x
    lda #$40                ; palette 0, H-flip (stored left-facing)
    sta $6506,x
    lda CardBustOam9+3,x
    clc
    adc $00
    sta $6507,x
    dex
    dex
    dex
    dex
    bpl @spr
@ret:
    lda #$06
    jmp $FFCC

; Y, tile, -, X offset from the box's left edge. Idle head pairs $00/$02/$04 and
; neck $06/$08, rebased (+1) for the shadow OAM and mirrored to face right:
; the head reads $04,$02,$00 and the neck $08,$06 from left to right.
CardBustOam9:
    .byte 71, $05, 0, 28
    .byte 71, $03, 0, 36
    .byte 71, $01, 0, 44
    .byte 87, $09, 0, 28
    .byte 87, $07, 0, 36

CardAttrRow9: .byte $00, $0F, $FF, $0F, $0F       ; by box metatile row being drawn
CardAttrCol9: .byte $CC, $FF, $00, $00, $FF, $33  ; even start, then odd start

CardStrings:
CardStrFound:   ArcadeScrollText "FOUND....."
    .byte $FF
CardStrCleared: ArcadeScrollText "CLEARED..."
    .byte $FF
CardStrPage:    ArcadeScrollText "PAGE "
    .byte $FF
CardStrSelect:  ArcadeScrollText " SELECT FOR SPELLS "
    .byte $FF
CardStrArcade:  ArcadeScrollText " BARBA'S ARCADE "
    .byte $FF
CardStrPlayer:  ArcadeScrollText "PLAYER CARD"
    .byte $FF
CardStrSpells:  ArcadeScrollText " ARCADE SPELLS "
    .byte $FF
CardStrSelCard: ArcadeScrollText " SELECT FOR CARD "
    .byte $FF
CardStrHint:    ArcadeScrollText "CAST OUTSIDE THE ARCADE"
    .byte $FF
CardStrFrom:    ArcadeScrollText "FROM "
    .byte $FF
CardStrClearIt: ArcadeScrollText "BEAT "
    .byte $FF
CardTown0: ArcadeScrollText "RAURU"
    .byte $FF
CardTown1: ArcadeScrollText "RUTO"
    .byte $FF
CardTown2: ArcadeScrollText "SARIA"
    .byte $FF
CardTown3: ArcadeScrollText "MIDO"
    .byte $FF
CardTown4: ArcadeScrollText "NABOORU"
    .byte $FF
CardTown5: ArcadeScrollText "DARUNIA"
    .byte $FF
CardTown6: ArcadeScrollText "NEW KASUTO"
    .byte $FF
CardTown7: ArcadeScrollText "OLD KASUTO"
    .byte $FF
.assert * - CardStrings <= 256, error, "CardStrings must stay inside one Y page"
CardTownOff:
    .byte CardTown0 - CardStrings, CardTown1 - CardStrings, CardTown2 - CardStrings
    .byte CardTown3 - CardStrings, CardTown4 - CardStrings, CardTown5 - CardStrings
    .byte CardTown6 - CardStrings, CardTown7 - CardStrings
CardStrClear: ArcadeScrollText "CLEAR"

; Spells view: the active Arcade spells and the game_id that awards each.
CardSpGame: .byte 1, 3, 4, 6, 8
CardSpName: ArcadeFixedLine "DECOY DOUBLEBARRELLOCK  LUCKY ", 30
.assert CardSpName - CardSpGame = CARD_SPELLS, error, "CardSpGame needs CARD_SPELLS entries"

; Title by game_id 1..10 (PortalTblGameId), 16 tiles each.
CardTitles:
    ArcadeFixedLine "THERE'S BARBA!  ", 16
    ArcadeFixedLine "FRIDAY THE 13TH ", 16
    ArcadeFixedLine "BARBA'S BEEF    ", 16
    ArcadeFixedLine "BARBA KONG      ", 16
    ArcadeFixedLine "SUPER BARBA BROS", 16
    ArcadeFixedLine "BARBA'S HUNT    ", 16
    ArcadeFixedLine "MEGA BARBA 2    ", 16
    ArcadeFixedLine "WHEEL OF BARBA  ", 16
    ArcadeFixedLine "LEGEND OF BARBA ", 16
    ArcadeFixedLine "PUNCH OUT!!     ", 16

; Reward spell by game_id 1..10 (arcade spells 8..17 in order), right-aligned.
CardReward:
    ArcadeFixedLine " DECOY   AXEDOUBLEBARREL  STAR  LOCK", 36
    ArcadeFixedLine " BLADE LUCKY CLOCK HEAVY", 24
