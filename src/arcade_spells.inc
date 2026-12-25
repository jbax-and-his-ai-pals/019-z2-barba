; 18-Spell System (8 Hyrule + 10 Arcade) & 2-Column Pause Menu
; Lives in BANK2_SMOKE (Bank 2) with minimal stubs in BANK0_SPELL (reclaimed $9C1A..$9D31).

ARCADE_ACTIVE_LO   = $6680 ; bits 0..7 = DECOY, AXE, DOUBLE, BARREL, STAR, LOCK, BLADE, LUCKY
ARCADE_ACTIVE_HI   = $6681 ; bits 0..1 = CLOCK, HEAVY
ARCADE_CLOCK_TMR   = $6682 ; CLOCK enemy/projectile freeze timer
ARCADE_LUCKY_CNT   = $6683 ; LUCKY remaining forced-drop kills (0..3)
ARCADE_DECOY_TMR   = $6684 ; DECOY active timer
ARCADE_DECOY_XLO   = $6685
ARCADE_DECOY_XHI   = $6686
ARCADE_DECOY_Y     = $6687
ARCADE_BARREL_TMR  = $6688 ; BARREL active flag (0 = inactive, nonzero = active)
ARCADE_BARREL_XLO  = $6689
ARCADE_BARREL_XHI  = $668A
ARCADE_BARREL_Y    = $668B
ARCADE_BARREL_VX   = $668C
ARCADE_BARREL_VY   = $668D
ARCADE_BARREL_DRAW_Y = $669B ; current drawn barrel Y (with bounce applied)
ARCADE_BARREL_BURST  = $669C ; 14..1 shatter burst frames after wall hit (0 = inactive)
ARCADE_BARREL_FALL   = $669D ; 0 = on floor, >0 = falling frame counter (1..16)
ARCADE_BARREL_STAGE  = $66D5 ; bounce decay stage: 3 = big (20px), 2 = med (14px), 1 = low (9px), 0 = repeat (4..6px)
BARREL1_TMR          = $66D6 ; slot 1 ($66D6..$66DE): TMR, XLO, XHI, Y, VX, VY, DRAW_Y, FALL, STAGE
BARREL2_TMR          = $66DF ; slot 2 ($66DF..$66E5 + $66F8..$66F9)
BARREL_BURST_XLO     = $66FA ; shatter burst world X/Y ($66FA..$66FC)
BARREL_BURST_XHI     = $66FB
BARREL_BURST_Y       = $66FC
DECOY_TGT_LO         = $66FD ; enemy face target X+8: DECOY while it is out, else Barba.
DECOY_TGT_HI         = $66FE ; Set each frame by ArcadeTick2; read by the $DC93 patch (build.py DECOY_TGT).
.assert DECOY_TGT_LO = $66FD, error, "DECOY_TGT_LO must match DECOY_TGT in tools/build.py"
ARCADE_DECOY_POP     = $66D4 ; DECOY parting-pop animation frames (16..0)
ARCADE_LOCK_SLOT   = $668E ; LOCK target slot + 1 (0 = none)
ARCADE_LOCK_MANUAL = $669F ; 1 = keep a manually cycled target while valid
ARCADE_STAR_TMR    = $668F ; STAR invincibility timer
ARCADE_AXE_TMR     = $6690 ; AXE projectile timer
ARCADE_AXE_XLO     = $6691
ARCADE_AXE_XHI     = $6692
ARCADE_AXE_Y       = $6693
ARCADE_AXE_VX      = $6694
ARCADE_AXE_VY      = $6695
ARCADE_AXE_YSUB    = $6696
SPELL_MENU_ACTIVE  = $6697 ; 1 while 2-column Spell Menu is open, 0 otherwise
SPELL_OLD_SEL      = $6698 ; previous $0749 cursor index for erase/draw
SPELL_GEAR_SEL     = $6699 ; 0 = Spells ($0749), 1..5 = Gear slot 0..4
ARCADE_DECOY_DIR   = $669A ; DECOY facing attr ($00 = left, $40 = right)
ARCADE_DECOY_SINK  = $669E ; cast-time vertical offset ($00 dry, $10 on palace lava)
BARBA_GEAR         = $648F ; bits 0..1=head (0 none, 1 hat, 2 mask, 3 helm), 4=tie, 5=belt, 7=init
SPELL_ROW_BUF0     = $66A0 ; 26 bytes ($66A0..$66B9)
SPELL_ROW_BUF1     = $66BA ; 26 bytes ($66BA..$66D3)

ARCADE_CLOCK_XY    = $66E6 ; 18 bytes ($66E6..$66F7): 6x (Xlo, Xhi, Y) for CLOCK freeze
SPELL_ATTR_BUF     = $6710 ; 42 bytes ($6710..$6739): 6 attr rows x 7 attr cols
SPELL_ATTR_TMP     = $673A ;  7 bytes ($673A..$6740): 1 attr row scratch for PPU emit
SPELL_ATTR_NEXT    = $66FF ; Arcade: next SPELL_ATTR_BUF row to read from the PPU (0..6; 0 while unpaused)

SPELL_BOX_METAS     = 13   ; 13 metatiles = 26 tiles wide
SPELL_BOX_TILES     = 26
SPELL_BOX_TILE_ROWS = 20   ; 20 tile rows (screen rows 6..25, 10 metatile rows)
SPELL_BOX_XOFF      = $28  ; 40 px from left edge of screen (aligns key items at cols 15..22)
SPELL_ATTR_COLS     = 7
SPELL_ATTR_ROWS     = 6

.export ArcadeSideViewInit0
.export SpellMenuInit0, LevelUpInit0, SpellMenuAttrSave0, SpellMenuDraw0
.export SpellMenuInput0, SpellMenuRestore0, SpellMenuDone0
.ifndef LINK_MODE
.export ArcadeSpellHook0, StarPalRet1
.export ArcadeDoubleXp0, ArcadeLuckyDrop0, ArcadeHeavyDmg0
.endif

.segment "BANK0"

ArcadeSideViewInit0:
    sta $076F
    ldx #$07
    jsr CallBank2Spell0
    ldy #$00
    tya
    rts

.ifndef LINK_MODE
ArcadeHeavyDmg0:
    tya
    pha
    stx $00
    sty $01
    jsr @call_bank2
    pla
    tay
    sec
    lda $01
    rts
@call_bank2:
    lda #>(ArcadeHeavyDmgBank2 - 1)
    pha
    lda #<(ArcadeHeavyDmgBank2 - 1)
    pha
Bank2Hop0:
    lda #$02
    jmp $FFCC
.else
Bank2Hop0:
    lda #$02
    jmp $FFCC
.endif

SpellMenuDone0:
    lda #$00
    sta SPELL_MENU_ACTIVE
    jmp $A338

.ifndef LINK_MODE
ArcadeAfterTick0:
    lda ARCADE_ACTIVE_LO
    and #$29                ; DECOY ($01) | BARREL ($08) | LOCK ($20)
    ora ARCADE_DECOY_POP
    ora DECOY_R4_CUR            ; restore R4 after the decoy ends or is cleared
    beq ArcadeAfterTickRet0
    lda #>(DrawDecoy8 - 1)
    pha
    lda #<(DrawDecoy8 - 1)
    pha
ArcadeBank8_0:
    lda #$08
    jmp $FFCC
ArcadeAfterTickRet0:
    jmp $8E1F

.segment "BANK0_SPELL"

; Hooked at $8DC6 (A = $074C on entry, after ItemHoldSpell if sampled roar).
ArcadeSpellHook0:
    ora $0524
    ora $DE
.ifdef SOULS_BOSS_METER
    ora VANQ_STATE
.endif
    beq @can_cast
    jmp ArcadeAfterTickRet0
@can_cast:
    lda $F5
    and #$20
    beq @skip_cast
    ldy $0749
    cpy #$08
    bcs @arcade_cast
    jmp $8DDC               ; vanilla spell 0..7 cast (after $8DC9..$8DDB reclaim)
@arcade_cast:
    ldx #$00
    jsr CallBank2Spell0
@skip_cast:
    ldx #$01                ; every frame: enemy face target, then ticks (gated in ArcadeTick2)
    jsr CallBank2Spell0
    jmp ArcadeAfterTick0               ; decoy/pop draw (if active) + vanilla active ticks + RTS
.endif

.segment "BANK0_SPELL2"

SpellMenuDraw0:
    lda SPELL_MENU_ACTIVE
    bne @ours
    jmp $A2FE
@ours:
    jmp SpellMenuDrawHop0

.ifdef LINK_MODE
.segment "BANK0_SPELL"
.else
.segment "BANK0_SPELL3"
.endif

SpellMenuAttrSave0:
    lda SPELL_MENU_ACTIVE
    bne @ours
    jmp $A26B
@ours:
    ldx #$03
    jsr CallBank2Spell0
    inc $0524
    rts

.segment "BANK0_SPELL"

.ifndef LINK_MODE
ArcadeDoubleXp0:
    ldx #$08
    .byte $2C               ; BIT abs (skip next 2 bytes)
ArcadeLuckyDrop0:
    ldx #$09
    jsr CallBank2Spell0
    tya
    tax
    lda $01
    rts
.endif

SpellMenuInit0:
    ldx #$02
    stx SPELL_MENU_ACTIVE
    .byte $2C               ; BIT $0AA2 skips LDX #$0A
LevelUpInit0:
    ldx #$0A
    jsr CallBank2Spell0
    jmp $A31C               ; $074F=$C0, $EE=$08, INC $0524, RTS

SpellMenuInput0:
    lda SPELL_MENU_ACTIVE
    bne @ours
    jmp $A1DD
@ours:
    lda $F8
    cmp #$88
    bne @not_save
    jmp $A1A5
@not_save:
    jmp SpellMenuInputHop0

SpellMenuRestore0:
    dec $0525
    bpl @do_row
    jmp $A267               ; INC $0524; RTS -> State 8
@do_row:
    lda $072C
    clc
    adc #SPELL_BOX_XOFF
    tax
    lda $072A
    adc #$00
    jsr $9AA8               ; bank0_unknown24 -> ($0E/$0F)
    txa
    lsr
    lsr
    lsr
    lsr
    tay
    lda $0525
    and #$FE
    asl
    asl
    asl
    adc #$00                ; restore index 0..21 = tile rows 4..25 (metatile rows 0..10)
    jsr $A57E
    lda #$00
    sta $00                 ; tile dest offset (0, 2, ..., 24)
@meta_loop:
    lda ($0E),y
    sta $01                 ; current metatile
    iny
    tya
    and #$0F
    bne @no_pg
    lda #$D0
    clc
    jsr $A57E
    tya
    sec
    sbc #$10
    tay
@no_pg:
    lda $0E
    pha
    lda $0F
    pha
    tya
    pha
    lda $01
    asl
    rol
    rol
    asl
    and #$06
    tay
    jsr $DFDB
    lda $01
    asl
    asl
    tay
    ldx #$00
    jsr $C24F
    iny
    jsr $C24F
    ldx $00
    lda $053E
    sta SPELL_ROW_BUF0,x
    lda $053F
    sta SPELL_ROW_BUF0+1,x
    lda $054C
    sta SPELL_ROW_BUF1,x
    lda $054D
    sta SPELL_ROW_BUF1+1,x
    pla
    tay
    pla
    sta $0F
    pla
    sta $0E
    inx
    inx
    stx $00
    cpx #SPELL_BOX_TILES
    bcc @meta_loop
    ldx #$06
    ; fall through into CallBank2Spell0

; X = index 0..10 into Bank2SpellHi/Lo; swaps to Bank 1 and RTSs to target.
CallBank2Spell0:
    lda Bank2SpellHi,x
    pha
    lda Bank2SpellLo,x
    pha
    lda #$01
    jmp $FFCC

Bank2SpellLo:
.ifdef LINK_MODE
    .byte <(LinkDummySpell2 - 1)
    .byte <(LinkDummySpell2 - 1)
.else
    .byte <(ArcadeCast2 - 1)
    .byte <(ArcadeTick2 - 1)
.endif
    .byte <(SpellMenuInit2 - 1)
    .byte <(SpellMenuAttrSave2 - 1)
    .byte <(SpellMenuDraw2 - 1)
    .byte <(SpellMenuInput2 - 1)
    .byte <(SpellMenuRestore2 - 1)
    .byte <(ArcadeSideViewInit2 - 1)
.ifdef LINK_MODE
    .byte <(LinkDummySpell2 - 1)
    .byte <(LinkDummySpell2 - 1)
.else
    .byte <(ArcadeDoubleXp2 - 1)
    .byte <(ArcadeLuckyDrop2 - 1)
.endif
    .byte <(LevelUpInit2 - 1)
Bank2SpellHi:
.ifdef LINK_MODE
    .byte >(LinkDummySpell2 - 1)
    .byte >(LinkDummySpell2 - 1)
.else
    .byte >(ArcadeCast2 - 1)
    .byte >(ArcadeTick2 - 1)
.endif
    .byte >(SpellMenuInit2 - 1)
    .byte >(SpellMenuAttrSave2 - 1)
    .byte >(SpellMenuDraw2 - 1)
    .byte >(SpellMenuInput2 - 1)
    .byte >(SpellMenuRestore2 - 1)
    .byte >(ArcadeSideViewInit2 - 1)
.ifdef LINK_MODE
    .byte >(LinkDummySpell2 - 1)
    .byte >(LinkDummySpell2 - 1)
.else
    .byte >(ArcadeDoubleXp2 - 1)
    .byte >(ArcadeLuckyDrop2 - 1)
.endif
    .byte >(LevelUpInit2 - 1)

.segment "BANK1_SOULS"
; Populate Level-Up Pane template rows $789A..$7917 (9x14 bytes: $CC, 12x$F4, $CC;
; $D0 at $78C8, $78D6, $78E4), replacing vanilla $A347 copy from $9CB4..$9D31.
LevelUpInit2:
    ldx #$00
@row:
    lda #$CC
    sta $789A,x
    inx
    ldy #12
    lda #$F4
@mid:
    sta $789A,x
    inx
    dey
    bne @mid
    lda #$CC
    sta $789A,x
    inx
    cpx #(9 * 14)
    bcc @row
    lda #$D0
    sta $78C8
    sta $78D6
    sta $78E4
    jmp $FFC5

.segment "BANK1"
.ifdef LINK_MODE
LinkDummySpell2:
    jmp $FFC5
.else
AxeSpinAttr:
    .byte $01, $41, $C1, $81 ; 0 -> 90 -> 180 -> 270 deg clockwise spin, palette 1

; Return A = BARREL baseline CHR pair ($90 W0/3/5, $8C W4, $6C towns) and Y = spinning OAM attr.
AxeSpriteSetup1:
    lda $12
    lsr
    lsr
    and #$03
    tax
    ldy AxeSpinAttr,x
    ldx $0707
    lda BarrelBaseTbl1,x
    rts
BarrelBaseTbl1:
    .byte $90, $6C, $6C, $90, $8C, $90 ; worlds 0..5

.segment "BANK1_SOULS"
; Draw 16x16 rolling barrel at world ($00/$01, $02) into OAM $0200+$05 (left) and +4 (right).
; Uses a 4-phase Gray-code V-flip across left/right halves for 90-degree rolling motion,
; alternating wobble ($80 non-town / $82 town) on phases 0/2 (top-heavy / bottom-heavy)
; with baseline ($7E / $68) on phases 1/3.
; Bit 5 of $07 ($20) sets behind-background priority (used when sinking in palace lava).
DrawBarrel1:
    lda $07
    and #$20
    sta $07
    jsr AxeSpriteSetup1     ; A = $7E (non-town) or $68 (town)
    sta $04
    lda $12
    bit $06                 ; sign bit of barrel VX ($02 = right, $FE = left)
    bpl @phase_ok
    eor #$0C                ; reverse spin direction when rolling left
@phase_ok:
    pha
    and #$04
    bne @tile_ok            ; phases 1/3 ($04/$0C): baseline ($7E / $68)
    lda $04
    cmp #$6C
    bne @wobble_sv
    lda #$82                ; town wobble tile
    bne @set_tile
@wobble_sv:
    clc
    adc #$02                ; non-town wobble tile: baseline + 2 ($92 W0/3/5, $8E W4)
@set_tile:
    sta $04
@tile_ok:
    pla
    pha
    ldy #$01                ; left half: V-flip = bit 3 of phase
    and #$08
    beq @left_draw
    ldy #$81
@left_draw:
    tya
    ora $07
    tay
    lda $04
    ldx $05
    jsr DrawScreenSprite2
    lda $00
    clc
    adc #$08
    sta $00
    bcc :+
    inc $01
:   pla
    and #$0C                ; right half: H-flip + V-flip = (bit 2 XOR bit 3)
    beq @r_nov
    cmp #$0C
    beq @r_nov
    ldy #$C1
    bne @r_draw
@r_nov:
    ldy #$41
@r_draw:
    tya
    ora $07
    tay
    lda $05
    clc
    adc #$04
    tax
    lda $04
    jmp DrawScreenSprite2
.endif

.segment "BANK1_TAIL"
ArcadeSideViewInit2:
.ifdef LINK_MODE
    lda #$00
    sta SPELL_MENU_ACTIVE
    lda #>(ApplyBarbaPalRoom12 - 1)
    pha
    lda #<(ApplyBarbaPalRoom12 - 1)
    pha
    lda #$0C
    jmp $FFCC
.else
    jmp ArcadeSideViewInitFull2
.endif

.ifndef LINK_MODE
; Towns ($0707 = 1, 2) never drop items. Vanilla towns had no kills; Barba's burns,
; STAR and spells do, and a town P-bag's tile $72 is the combo "4" glyph in R3 bank 182.
; Returns to ArcadeLuckyDrop2 outside towns; in towns it leaves $01 = 0 (!= 6, so $E89F
; skips the drop) without counting the kill or spending a LUCKY charge.
TownNoDrop1:
    ldx $0707
    dex
    cpx #$02
    bcs @not_town
    pla
    pla
    lda #$00
    sta $01
    jmp $FFC5
@not_town:
    rts

.segment "BANK1_SOULS"
ArcadeSideViewInitFull2:
    lda #$00
    ldx #$1F
:   sta $6680,x
    dex
    bpl :-
    ldx #$11
:   sta $66D4,x             ; ARCADE_DECOY_POP, ARCADE_BARREL_STAGE, BARREL1_*, BARREL2_*
    dex
    bpl :-
    ldx #$04
:   sta $66F8,x             ; BARREL2_FALL/STAGE, BARREL_BURST_*
    dex
    bpl :-
.ifdef WALDO_PORTAL
    sta DOWNSTAB_HAT_WANT
.endif
    lda #>(ApplyBarbaPalRoom12 - 1)
    pha
    lda #<(ApplyBarbaPalRoom12 - 1)
    pha
    lda #$0C
    jmp $FFCC

.segment "BANK1_PAD2"
ArcadeDoubleXp2:
    lda #>(ArcadeXpTickBank2 - 1)
    pha
    lda #<(ArcadeXpTickBank2 - 1)
    pha
    lda #$02
    jmp $FFCC

.segment "BANK2_SMOKE"
; Drain $0755:$0756 into $0775:$0776 by a random 7..14 step per tick (1 when < step),
; doubling the awarded XP when DOUBLE (ARCADE_ACTIVE_LO bit 2) is active.
ArcadeXpTickBank2:
    lda $051B
    and #$07
    clc
    adc #$07                ; random step 7..14 (avg 10.5) so ones digit moves
    ldx $0755
    bne @have_step
    cmp $0756
    bcc @have_step
    beq @have_step
    lda #$01
@have_step:
    sta $00
    lda $0756
    sec
    sbc $00
    sta $0756
    bcs :+
    dec $0755
:
    lda ARCADE_ACTIVE_LO
    and #$04
    beq @norm
    asl $00
    bcc @norm
    inc $0775
@norm:
    lda $0776
    clc
    adc $00
    sta $0776
    bcc :+
    inc $0775
:
    jmp $FFC5

.segment "BANK1_SPELLS"
; LUCKY: force next 3 enemy kills to drop a random XP P-Bag ($8A/$8B/$8C) or Jar ($90/$91).
; 16-entry table: 5x 50-XP ($8A), 2x 100-XP ($8B), 1x 200-XP ($8C), 7x Blue Jar ($90), 1x Red Jar ($91).
LuckyDropTbl:
    .byte $8A, $90, $8A, $90, $8B, $90, $8A, $90
    .byte $8A, $90, $8B, $90, $8A, $90, $8C, $91

ArcadeLuckyDrop2:
    jsr TownNoDrop1         ; no item drops in towns (returns only outside towns)
    jsr SerpentFangHeal1    ; Barba Snake reward: heal +4 HP per non-town kill
    lda ARCADE_LUCKY_CNT
    beq @norm
    dec ARCADE_LUCKY_CNT
    bne :+
    lda ARCADE_ACTIVE_LO
    and #$7F
    sta ARCADE_ACTIVE_LO
:
    ldx $10
    lda $051B,x
    eor $12
    and #$0F
    tay
    lda LuckyDropTbl,y
    sta $048E,x
    lda $0414,x
    ora #$80                ; set bit 7 so $DDEF (BMI $DE20) spawns the drop instead of XP
    sta $0414,x
    lda #$00                ; != 6 so $E89F branches to $E8BF
    sta $01
    jmp $FFC5
@norm:
    tya
    tax
    inc $05DE,x
    lda $05DE,x
    sta $01
    jmp $FFC5

.segment "BANK2_SMOKE"

; HEAVY: double attack/breath damage ($C2,x -= $E66C,y twice).
; Entry: $00 = enemy slot (X), $01 = damage table index (Y).
; Exit: $01 = clamped remaining HP (0 if dead or underflowed).
ArcadeHeavyDmgBank2:
    ldx $00
    ldy $01
    lda $C2,x
    sec
    sbc $E66C,y
    bcc @zero
    sta $01
    lda ARCADE_ACTIVE_HI
    and #$02
    beq @keep_first
    lda $01
    sec
    sbc $E66C,y
    bcs @store
@zero:
    lda #$00
    beq @store
@keep_first:
    lda $01
@store:
    sta $C2,x
    sta $01
    jmp $FFC5

.segment "BANK1"
; Active Arcade spells (1 = active, 0 = archived post-2.0: mm2/BLADE, zelda/CLOCK, mtpo/HEAVY)
ArcadeSpellActiveTbl:
    .byte 1, 1, 1, 1, 1, 1, 0, 1, 0, 0

ArcadeActiveCheck1:
    stx $0F
    tax
    lda ArcadeSpellActiveTbl,x
    bne @ok
    ldx $0F
    pla
    pla
    lda #$00
    rts
@ok:
    txa
    ldx $0F
    cmp #$00
    rts

; Serpent Fang (Barba Snake reward $63BB): restore +4 HP on non-town enemy kill. Preserves Y.
SerpentFangHeal1:
    lda $63BB
    beq @done
    lda $0784
    asl
    asl
    asl
    asl
    asl
    sec
    sbc #$01
    sta $0F
    lda $0774
    clc
    adc #$04
    bcs @cap
    cmp $0F
    bcc @store
@cap:
    lda $0F
@store:
    sta $0774
@done:
    rts
.endif ; !LINK_MODE

.segment "BANK1_SPELLS"

; Check if spell Y (0..17) is owned. Returns A != 0 (Z=0) if owned, A = 0 (Z=1) if not.
; Preserves X and Y.
CheckSpellOwned2:
.ifdef LINK_MODE
    lda $077B,y
    rts
.else
    cpy #$08
    bcs @arcade
    lda $077B,y
    rts
@arcade:
    tya
    sec
    sbc #$08
    jsr ArcadeActiveCheck1
    beq @waldo
    cmp #$06
    bcs @upper
    stx $0F
    tax
    lda $63B0,x             ; $63B1..$63B5 = f13, feud, dk, smb, duck
    ldx $0F
    jmp @chk_one
@upper:
    stx $0F
    tax
    lda $63B1,x             ; $63B7..$63BA = mm2, wheel, zelda, mtpo (X=6..9 -> $63B7..$63BA)
    ldx $0F
@chk_one:
    ora #$00
    bne @owned
    lda #$00
    rts
@waldo:
    lda $648B               ; WALDO_HAT
    cmp #$57
    beq @owned
    lda #$00
    rts
@owned:
    lda #$01
    rts
.endif

.ifndef LINK_MODE
; Y = $0749 (8..17). Check ownership + magic cost, activate spell if affordable.
ArcadeCast2:
    cpy #$0D                ; pressing Select on active LOCK cycles its target
    bne @check_recast
    lda ARCADE_ACTIVE_LO
    and #$20
    beq @check_recast
    lda #>(CycleLockTarget8 - 1)
    pha
    lda #<(CycleLockTarget8 - 1)
    pha
    lda #$08
    jmp $FFCC
@check_recast:
    cpy #$0B                ; 11 = BARREL allows multiple casts in same room
    beq @chk_own
    iny
    cpy $074A
    bne :+
    jmp @done
:
    dey
@chk_own:
    jsr CheckSpellOwned2
    bne :+
    jmp @done
:
    cpy #$0B                ; BARREL: require a free slot if BARREL is already active
    bne @cost_chk
    lda ARCADE_ACTIVE_LO
    and #$08
    beq @cost_chk
    lda ARCADE_BARREL_TMR
    beq @cost_chk
    lda BARREL1_TMR
    beq @cost_chk
    lda BARREL2_TMR
    beq @cost_chk
    jmp @done
@cost_chk:
    lda $0778               ; Magic Level (1..8)
    beq :+
    sec
    sbc #$01
    cmp #$08
    bcc :+
    lda #$07
:
    sta $00
    tya
    sec
    sbc #$08
    asl
    asl
    asl
    clc
    adc $00
    tax
    lda $0773               ; current magic
    sec
    sbc ArcadeSpellCostTbl,x
    bcs @afford
    cmp #$FF
    beq :+
    lda #>(LowMpFizzle10 - 1)
    pha
    lda #<(LowMpFizzle10 - 1)
    pha
    lda #$0A
    jmp $FFCC
:
    lda #$00
@afford:
    sta $0773
    cpy #$0B                ; BARREL preserves existing barrels when already active
    bne @clear_other
    lda ARCADE_ACTIVE_LO
    and #$08
    bne @skip_clear
@clear_other:
    lda ARCADE_ACTIVE_LO
    and #$20
    beq :+
    tya
    pha
    jsr ReleaseLock2        ; LOCK ends: captured shots fly straight again
    pla
    tay
:   jsr ClearArcadeActive2  ; single-active-Arcade-spell exclusivity
@skip_clear:
    tya
    sec
    sbc #$08
    cmp #$08
    bcs @hi_bit
    tax
    lda SpellBitMask2,x
    ora ARCADE_ACTIVE_LO
    sta ARCADE_ACTIVE_LO
    jmp @cast_fx
@hi_bit:
    sec
    sbc #$08
    tax
    lda SpellBitMask2,x
    ora ARCADE_ACTIVE_HI
    sta ARCADE_ACTIVE_HI
@cast_fx:
    iny
    cpy #$0C                ; BARREL allows repeated casts in the same room
    beq :+
    sty $074A               ; prevent re-cast in same room
:   lda $074F
    ora #$80
    sta $074F
    lda #$20
    cpy #$0E
    bcc :+
    ora #$80                ; decor flash for higher-tier spells
:
    sta $074B
    lda #$04
    sta $EC                 ; magic cast SFX
    ; One-shot spell cast initialization (Y = spell + 1 = 9..18)
    cpy #$09                ; 8 = DECOY -> Y=9
    bne @chk_axe
    lda #240                ; 4.0s total: 1s quiet + 3..2..1 + boom
    sta ARCADE_DECOY_TMR
    lda $4D
    sta ARCADE_DECOY_XLO
    lda $3B
    sta ARCADE_DECOY_XHI
    lda $29
    sta ARCADE_DECOY_Y
    lda #$00
    sta ARCADE_DECOY_POP
    ldx $9F
    cpx #$01
    bne :+
    lda #$40
:   sta ARCADE_DECOY_DIR
    lda #$00
    sta ARCADE_DECOY_SINK
    lda $0707
    cmp #$03
    bcc @done
    lda $0479
    bne @done
    lda LAVA_CONTACT
    beq @done
    lda #$10
    sta ARCADE_DECOY_SINK
    jmp @done
@chk_axe:
    cpy #$0A                ; 9 = AXE -> Y=10
    bne @chk_barrel
    jsr LaunchAxe2
    jmp @done
@chk_barrel:
    cpy #$0C                ; 11 = BARREL -> Y=12
    bne @chk_lock
    lda #>(@done - 1)
    pha
    lda #<(@done - 1)
    pha
    lda #>(SpawnBarrel8 - 1)
    pha
    lda #<(SpawnBarrel8 - 1)
    pha
    lda #$08
    jmp $FFCC
@chk_lock:
    cpy #$0E                ; 13 = LOCK -> Y=14
    bne @chk_lucky
    jsr AcquireLockTarget2
    jmp @done
@chk_lucky:
    cpy #$10                ; 15 = LUCKY -> Y=16
    bne @chk_clock
    lda #$03
    sta ARCADE_LUCKY_CNT
    jmp @done
@chk_clock:
    cpy #$11                ; 16 = CLOCK -> Y=17 ($11)
    bne @chk_star
    lda #$FF
    sta ARCADE_CLOCK_TMR
    ldx #$05
@snap_loop:
    lda $4E,x
    sta ARCADE_CLOCK_XY,x
    lda $3C,x
    sta ARCADE_CLOCK_XY+6,x
    lda $2A,x
    sta ARCADE_CLOCK_XY+12,x
    dex
    bpl @snap_loop
    bmi @done
@chk_star:
    cpy #$0D                ; 12 = STAR -> Y=13 ($0D)
    bne @done
    lda #$FF
    sta ARCADE_STAR_TMR
@done:
    jmp $FFC5

; Active per-frame tick for spells 8..17 (fast bitmask early-out per spell).
ArcadeTick2:
    ; Enemy face target X+8 for the fixed-bank $DC93 patch (DECOY while it is
    ; out, else Barba). Runs before the enemy loop, so the native face-Barba
    ; check stays a plain WRAM read instead of a far call per enemy.
    lda ARCADE_ACTIVE_LO
    lsr
    lda $4D
    ldx $3B
    bcc :+
    lda ARCADE_DECOY_XLO
    ldx ARCADE_DECOY_XHI
:   clc
    adc #$08
    sta DECOY_TGT_LO
    bcc :+
    inx
:   stx DECOY_TGT_HI
    lda ARCADE_ACTIVE_LO
    and #$7B                ; ticking spells only (DECOY, AXE, BARREL, STAR, LOCK, BLADE)
    ora ARCADE_BARREL_BURST
    bne ArcadeSpellTick2
    lda ARCADE_ACTIVE_HI
    and #$01                ; ticking spell only (CLOCK)
    bne ArcadeSpellTick2
    jmp $FFC5
ArcadeSpellTick2:           ; spell ticks (perf_arcade_spells counts entries here)
    lda ARCADE_ACTIVE_HI
    and #$01
    beq @clock_done
    lda ARCADE_CLOCK_TMR
    beq @clock_clr
    dec ARCADE_CLOCK_TMR
    bne @clock_step
@clock_clr:
    lda ARCADE_ACTIVE_HI
    and #$FE
    sta ARCADE_ACTIVE_HI
    jmp @clock_done
@clock_step:
    lda $0728
    bne @clock_done
    ldx #$05
@clk_loop:
    lda $B6,x
    cmp #$01
    bne @clk_next
    lda $040E,x
    bne @clk_next           ; allow hit knockback
    lda ARCADE_CLOCK_XY,x
    sta $4E,x
    lda ARCADE_CLOCK_XY+6,x
    sta $3C,x
    lda ARCADE_CLOCK_XY+12,x
    sta $2A,x
    lda #$00
    sta $71,x
    sta $057E,x
@clk_next:
    dex
    bpl @clk_loop
@clock_done:
    lda ARCADE_ACTIVE_LO
    and #$10
    bne :+
    jmp @star_done
:
    lda ARCADE_STAR_TMR
    beq @star_expire
    dec ARCADE_STAR_TMR
    bne @star_active
@star_expire:
    ; STAR expired: restore Barba's selected palette and clear active bit
    lda #>(ApplyBarbaPalStar12 - 1)
    pha
    lda #<(ApplyBarbaPalStar12 - 1)
    pha
    lda #$0C
    jmp $FFCC
@star_active:
    lda #$02
    sta $050C               ; contact invincibility
    lda $12
    lsr
    lsr
    and #$03
    tax
    lda StarLinePal2,x
    sta $69D2
    lda StarBodyPal2,x
    sta $69D8
    ; STAR touch-kill on non-boss enemies ($0728 == 0)
    lda $0728
    bne @star_done
    ldx #$05
@star_loop:
    ldy $B6,x
    dey
    bne @star_next
    lda $A1,x
    cmp #$02
    bcc @star_next
    cmp #$23
    beq @star_next
    asl
    tay
    lda $6E65,y
    ora $6E66,y
    beq @star_next
    ; Vertical overlap: |enemyY - playerY| < $24
    lda $2A,x
    sec
    sbc $29
    clc
    adc #$18
    cmp #$36
    bcs @star_next
    ; Horizontal overlap: |enemyX - playerX| < $18 (16-bit safe)
    lda $4E,x
    clc
    adc #$10
    tay
    lda $3C,x
    adc #$00
    pha
    tya
    sec
    sbc $4D
    tay
    pla
    sbc $3B
    bne @star_next
    tya
    cmp #$20
    bcs @star_next
    stx $10
    lda #$10
    sta $ED
    lda #$00
    sta $C2,x
    jsr $E880
    ldx $10
@star_next:
    dex
    bpl @star_loop
@star_done:
StarPalRet1:
    lda ARCADE_ACTIVE_LO
    and #$40                ; BLADE active?
    beq @no_blade_pal
    lda ARCADE_STAR_TMR
    bne @no_blade_pal
    lda BARBA_GEAR
    and #$03
    cmp #$03                ; Mega Helmet equipped?
    bne @no_blade_pal
    lda #$12                ; Mega Man cobalt blue
    sta $69D2
    lda #$21                ; Mega Man cyan
    sta $69D8
@no_blade_pal:
    lda ARCADE_ACTIVE_LO
    and #$01
    beq :+
    jsr TickDecoy2
:
    lda ARCADE_ACTIVE_LO
    and #$02
    beq :+
    jsr TickAxe2
:
    lda ARCADE_ACTIVE_LO
    and #$08
    beq :+
    jsr TickBarrel2
:
    lda ARCADE_BARREL_BURST
    beq :+
    jsr TickBarrelBurst2
:
    lda ARCADE_ACTIVE_LO
    and #$20
    beq :+
    jsr TickLock2
:
    lda ARCADE_ACTIVE_LO
    and #$40
    beq :+
    jsr TickBlade2
:
    jmp $FFC5

LaunchAxe2:
    lda #$3C
    sta ARCADE_AXE_TMR
    lda $4D
    sta ARCADE_AXE_XLO
    lda $3B
    sta ARCADE_AXE_XHI
    lda $29
    sta ARCADE_AXE_Y
    lda #$02
    ldx $9F
    cpx #$01
    beq :+
    lda #$FE
:
    sta ARCADE_AXE_VX
    lda #$FC                ; -4 px/frame initial upward arc
    sta ARCADE_AXE_VY
    lda #$00
    sta ARCADE_AXE_YSUB
    rts

AcquireLockTarget2:
    lda #$00                ; TickLock8 picks the closest valid target
    sta ARCADE_LOCK_SLOT
    rts

ReleaseLock2:
    lda #>(@ret - 1)
    pha
    lda #<(@ret - 1)
    pha
    lda #>(LockReleaseFar8 - 1)
    pha
    lda #<(LockReleaseFar8 - 1)
    pha
    lda #$08
    jmp $FFCC
@ret:
    rts

; Z=0 if slot X can be hit by a spell projectile or blast. Preserves X.
.segment "BANK1_SOULS"
CheckSpellTarget2:
    lda $B6,x
    cmp #$01
    bne @invalid
    lda $040E,x
    bne @invalid
    lda $C2,x               ; 0-HP actors (elevators, doors, crystals, villagers, signs)
    beq @invalid
    lda $A1,x
    cmp #$02
    bcc @invalid
    cmp #$23
    beq @invalid
    cmp #$28
    bcs @invalid
    tay
    lda $6E41,y             ; non-sword-hittable objects
    and #$10
    bne @invalid
    tya
    cmp #$20                ; Rebonack: invincible when riderless horse ($81 != 0)
    bne :+
    lda $81,x
    bne @invalid
    beq @chk_draw
:   cmp #$21                ; Lava Link: submerged/intro ($AF >= 0)
    bne :+
    lda $AF,x
    bpl @invalid
    bmi @chk_draw
:   cmp #$22                ; Carock (world 4) & Thunderbird (world 5): spell/reflect-only
    bne :+
    lda $0707
    cmp #$04
    bcs @invalid
:   cmp #$17                ; Great Palace Big Bubble ($0769 == 5)
    bne @chk_draw
    lda $0769
    cmp #$05
    beq @invalid
@chk_draw:
    tya
    asl
    tay
    lda $6E65,y
    ora $6E66,y
    rts
@invalid:
    lda #$00
    rts
.segment "BANK1_SPELLS"

; Check overlap between ($00=Xlo, $01=Xhi, $02=Y) and enemy slot X (0..5).
; Returns Carry=1 on hit, Carry=0 on miss. Preserves X.
; The cheap box test runs first; the target-table lookup only runs on an overlap.
CheckBoxOverlap2:
    lda $B6,x
    cmp #$01
    bne @miss
    ; Vertical offsets -16..+19
    lda $2A,x
    sec
    sbc $02
    clc
    adc #$10
    cmp #$24
    bcs @miss
    ; 16-bit horizontal offsets -16..+15
    lda $4E,x
    clc
    adc #$10
    tay
    lda $3C,x
    adc #$00
    pha
    tya
    sec
    sbc $00
    tay
    pla
    sbc $01
    bne @miss
    tya
    cmp #$20
    bcs @miss
    jsr CheckSpellTarget2
    beq @miss
    sec
    rts
@miss:
    clc
    rts

DECOY_BLAST_HALF_WIDTH = 48
DECOY_BLAST_ABOVE = 36
DECOY_BLAST_BELOW = 58

; Returns Carry=0 on hit, Carry=1 on miss. Preserves X.
CheckDecoyBlast2:
    jsr CheckSpellTarget2
    beq @miss
    lda ARCADE_DECOY_Y
    clc
    adc ARCADE_DECOY_SINK
    sta $02                 ; chest row, including the cast-time lava offset
    lda $2A,x
    sec
    sbc $02
    bcc @above
    cmp #DECOY_BLAST_BELOW+1
    bcs @miss
    bcc @horizontal
@above:
    cmp #256-DECOY_BLAST_ABOVE
    bcc @miss
@horizontal:
    ; Recompute the left edge for each target. The native death path uses $01
    ; for its item-drop count, so it cannot hold the edge across hits.
    sec
    lda ARCADE_DECOY_XLO
    sbc #DECOY_BLAST_HALF_WIDTH
    sta $00
    lda ARCADE_DECOY_XHI
    sbc #$00
    sta $01
    sec
    lda $4E,x
    sbc $00
    tay
    lda $3C,x
    sbc $01
    bne @miss
    cpy #2*DECOY_BLAST_HALF_WIDTH
    rts
@miss:
    sec
    rts

; Deal A damage to enemy slot X (0..5), triggering $E880 death if HP <= 0.
; Preserves X.
HurtEnemyFromSpell2:
    sta $03
    lda #$30
    sta $040E,x
    lda #$10
    sta $ED
    lda $C2,x
    sec
    sbc $03
    beq @kill
    bcs @alive
@kill:
    lda #$00
    sta $C2,x
    stx $10
    jsr $E880
    ldx $10
    rts
@alive:
    sta $C2,x
    rts

; Draw 8x16 sprite at world ($00/$01, $02) into OAM $0200+X.
; Inputs: A = tile, Y = attr, X = OAM byte offset.
DrawScreenSprite2:
    pha
    lda $00
    sec
    sbc $072C
    sta $03                 ; screen X
    lda $01
    sbc $072A
    bne @hide
    lda $02
    sta $0200,x
    pla
    sta $0201,x
    tya
    sta $0202,x
    lda $03
    sta $0203,x
    rts
@hide:
    pla
    lda #$F8
    sta $0200,x
    rts

TickDecoy2:
    lda ARCADE_DECOY_TMR
    beq @detonate
    dec ARCADE_DECOY_TMR
    beq @detonate
    rts
@detonate:
    lda #$00
    sta ARCADE_DECOY_TMR
    lda #16
    sta ARCADE_DECOY_POP
    lda ARCADE_ACTIVE_LO
    and #$FE
    sta ARCADE_ACTIVE_LO
    ldx #$05
@blast:
    jsr CheckDecoyBlast2
    bcs @bnext
    lda #$0C
    jsr HurtEnemyFromSpell2
@bnext:
    dex
    bpl @blast
    lda #DECOY_BLAST_START
    sta SPLAT_TIMER
    rts

TickAxe2:
    lda ARCADE_AXE_TMR
    bne @move
    lda $F5
    and #$40                ; B button launches new axe when ready
    bne :+
    rts
:
    jsr LaunchAxe2
@move:
    dec ARCADE_AXE_TMR
    bne @alive
    lda #$F8
    sta $02E4
    rts
@alive:
    ; X += VX (signed)
    lda ARCADE_AXE_VX
    bpl @pos_x
    clc
    adc ARCADE_AXE_XLO
    sta ARCADE_AXE_XLO
    bcs @y_step
    dec ARCADE_AXE_XHI
    jmp @y_step
@pos_x:
    clc
    adc ARCADE_AXE_XLO
    sta ARCADE_AXE_XLO
    bcc @y_step
    inc ARCADE_AXE_XHI
@y_step:
    lda ARCADE_AXE_Y
    clc
    adc ARCADE_AXE_VY
    sta ARCADE_AXE_Y
    lda ARCADE_AXE_YSUB
    clc
    adc #$40
    sta ARCADE_AXE_YSUB
    bcc @draw
    inc ARCADE_AXE_VY
@draw:
    lda ARCADE_AXE_XLO
    sta $00
    lda ARCADE_AXE_XHI
    sta $01
    lda ARCADE_AXE_Y
    sta $02
    jsr AxeSpriteSetup1
    ldx #$E4
    jsr DrawScreenSprite2
    ldx #$05
@hit:
    jsr CheckBoxOverlap2
    bcc @hnext
    lda #$08
    jsr HurtEnemyFromSpell2
@hnext:
    dex
    bpl @hit
@done:
    rts

.segment "BANK1_SOULS"
TickBarrelBurst2:
    lda #>(@ret - 1)
    pha
    lda #<(@ret - 1)
    pha
    lda #>(TickBarrelBurst8 - 1)
    pha
    lda #<(TickBarrelBurst8 - 1)
    pha
    lda #$08
    jmp $FFCC
@ret:
    rts

TickBarrel2:
    ldx #$D8
    lda ARCADE_BARREL_TMR
    beq @hide0
    lda #$00
    jsr @do_slot
    jmp @slot1
@hide0:
    jsr @hide_oam
@slot1:
    ldx #$E0
    lda BARREL1_TMR
    beq @hide1
    lda #$01
    jsr @do_slot
    jmp @slot2
@hide1:
    jsr @hide_oam
@slot2:
    ldx #$E8
    lda BARREL2_TMR
    beq @hide2
    lda #$02
    jsr @do_slot
    jmp @chk_active
@hide2:
    jsr @hide_oam
@chk_active:
    lda ARCADE_BARREL_TMR
    ora BARREL1_TMR
    ora BARREL2_TMR
    bne @all_done
    lda ARCADE_ACTIVE_LO
    and #$F7
    sta ARCADE_ACTIVE_LO
@all_done:
    rts
@hide_oam:
    lda #$F8
    sta $0200,x
    sta $0204,x
    rts
@do_slot:
    tay                     ; Y = slot (0..2)
    txa
    pha                     ; preserve OAM base ($D8, $E0, $E8) across CheckBarrelWall8
    jsr @call_step8
    pla
    sta $05
    lda $07
    bne @alive
    ldx $05
    lda #$F8
    sta $0200,x
    sta $0204,x
    rts
@call_step8:
    lda #>(TickBarrelStep8 - 1)
    pha
    lda #<(TickBarrelStep8 - 1)
    pha
    lda #$08
    jmp $FFCC
@alive:
    jsr DrawBarrel1
    ldx #$05
@hit:
    jsr CheckBoxOverlap2
    bcc @hnext
    lda #$08
    jsr HurtEnemyFromSpell2
@hnext:
    dex
    bpl @hit
    rts

.segment "BANK1_SPELLS"
TickLock2:
    lda #>(@ret - 1)
    pha
    lda #<(@ret - 1)
    pha
    lda #>(TickLock8 - 1)
    pha
    lda #<(TickLock8 - 1)
    pha
    lda #$08
    jmp $FFCC
@ret:
    lsr $00                 ; C = 1 if wall hit, 0 otherwise
    rts

TickBlade2:
    lda ARCADE_ACTIVE_LO
    and #$40
    beq @done
    ; 8-way D-pad steering on active fireballs (Y=0..1)
    ldy #$01
@bloop:
    lda $8D,y
    cmp #$01
    bne @bnext
    lda $F7
    and #$08                ; Up held
    beq @chk_dn
    lda $36,y
    sec
    sbc #$04
    sta $36,y
@chk_dn:
    lda $F7
    and #$04                ; Down held
    beq @bnext
    lda $36,y
    clc
    adc #$04
    sta $36,y
@bnext:
    dey
    bpl @bloop
@done:
    rts

StarLinePal2:
    .byte $16,$21,$2A,$14
StarBodyPal2:
    .byte $27,$37,$28,$24
.endif ; !LINK_MODE

.segment "BANK1"
; Ensure $0749 points to an owned spell on menu open.
SpellMenuInit2:
    ldy $0749
.ifdef LINK_MODE
    cpy #$08
.else
    cpy #$12
.endif
    bcs @scan
    jsr CheckSpellOwned2
    bne @ok
@scan:
    ldy #$00
@loop:
    jsr CheckSpellOwned2
    bne @set
    iny
.ifdef LINK_MODE
    cpy #$08
.else
    cpy #$12
.endif
    bcc @loop
    ldy #$00
@set:
    sty $0749
@ok:
    lda $0749
    sta SPELL_OLD_SEL
    lda #$00
    sta SPELL_GEAR_SEL
    sta SPELL_ATTR_NEXT     ; ArcadeTownChr8 reads the live attribute rows from 0
    sta SPELL_ATTR_TMP      ; SpellMenuDraw2 wait counter
.ifdef WALDO_PORTAL
    jmp CardModeInit2       ; Barba's Arcade: SPELL_MENU_ACTIVE = 3 (player card)
.else
    jmp $FFC5
.endif

.segment "BANK1_SPELLS"

; Compute left-edge metatile X ($01 = px & $F0, $00 = page), start col ($06 = 0..31),
; and nametable base ($07 = $20 or $24) for the 2-column pause box.
BoxOrigin2:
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
    sta $07                 ; nt base ($20 or $24)
    lda $01
    lsr
    lsr
    lsr
    sta $06                 ; start col (0..31)
    rts

.ifndef LINK_MODE
; Save 6x7 room attribute bytes covering the 13-metatile x 10-metatile box into SPELL_ATTR_BUF.
.segment "BANK1_SOULS"
; C=1 in Barba's Arcade once ArcadeTownChr8 has read at least one live
; attribute row for this pause (A = rows read, 1..6).
ArcadeAttrStarted2:
    jsr ArcadeRoom2
    bcc ArcadeRoomRet2
    lda SPELL_ATTR_NEXT
    beq ArcadeRoomNo2
    rts                     ; C=1

; C=1 in Barba's Arcade (Rauru rooms $1C / $2A).
ArcadeRoom2:
    lda $0561
    cmp #$1C
    beq :+
    cmp #$2A
    bne ArcadeRoomNo2
:
    lda $056B
    bne ArcadeRoomNo2
    lda $0707
    cmp #$01
    beq ArcadeRoomRet2      ; C=1
ArcadeRoomNo2:
    clc
ArcadeRoomRet2:
    rts

.ifdef WALDO_PORTAL
; Tail of SpellMenuInit2: the Arcade pause shows the player card instead,
; after CardSnap8 (bank 8) copies the portal slots into WRAM.
CardModeInit2:
    jsr ArcadeRoom2
    bcs :+
    jmp $FFC5
:   inc SPELL_MENU_ACTIVE   ; 2 -> 3
    lda #>(CardSnap8 - 1)
    pha
    lda #<(CardSnap8 - 1)
    pha
    lda #$08
    jmp $FFCC

; Player card row (A = box row) and input live in CARD_BANK; both return
; through $FFCC/$FFC5 to this routine's caller.
CardInputHop2:
    lda #>(CardInput9 - 1)
    pha
    lda #<(CardInput9 - 1)
    .assert <(CardInput9 - 1) <> 0, error, "CardInputHop2 relies on BNE"
    bne CardHop2
CardRowHop2:
    sta $03
    lda #>(CardRow9 - 1)
    pha
    lda #<(CardRow9 - 1)
CardHop2:
    pha
    lda #CARD_BANK_NUM
    jmp $FFCC

; Draw-mode attribute byte A -> A with the stamp's palette-2 quadrants.
CardAttr2:
    sta $0D
    lda SPELL_MENU_ACTIVE
    cmp #$03
    bne @ret
    lda #>(@ret - 1)
    pha
    lda #<(@ret - 1)
    pha
    lda #>(CardAttr9 - 1)
    pha
    lda #<(CardAttr9 - 1)
    bne CardHop2
    .assert <(CardAttr9 - 1) <> 0, error, "CardAttr2 relies on BNE"
@ret:
    lda $0D
    rts
.endif

; C=1 while ArcadeTownChr8 is partway through the six rows.
ArcadeAttrPartial2:
    jsr ArcadeAttrStarted2
    bcc @done
    cmp #SPELL_ATTR_ROWS    ; C=0 while rows remain
    rol                     ; move that into bit 0
    eor #$01
    lsr                     ; C=1 while rows remain
@done:
    rts
.endif
.segment "BANK1_SPELLS"

SpellMenuAttrSave2:
.ifndef LINK_MODE
    ; Opening in Barba's Arcade: ArcadeTownChr8 is reading the live rows from
    ; the PPU on the quiet opening NMIs, so keep them.
    lda $0524
    cmp #$03
    bne @compute
    jsr ArcadeAttrStarted2
    bcc @compute
    jmp $FFC5
.endif
@compute:
    ldx #(SPELL_ATTR_ROWS * SPELL_ATTR_COLS - 1)
    lda #$00
@clr:
    sta SPELL_ATTR_BUF,x
    dex
    bpl @clr
    lda $072C
    clc
    adc #SPELL_BOX_XOFF
    tax
    lda $072A
    adc #$00
    and #$03
    tay
    lda PageBaseLo2,y
    sta $0E
    lda PageBaseHi2,y
    sta $0F
    txa
    and #$E0
    lsr
    lsr
    lsr
    lsr
    tay
    ldx #$00
    lda #SPELL_ATTR_COLS
    sta $00
@col_loop:
    lda #$00
    sta $01
@half_loop:
    lda #$0C
    sta $02
@row_loop:
    jsr @store_bits
    tya
    clc
    adc #$10
    tay
    asl
    asl
    asl
    asl
    bcs @same_attr_row
    txa
    clc
    adc #SPELL_ATTR_COLS
    tax
@same_attr_row:
    dec $02
    bne @row_loop
    tya
    sec
    sbc #$BF
    tay
    and #$0F
    bne @no_screen_wrap
    lda $0E
    clc
    adc #$D0
    sta $0E
    bcc :+
    inc $0F
:
    tya
    sec
    sbc #$10
    tay
@no_screen_wrap:
    txa
    sec
    sbc #(SPELL_ATTR_ROWS * SPELL_ATTR_COLS)
    tax
    lda $01
    eor #$80
    sta $01
    bne @half_loop
    inx
    dec $00
    bne @col_loop
    jmp $FFC5

@store_bits:
    tya
    asl
    asl
    asl
    asl
.ifndef LINK_MODE
    jsr SdMenuAttrBits2
.else
    lda ($0E),y
    and #$C0
.endif
    bcs @bot_row
    asl
    rol
    rol
    bit $01
    bpl @or_attr
    asl
    asl
    jmp @or_attr
@bot_row:
    bit $01
    bmi @or_attr
    lsr
    lsr
@or_attr:
    ora SPELL_ATTR_BUF,x
    sta SPELL_ATTR_BUF,x
    rts

; Emit 1 attribute row (7 bytes) into $0363,y on even $0525 (0,2,...,18).
; Inputs: $0E = 0 (draw: mask box quadrants to palette 00), nonzero (restore room attr).
;         Y = current $0363 offset (updated on return).
; SpellEmitAttrMr2 takes the metatile row (1..10) in A instead.
SpellEmitAttrRow2:
    lda $0525
    lsr
    clc
    adc #$01                ; mr = 1..10
SpellEmitAttrMr2:
    sty $0F
    lsr                     ; A = ar (0..5), Carry = ar_half (0=top, 1=bot)
    sta $02
    lda #$00
    rol
    sta $03                 ; ar_half (0 or 1)
    lda $02
    asl
    asl
    asl
    clc
    adc #$C8
    sta $04                 ; PPU attr low base ($C8, $D0, $D8, $E0, $E8, $F0)
    ldy $02
    lda AttrRowOff7,y
    sta $09                 ; SPELL_ATTR_BUF row base (0, 7, ..., 35)
    lda $072C
    clc
    adc #SPELL_BOX_XOFF
    pha
    lda $072A
    adc #$00
    and #$01
    asl
    asl
    adc #$23
    sta $0A                 ; start_attr_nt ($23 or $27)
    pla
    pha
    and #$10
    sta $0B                 ; is_odd_scroll (0 or $10)
    pla
    lsr
    lsr
    lsr
    lsr
    lsr
    sta $0C                 ; start_attr_col (0..7)
    ldx #$00
    ldy $09
@attr_loop:
    lda #$0F
    sta $05                 ; bottom-half mask
    lda #$F0
    sta $06                 ; top-half mask
    lda $0B
    beq @even_scr
    cpx #$00
    bne @masks_ok
    lda #$3F
    sta $05
    lda #$F3
    bne @set_06
@even_scr:
    cpx #(SPELL_ATTR_COLS - 1)
    bne @masks_ok
    lda #$CF
    sta $05
    lda #$FC
@set_06:
    sta $06
@masks_ok:
    lda $0E
    bne @do_restore
    lda $03
    bne @draw_bot
    lda $06
    bne @apply_draw
@draw_bot:
    lda $05
@apply_draw:
    and SPELL_ATTR_BUF,y
    sta SPELL_ATTR_BUF,y
.ifdef WALDO_PORTAL
    jsr CardAttr2           ; player card stamp: palette 2
.endif
    jmp @store_tmp
@do_restore:
    lda $02
    beq @full_rest
    lda $03
    beq @full_rest
    lda SPELL_ATTR_BUF,y
    and $06
    jmp @store_tmp
@full_rest:
    lda SPELL_ATTR_BUF,y
@store_tmp:
    sta SPELL_ATTR_TMP,x
    iny
    inx
    cpx #SPELL_ATTR_COLS
    bcc @attr_loop
    ldy $0F
    lda #$08
    sec
    sbc $0C                 ; k = 8 - start_attr_col
    cmp #SPELL_ATTR_COLS
    bcc @split_attr
    lda $0A
    sta $0363,y
    iny
    lda $04
    ora $0C
    sta $0363,y
    iny
    lda #SPELL_ATTR_COLS
    sta $0363,y
    iny
    ldx #$00
@s_loop:
    lda SPELL_ATTR_TMP,x
    sta $0363,y
    iny
    inx
    cpx #SPELL_ATTR_COLS
    bcc @s_loop
    rts
@split_attr:
    sta $05                 ; chunk 1 count (1..6)
    lda $0A
    sta $0363,y
    iny
    lda $04
    ora $0C
    sta $0363,y
    iny
    lda $05
    sta $0363,y
    iny
    ldx #$00
@c1_loop:
    lda SPELL_ATTR_TMP,x
    sta $0363,y
    iny
    inx
    dec $05
    bne @c1_loop
    lda $0A
    eor #$04
    sta $0363,y
    iny
    lda $04
    sta $0363,y
    iny
    lda $0C
    sec
    sbc #$01
    sta $0363,y
    iny
@c2_loop:
    lda SPELL_ATTR_TMP,x
    sta $0363,y
    iny
    inx
    cpx #SPELL_ATTR_COLS
    bcc @c2_loop
    rts

; Build 26-tile row buffer at $66A0 (SPELL_ROW_BUF0) for tile row 0..19.
; Input: A = tile row (0..19).
BuildMenuTileRow2:
.ifdef WALDO_PORTAL
    ldx SPELL_MENU_ACTIVE
    cpx #$03
    bne :+
    jmp CardRowHop2
:
.endif
    cmp #$00
    beq @do_split
    cmp #$02
    beq @do_split
    cmp #$0D
    bne :+
@do_split:
    jmp @split_border
:
    cmp #$13
    bne :+
    jmp @bot_border
:
    cmp #$01
    bne :+
    jmp @header
:
    cmp #$0E
    bcc :+
    jmp @tray
:
    ; Spell row = A - 3 (0..9)
    sec
    sbc #$03
    sta $03                 ; row 0..9
    ldx #$00
    lda #$CC
    sta SPELL_ROW_BUF0,x
    inx
    ; Left column spell index = row (0..7; 8..9 blank)
    ldy $03
    cpy #$08
    bcs @left_blank
    jsr CheckSpellOwned2
    beq @left_blank
    lda #$F4
    cpy $0749
    bne :+
    lda #$FA
:
    sta SPELL_ROW_BUF0,x
    inx
    jsr CopyHyruleName7
    lda #$CF
    sta SPELL_ROW_BUF0,x
    inx
    ldy $03
    jsr GetSpellCostDisp2
    jsr FormatCost3
    jmp @mid_sep
@left_blank:
    lda #$F4
    ldy #12
@lbl:
    sta SPELL_ROW_BUF0,x
    inx
    dey
    bne @lbl
@mid_sep:
    lda #$CC
    sta SPELL_ROW_BUF0,x
    inx
.ifdef LINK_MODE
    jsr LinkMenuRightCol2
    jmp @right_end
.else
    ; Right column spell index = row + 8 (8..17)
    lda $03
    clc
    adc #$08
    tay
    jsr CheckSpellOwned2
    beq @right_blank
    lda #$F4
    cpy $0749
    bne :+
    lda #$FA
:
    sta SPELL_ROW_BUF0,x
    inx
    tya
    sec
    sbc #$08
    tay
    jsr CopyArcadeName6
    lda #$CF
    sta SPELL_ROW_BUF0,x
    inx
    lda $03
    clc
    adc #$08
    tay
    jsr GetSpellCostDisp2
    jsr FormatCost3
    jmp @right_end
.endif
@right_blank:
    lda #$F4
    ldy #11
@rbl:
    sta SPELL_ROW_BUF0,x
    inx
    dey
    bne @rbl
@right_end:
    lda #$CC
    sta SPELL_ROW_BUF0,x
    rts

@split_border:
    ldx #$00
    lda #$CA
    sta SPELL_ROW_BUF0,x
    inx
    lda #$CB
    ldy #12
@sb1:
    sta SPELL_ROW_BUF0,x
    inx
    dey
    bne @sb1
    lda #$CA
    sta SPELL_ROW_BUF0,x
    inx
    lda #$CB
    ldy #11
@sb2:
    sta SPELL_ROW_BUF0,x
    inx
    dey
    bne @sb2
    lda #$CA
    sta SPELL_ROW_BUF0,x
    rts

@bot_border:
    ldx #$00
    lda #$CA
    sta SPELL_ROW_BUF0,x
    inx
    lda #$CB
    ldy #24
@bbl:
    sta SPELL_ROW_BUF0,x
    inx
    dey
    bne @bbl
    lda #$CA
    sta SPELL_ROW_BUF0,x
    rts

@header:
    ldx #$00
@hloop:
    lda MenuHeaderRow26,x
    sta SPELL_ROW_BUF0,x
    inx
    cpx #SPELL_BOX_TILES
    bcc @hloop
    rts

@tray:
    sta $03                 ; row 14..18 ($0E..$12)
    ldx #$00
    lda #$CC
    sta SPELL_ROW_BUF0,x
    inx
    lda #$F4
    ldy #24
@tfill:
    sta SPELL_ROW_BUF0,x
    inx
    dey
    bne @tfill
    lda #$CC
    sta SPELL_ROW_BUF0,x
    lda $03
.ifndef LINK_MODE
    cmp #$0E
    bne @chk_15
    jmp DrawGearRow14_1
@chk_15:
    cmp #$0F
    bne @chk_17
    jmp DrawGearRow15_1
@chk_17:
.endif
    cmp #$11
    bne @tray_done
    lda #$96                ; Barba head
    sta SPELL_ROW_BUF0+2
    lda #$FC                ; x mark
    sta SPELL_ROW_BUF0+3
    lda $0700
    and #$0F
    ora #$D0
    sta SPELL_ROW_BUF0+4
    lda #$B9                ; Key icon
    sta SPELL_ROW_BUF0+6
    lda #$FC                ; x mark
    sta SPELL_ROW_BUF0+7
    lda $0793
    and #$0F
    ora #$D0
    sta SPELL_ROW_BUF0+8
    lda #$CD                ; Crystal icon
    sta SPELL_ROW_BUF0+10
    lda #$FC                ; x mark
    sta SPELL_ROW_BUF0+11
    lda $0794
    and #$0F
    ora #$D0
    sta SPELL_ROW_BUF0+12
@tray_done:
    rts

; Copy 7-char Hyrule spell name (Y = 0..7) into SPELL_ROW_BUF0,x..x+6. Advances X by 7.
CopyHyruleName7:
    sty $04
    tya
    asl
    asl
    asl
    sec
    sbc $04
    tay
    lda #$07
    sta $04
@loop:
    lda HyruleSpellNames,y
    sta SPELL_ROW_BUF0,x
    inx
    iny
    dec $04
    bne @loop
    rts

.ifdef LINK_MODE
; Fill right column (11 bytes starting at SPELL_ROW_BUF0+14) for $03 = 0..9:
;   row 1 -> " ATK LV. # " ($0777)
;   row 3 -> " MAG LV. # " ($0778)
;   row 5 -> " LIF LV. # " ($0779)
;   row 8 -> " B-OPTIONS "
LinkMenuRightCol2:
    lda $03
    cmp #$08
    beq @b_opt
    cmp #$01
    beq @atk
    cmp #$03
    beq @mag
    cmp #$05
    beq @lif
    lda #$F4
    ldy #11
@blk:
    sta SPELL_ROW_BUF0,x
    inx
    dey
    bne @blk
    rts
@atk:
    ldy #$00
    lda $0777
    jmp @stat
@mag:
    ldy #11
    lda $0778
    jmp @stat
@lif:
    ldy #22
    lda $0779
@stat:
    and #$0F
    ora #$D0
    pha
    jsr @copy11
    pla
    sta SPELL_ROW_BUF0+23
    rts
@b_opt:
    ldy #33
@copy11:
    lda #11
    sta $04
@cp:
    lda LinkRightRows2,y
    sta SPELL_ROW_BUF0,x
    inx
    iny
    dec $04
    bne @cp
    rts
LinkRightRows2:
    .byte $F4,$DA,$ED,$E4,$F4,$E5,$EF,$CF,$F4,$D0,$F4 ;  ATK LV. 0 
    .byte $F4,$E6,$DA,$E0,$F4,$E5,$EF,$CF,$F4,$D0,$F4 ;  MAG LV. 0 
    .byte $F4,$E5,$E2,$DF,$F4,$E5,$EF,$CF,$F4,$D0,$F4 ;  LIF LV. 0 
    .byte $F4,$DB,$F6,$E8,$E9,$ED,$E2,$E8,$E7,$EC,$F4 ;  B-OPTIONS 
.else
; Copy 6-char Arcade spell name (Y = 0..9) into SPELL_ROW_BUF0,x..x+5. Advances X by 6.
CopyArcadeName6:
    tya
    asl
    sta $04
    asl
    clc
    adc $04                 ; Y * 6
    tay
    lda #$06
    sta $04
@loop:
    lda ArcadeSpellNames,y
    sta SPELL_ROW_BUF0,x
    inx
    iny
    dec $04
    bne @loop
    rts
.endif

; Return displayed MP cost (raw >> 1) for spell Y (0..17) in A. Preserves X and Y.
GetSpellCostDisp2:
    sty $04
    lda $0778               ; Magic Level (1..8)
    beq :+
    sec
    sbc #$01
    cmp #$08
    bcc :+
    lda #$07
:
    sta $05
    tya
    asl
    asl
    asl
    clc
    adc $05
    tay
    lda HyruleSpellCostTbl,y
    lsr
    ldy $04
    rts

; Format A (0..127) into 3 tiles at SPELL_ROW_BUF0,x..x+2 with leading-zero dots ($CF). Advances X by 3.
FormatCost3:
    ldy #$00
    sty $04                 ; nonzero hundreds flag
    cmp #100
    bcc @lt100
    sec
    sbc #100
    inc $04
    ldy #$D1
    bne @put_h
@lt100:
    ldy #$CF
@put_h:
    pha
    tya
    sta SPELL_ROW_BUF0,x
    inx
    pla
    ldy #$00
@tens:
    cmp #10
    bcc @tens_done
    sbc #10
    iny
    bne @tens
@tens_done:
    pha
    tya
    bne @tens_digit
    lda $04
    bne @tens_digit
    lda #$CF
    bne @put_t
@tens_digit:
    tya
    ora #$D0
@put_t:
    sta SPELL_ROW_BUF0,x
    inx
    pla
    ora #$D0
    sta SPELL_ROW_BUF0,x
    inx
    rts

; Emit one 26-tile nametable row from SPELL_ROW_BUF0+$08 into $0363,Y.
; Inputs: $05 = tile row (6..25), $06 = start col (0..31), $07 = nametable base ($20 or $24)
;         $08 = start offset in SPELL_ROW_BUF0 (0 or 26), Y = $0362 offset.
EmitNtRow2:
    lda $05
    lsr
    lsr
    lsr
    clc
    adc $07
    sta $09                 ; nt_hi
    lda $05
    and #$07
    asl
    asl
    asl
    asl
    asl
    ora $06
    sta $0A                 ; nt_lo
    ; Check if col + 26 > 32
    lda #32
    sec
    sbc $06
    cmp #SPELL_BOX_TILES
    bcs @single
    ; Split: first chunk = A bytes, second chunk = 26 - A bytes
    sta $0B                 ; k
    lda $09
    sta $0363,y
    iny
    lda $0A
    sta $0363,y
    iny
    lda $0B
    sta $0363,y
    iny
    ldx $08
@c1:
    lda SPELL_ROW_BUF0,x
    sta $0363,y
    inx
    iny
    dec $0B
    bne @c1
    ; Second chunk at (nt_hi ^ $04), (nt_lo & $E0)
    lda $09
    eor #$04
    sta $0363,y
    iny
    lda $0A
    and #$E0
    sta $0363,y
    iny
    lda $06
    sec
    sbc #(32 - SPELL_BOX_TILES)
    sta $0B
    sta $0363,y
    iny
@c2:
    lda SPELL_ROW_BUF0,x
    sta $0363,y
    inx
    iny
    dec $0B
    bne @c2
    rts
@single:
    lda $09
    sta $0363,y
    iny
    lda $0A
    sta $0363,y
    iny
    lda #SPELL_BOX_TILES
    sta $0363,y
    iny
    ldx $08
    lda #SPELL_BOX_TILES
    sta $0B
@s1:
    lda SPELL_ROW_BUF0,x
    sta $0363,y
    inx
    iny
    dec $0B
    bne @s1
    rts

; Draw 1 tile row $0525 (0..19) of 2-column menu.
SpellMenuDraw2:
.ifndef LINK_MODE
    lda $0525
    bne @draw
    jsr ArcadeAttrPartial2
    bcc @draw
    inc SPELL_ATTR_TMP      ; frames held (SPELL_ATTR_TMP is free until rows emit)
    lda SPELL_ATTR_TMP
    cmp #$0C
    bcs @stop_reading       ; never hold the menu longer than 12 frames
    jmp $FFC5               ; wait a frame for the next live attribute row
@stop_reading:
    lda #SPELL_ATTR_ROWS
    sta SPELL_ATTR_NEXT
.endif
@draw:
    jsr BoxOrigin2
    lda $0525
    jsr BuildMenuTileRow2
    lda $0525
    clc
    adc #$06                ; screen tile row (6..25)
    sta $05
    ldy $0362
    lda #$00
    sta $08
    jsr EmitNtRow2
    lda $0525
    lsr
    bcs @no_attr
    lda #$00
    sta $0E                 ; draw mode (mask to palette 00)
    jsr SpellEmitAttrRow2
@no_attr:
    lda #$FF
    sta $0363,y
    sty $0362
    lda #$01
    sta $0725
    inc $0525
    jmp SpellDrawEnd2

; Restore 1 tile row $0525 (21..0 = screen rows 25..4) from SPELL_ROW_BUF0/1
; prepared by SpellMenuRestore0. Rows 4-5 sit above the box; see SpellRestoreEnd2.
SpellMenuRestore2:
    jsr BoxOrigin2
    lda $0525
    clc
    adc #$04
    sta $05
    lda $0525
    lsr
    lda #$00
    bcc :+
    lda #SPELL_BOX_TILES
:
    sta $08
    ldy $0362
    jsr EmitNtRow2
    lda #$01
    sta $0E                 ; restore mode
    lda $0525
    lsr                     ; metatile row 0..10
    bcs @no_attr
    beq @no_attr            ; rows 4-5: their attribute byte comes back whole with rows 6-7
    jsr SpellEmitAttrMr2
@no_attr:
    lda #$FF
    sta $0363,y
    sty $0362
    lda #$01
    sta $0725
    jmp SpellRestoreEnd2

.segment "BANK1_GEAR2"

; Draw tail: after the last row, the restore starts at row index 21 (screen row 25).
SpellDrawEnd2:
    lda $0525
    cmp #SPELL_BOX_TILE_ROWS
    bcc SpellRestoreRet2
    inc $0524
    lda #(SPELL_BOX_TILE_ROWS + 2)
    sta $0525
    bne SpellRestoreRet2

; Restore tail. Screen rows 4-5 are restored only when a Wise Man opened the
; menu: his 12-row text box starts at row 4, two rows above the menu, and the
; game opens the menu straight over it ($B776). Otherwise stop after row 6.
SpellRestoreEnd2:
    lda $0525
    cmp #$02
    bne SpellRestoreRet2
    lda $0707
    beq @stop               ; caves/encounters
    cmp #$03
    bcs @stop               ; palaces
.ifndef LINK_MODE
    jsr ArcadeRoom2
    bcs @stop
.endif
    ldx $048B
    lda $A1,x
    cmp #$0F                ; Wise Man
    beq SpellRestoreRet2
@stop:
    lda #$00
    sta $0525               ; SpellMenuRestore0 ends on its next DEC
SpellRestoreRet2:
    jmp $FFC5

.segment "BANK1_SPELLS"

; Handle Start, Select (Gear toggle), Up/Down, Left/Right cursor in 2-column Spell Menu.
SpellMenuInput2:
.ifdef LINK_MODE
    ; Check if any Hyrule spell 0..7 is owned
    ldy #$00
@any_link:
    jsr CheckSpellOwned2
    bne @has_any
    iny
    cpy #$08
    bcc @any_link
    jmp @chk_start
.else
.ifdef WALDO_PORTAL
    lda SPELL_MENU_ACTIVE
    cmp #$03
    bne :+
    jmp CardInputHop2
:
.endif
    lda $0744
    and #$20
    sta $00
    lda $F7
    and #$20                ; Select edge toggles Spells <-> Gear
    beq @no_sel_edge
    cmp $00
    beq @no_sel_edge
    jmp GearToggleFocus1
@no_sel_edge:
    lda SPELL_GEAR_SEL
    beq @spells_mode
    jmp GearMenuInput1
@spells_mode:
    ; Check if any spell 0..17 is owned
    ldy #$00
@any:
    jsr CheckSpellOwned2
    bne @has_any
    iny
    cpy #$12
    bcc @any
    jmp @chk_start
.endif
@has_any:
    ; Check D-pad edge/repeat ($F7 = held, $0744 = prev)
    lda $F7
    and #$0F
    bne :+
    jmp @chk_start
:
    sta $00
    lda $0744
    and #$0F
    cmp $00
    bne @new_dir
    dec $0487
    beq :+
    jmp @chk_start
:
    lda #$07
    sta $0487
    bne @do_dir
@new_dir:
    lda #$10
    sta $0487
@do_dir:
    lda $00
    and #$0C                ; Up ($08) or Down ($04)
    beq @chk_lr
    and #$08
    bne @dir_up
    ; Down: wrap within active column (0..7 or 8..17)
    ldy $0749
    cpy #$08
    bcs @dn_r
@dn_l:
    iny
    cpy #$08
    bcc :+
    ldy #$00
:
    jsr CheckSpellOwned2
    beq @dn_l
    jmp @moved
@dn_r:
.ifndef LINK_MODE
    iny
    cpy #$12
    bcc :+
    ldy #$08
:
    jsr CheckSpellOwned2
    beq @dn_r
    jmp @moved
.endif
@dir_up:
    ldy $0749
    cpy #$08
    bcs @up_r
@up_l:
    dey
    bpl :+
    ldy #$07
:
    jsr CheckSpellOwned2
    beq @up_l
    jmp @moved
@up_r:
.ifndef LINK_MODE
    dey
    cpy #$08
    bcs :+
    ldy #$11
:
    jsr CheckSpellOwned2
    beq @up_r
    jmp @moved
.endif
@chk_lr:
.ifdef LINK_MODE
    jmp @chk_start
.else
    lda $00
    and #$03                ; Left ($02) or Right ($01)
    beq @chk_start
    ldy $0749
    cpy #$08
    bcs @in_right
    ; In left (0..7) -> move to right (8..15)
    tya
    clc
    adc #$08
    tay
    jmp @lr_scan
@in_right:
    ; In right (8..17) -> move to left (0..7, clamp 16..17 -> 7)
    cpy #$10
    bcc :+
    ldy #$0F
:
    tya
    sec
    sbc #$08
    tay
@lr_scan:
    jsr CheckSpellOwned2
    bne @moved
    ; Scan up/down in target column (0..7 or 8..17) if exact slot unowned
    sty $01
    lda $01
    cmp #$08
    bcs @scan_r
    ldy #$00
@sl:
    jsr CheckSpellOwned2
    bne @moved
    iny
    cpy #$08
    bcc @sl
    beq @chk_start
@scan_r:
    ldy #$08
@sr:
    jsr CheckSpellOwned2
    bne @moved
    iny
    cpy #$12
    bcc @sr
@no_dir:
    jmp @chk_start
.endif ; !LINK_MODE
@moved:
    cpy $0749
    beq @chk_start
    sty $0749
    lda #$10
    sta $EF                 ; cursor SFX
    ; Update old cursor -> $F4 and new cursor -> $FA via $0302
    jsr BoxOrigin2
    ldy #$00
    lda SPELL_OLD_SEL
    ldx #$F4
    jsr EmitCursorTile2
    lda $0749
    sta SPELL_OLD_SEL
    ldx #$FA
    jsr EmitCursorTile2
    lda #$FF
    sta $0302,y
@chk_start:
    lda $0744
    and #$10
    sta $00
    lda $F7
    and #$10
    beq @ret
    cmp $00
    beq @ret
    inc $0524
@ret:
    jmp $FFC5

; Write a 1-tile PPU update at $0302,y for spell A (0..17) with tile X ($F4 or $FA).
EmitCursorTile2:
    pha
    cmp #$08
    bcs @right_col
    ; Left col: col_off = 1, row = 9 + A
    clc
    adc #$09
    sta $05                 ; row
    lda #$01
    jmp EmitBoxColOk2
@right_col:
    ; Right col: col_off = 14 ($0E), row = 9 + (A - 8) = 1 + A
    clc
    adc #$01
    sta $05
    lda #$0E
    bne EmitBoxColOk2
EmitBoxTile2:
    pha
EmitBoxColOk2:
    clc
    adc $06
    cmp #32
    bcc @no_wrap
    sec
    sbc #32
    sta $03                 ; col (0..31)
    lda $07
    eor #$04
    sta $04                 ; nt_hi_base
    jmp @addr
@no_wrap:
    sta $03
    lda $07
    sta $04
@addr:
    lda $05
    lsr
    lsr
    lsr
    clc
    adc $04
    sta $0302,y
    iny
    lda $05
    and #$07
    asl
    asl
    asl
    asl
    asl
    ora $03
    sta $0302,y
    iny
    lda #$01
    sta $0302,y
    iny
    txa
    sta $0302,y
    iny
    pla
    rts

SpellBitMask2:
    .byte $01,$02,$04,$08,$10,$20,$40,$80

PageBaseLo2:
    .byte $00,$D0,$A0,$70
PageBaseHi2:
    .byte $60,$60,$61,$62
.segment "BANK1"
AttrRowOff7:
    .byte 0,7,14,21,28,35
.segment "BANK1_SPELLS"

; 8 Hyrule + 10 Arcade spells x 8 magic levels (cost in MP units; displayed = cost >> 1)
HyruleSpellCostTbl:
    .byte $40,$30,$30,$20,$20,$20,$20,$20 ; 0: SCALES
    .byte $60,$50,$40,$40,$28,$20,$18,$10 ; 1: JUMP
    .byte $8C,$8C,$78,$78,$64,$64,$64,$64 ; 2: LIFE
    .byte $A0,$A0,$78,$78,$50,$50,$50,$50 ; 3: WYRMLNG
    .byte $F0,$A0,$78,$3C,$20,$20,$20,$20 ; 4: METEOR
    .byte $F0,$F0,$A0,$60,$50,$40,$30,$20 ; 5: REFLECT
    .byte $F0,$E0,$C0,$A0,$60,$40,$30,$20 ; 6: SPELL
    .byte $F0,$F0,$F0,$F0,$F0,$F0,$C8,$80 ; 7: INFERNO / THUNDER
.ifndef LINK_MODE
ArcadeSpellCostTbl:
    .byte 32,28,24,20,18,16,14,12  ; 8:  DECOY  (16..6 MP)
    .byte 24,20,18,16,14,12,10, 8  ; 9:  AXE    (archived post-2.0)
    .byte 48,44,40,36,32,28,24,20  ; 10: DOUBLE (24..10 MP)
    .byte 40,36,32,28,24,22,20,18  ; 11: BARREL (20..9 MP)
    .byte 48,44,40,36,32,28,24,20  ; 12: STAR   (archived post-2.0)
    .byte 56,50,44,40,36,32,28,24  ; 13: LOCK   (28..12 MP)
    .byte 40,36,32,28,24,22,20,18  ; 14: BLADE  (archived post-2.0)
    .byte 48,44,40,36,32,28,24,20  ; 15: LUCKY  (24..10 MP; > 1 Blue Jar 16 raw)
    .byte 56,52,48,44,40,36,32,28  ; 16: CLOCK  (archived post-2.0)
    .byte 48,44,40,36,32,28,24,20  ; 17: HEAVY  (archived post-2.0)
.endif

.segment "BANK1_SOULS"
MenuHeaderRow26:
.ifdef LINK_MODE
    .byte $CC,$F4,$F4,$F4,$EC,$E9,$DE,$E5,$E5,$EC,$F4,$F4,$F4 ; |   SPELLS   
    .byte $CC,$F4,$F4,$EC,$ED,$DA,$ED,$EE,$EC,$F4,$F4,$F4,$CC ; |  STATUS   |
.else
    .byte $CC,$F4,$F4,$F4,$E1,$F2,$EB,$EE,$E5,$DE,$F4,$F4,$F4 ; |   HYRULE   
    .byte $CC,$F4,$F4,$DA,$EB,$DC,$DA,$DD,$DE,$F4,$F4,$F4,$CC ; |  ARCADE   |
.endif

.segment "BANK1_SPELLS"
; 8 x 7 = 56 bytes (Z2 uppercase $DA..$F3, dot leader $CF)
HyruleSpellNames:
.ifdef LINK_MODE
    .byte $EC,$E1,$E2,$DE,$E5,$DD,$CF ; SHIELD.
    .byte $E3,$EE,$E6,$E9,$CF,$CF,$CF ; JUMP...
    .byte $E5,$E2,$DF,$DE,$CF,$CF,$CF ; LIFE...
    .byte $DF,$DA,$E2,$EB,$F2,$CF,$CF ; FAIRY..
    .byte $DF,$E2,$EB,$DE,$CF,$CF,$CF ; FIRE...
    .byte $EB,$DE,$DF,$E5,$DE,$DC,$ED ; REFLECT
    .byte $EC,$E9,$DE,$E5,$E5,$CF,$CF ; SPELL..
    .byte $ED,$E1,$EE,$E7,$DD,$DE,$EB ; THUNDER
.else
    .byte $EC,$DC,$DA,$E5,$DE,$EC,$CF ; SCALES.
    .byte $E3,$EE,$E6,$E9,$CF,$CF,$CF ; JUMP...
    .byte $E5,$E2,$DF,$DE,$CF,$CF,$CF ; LIFE...
    .byte $F0,$F2,$EB,$E6,$E5,$E7,$E0 ; WYRMLNG
    .byte $E6,$DE,$ED,$DE,$E8,$EB,$CF ; METEOR.
    .byte $EB,$DE,$DF,$E5,$DE,$DC,$ED ; REFLECT
    .byte $EC,$E9,$DE,$E5,$E5,$CF,$CF ; SPELL..
    .byte $E2,$E7,$DF,$DE,$EB,$E7,$E8 ; INFERNO
.endif

.ifndef LINK_MODE
; 10 x 6 = 60 bytes (Z2 uppercase $DA..$F3, dot leader $CF)
ArcadeSpellNames:
    .byte $DD,$DE,$DC,$E8,$F2,$CF ; DECOY.
    .byte $DA,$F1,$DE,$CF,$CF,$CF ; AXE...
    .byte $DD,$E8,$EE,$DB,$E5,$DE ; DOUBLE
    .byte $DB,$DA,$EB,$EB,$DE,$E5 ; BARREL
    .byte $EC,$ED,$DA,$EB,$CF,$CF ; STAR..
    .byte $E5,$E8,$DC,$E4,$CF,$CF ; LOCK..
    .byte $DB,$E5,$DA,$DD,$DE,$CF ; BLADE.
    .byte $E5,$EE,$DC,$E4,$F2,$CF ; LUCKY.
    .byte $DC,$E5,$E8,$DC,$E4,$CF ; CLOCK.
    .byte $E1,$DE,$DA,$EF,$F2,$CF ; HEAVY.

.segment "BANK1_SOULS"
GearSpellIdTbl: .byte 8, 9, 14, 16, 17 ; 1=HAT(DECOY), 2=MASK(AXE); slots 2/3/4 (HELM/TIE/BELT) stay archived via inactive spells (14/16/17)
GearRowTbl:     .byte 14, 14, 14, 15, 15
GearCurColTbl:  .byte 2, 9, 17, 2, 9
GearBdgColTbl:  .byte 6, 14, 22, 6, 14
GearBitTbl:     .byte $01, $02, $03, $10, $20
GearNameTbl:
    .byte $E1,$DA,$ED,$F4 ; HAT
    .byte $E6,$DA,$EC,$E4 ; MASK
    .byte $E1,$DE,$E5,$E6 ; HELM
    .byte $ED,$E2,$DE,$F4 ; TIE
    .byte $DB,$DE,$E5,$ED ; BELT

.segment "BANK1_SPELLS"
; Return Z=0 if gear slot X (0..4) is equipped, Z=1 otherwise. Preserves X.
CheckGearEquipped1:
    lda BARBA_GEAR
    bmi @have
    lda $648B
    cmp #$57
    bne @no
    lda #$01
@have:
    cpx #$03
    bcs @body
    and #$03
    sec
    sbc #$01
    stx $0C
    cmp $0C
    beq @yes
@no:
    lda #$00
    rts
@body:
    and GearBitTbl,x
    rts
@yes:
    lda #$01
    rts

.segment "BANK1_SOULS"
DrawGearRow14_1:
    ldx #$00
    lda #$03
    bne DrawGearRange1
DrawGearRow15_1:
    ldx #$03
    lda #$05
DrawGearRange1:
    sta $02                 ; end slot (safe: SpellMenuDraw2 uses $05/$06/$07)
@loop:
    stx $00                 ; cur slot
    ldy GearSpellIdTbl,x
    jsr CheckSpellOwned2
    beq @next
    ldx $00
    ldy GearCurColTbl,x
    iny
    txa
    asl
    asl
    tax
    lda #$04
    sta $01                 ; char count
@name:
    lda GearNameTbl,x
    sta SPELL_ROW_BUF0,y
    inx
    iny
    dec $01
    bne @name
    ldx $00
    jsr CheckGearEquipped1
    beq @next
    ldy GearBdgColTbl,x
    lda #$F8
    sta SPELL_ROW_BUF0,y
@next:
    ldx $00
    inx
    cpx $02
    bcc @loop
    rts

; Emit tile X at gear slot A (0..4) cursor/badge (C=0 cursor, C=1 badge) into $0302,y.
EmitGearCell1:
    php
    stx $08
    tax
    lda GearRowTbl,x
    clc
    adc #$06
    sta $05
    plp
    bcc @cur
    lda GearBdgColTbl,x
    bcs @emit
@cur:
    lda GearCurColTbl,x
@emit:
    ldx $08
    jmp EmitBoxTile2

.segment "BANK1_GEAR"
GearToggleFocus1:
    jsr BoxOrigin2
    ldy #$00
    lda SPELL_GEAR_SEL
    bne @to_spells
    ldx #$00
@find:
    stx $0D
    ldy GearSpellIdTbl,x
    jsr CheckSpellOwned2
    bne @found
    ldx $0D
    inx
    cpx #$05
    bcc @find
    jmp $FFC5
@found:
    ldy #$00
    lda $0749
    ldx #$F4
    jsr EmitCursorTile2
    ldx $0D
    txa
    clc
    adc #$01
    sta SPELL_GEAR_SEL
    txa
    ldx #$FA
    clc
    jsr EmitGearCell1
@sfx_done:
    lda #$FF
    sta $0302,y
    lda #$10
    sta $EF
    jmp $FFC5
@to_spells:
    sec
    sbc #$01
    ldx #$F4
    clc
    jsr EmitGearCell1
    lda #$00
    sta SPELL_GEAR_SEL
    lda $0749
    ldx #$FA
    jsr EmitCursorTile2
    jmp @sfx_done

.segment "BANK1_GEAR"
GearMenuInput1:
    lda $F7
    and #$0F
    bne :+
    jmp GearCheckAB1
:
    sta $00
    lda $0744
    and #$0F
    cmp $00
    bne :+
    jmp GearCheckAB1
:
    lda $00
    and #$0A                ; Up or Left -> prev
    bne @prev
    lda #$01
    .byte $2C
@prev:
    lda #$FF
    sta $09                 ; step (+1 or -1)
    lda SPELL_GEAR_SEL
    sec
    sbc #$01
    sta $0D
@step:
    lda $0D
    clc
    adc $09
    bpl :+
    lda #$04
:
    cmp #$05
    bcc :+
    lda #$00
:
    sta $0D
    tax
    ldy GearSpellIdTbl,x
    jsr CheckSpellOwned2
    beq @step
    jsr BoxOrigin2
    ldy #$00
    lda SPELL_GEAR_SEL
    sec
    sbc #$01
    ldx #$F4
    clc
    jsr EmitGearCell1
    lda $0D
    clc
    adc #$01
    sta SPELL_GEAR_SEL
    lda $0D
    ldx #$FA
    clc
    jsr EmitGearCell1
    lda #$FF
    sta $0302,y
    lda #$10
    sta $EF
    jmp $FFC5

.segment "BANK1_SOULS"
GearCheckAB1:
    lda $F7
    and #$C0                ; A or B edge
    bne :+
    jmp @chk_start
:
    lda $0744
    and #$C0
    beq :+
    jmp @chk_start
:
    lda BARBA_GEAR
    bmi @inited
    lda $648B
    cmp #$57
    bne :+
    lda #$81
    .byte $2C
:
    lda #$80
@inited:
    sta $00
    lda SPELL_GEAR_SEL
    sec
    sbc #$01
    tax
    cpx #$03
    bcs @toggle_body
    lda $00
    and #$03
    cmp GearBitTbl,x
    bne @equip_head
    lda $00
    and #$FC
    jmp @store_gear
@equip_head:
    lda $00
    and #$FC
    ora GearBitTbl,x
    jmp @store_gear
@toggle_body:
    lda $00
    eor GearBitTbl,x
@store_gear:
    sta BARBA_GEAR
    jsr BoxOrigin2
    ldy #$00
    ldx #$00
@bdg_loop:
    stx $0D
    tya
    pha
    ldy GearSpellIdTbl,x
    jsr CheckSpellOwned2
    beq @bdg_skip
    ldx $0D
    jsr CheckGearEquipped1
    beq @bdg_off
    ldx #$F8
    bne @bdg_emit
@bdg_off:
    ldx #$F4
@bdg_emit:
    pla
    tay
    lda $0D
    sec
    jsr EmitGearCell1
    jmp @bdg_next
@bdg_skip:
    pla
    tay
@bdg_next:
    ldx $0D
    inx
    cpx #$05
    bcc @bdg_loop
    lda #$FF
    sta $0302,y
    lda #$10
    sta $EF
    jmp $FFC5
@chk_start:
    lda $0744
    and #$10
    sta $00
    lda $F7
    and #$10
    beq @ret
    cmp $00
    beq @ret
    inc $0524
@ret:
    jmp $FFC5

.segment "BANK1_SPELLS"
.segment "BANK1_SOULS"
; Clear all active Arcade spell bits, timers, and OAM slots (preserves Y).
ClearArcadeActive2:
    lda #$00
    ldx #$1F
:   sta $6680,x
    dex
    bpl :-
    sta ARCADE_DECOY_POP
    ldx #$10
:   sta $66D5,x
    dex
    bpl :-
    ldx #$04
:   sta $66F8,x
    dex
    bpl :-
HideDecoyOam2:
    lda #$F8
    ldx #$1C
@loop:
    sta $02D8,x
    dex
    dex
    dex
    dex
    bpl @loop
    rts
.segment "BANK1_SPELLS"

.segment "PORTAL_BANK"
DecoyTiles8:
    .byte $00, $02, $04, $06, $08, $0C, $0E
DecoyDx8:
    .byte $00, $08, $10, $08, $10, $08, $10
DecoyDxRight8:
    .byte $10, $08, $00, $08, $00, $08, $00
DecoyDy8:
    .byte $F0, $F0, $F0, $00, $00, $10, $10
DecoyPopVx8:
    .byte $FE, $00, $02, $FD, $03, $FE, $02
DecoyPopVy8:
    .byte $FE, $FD, $FE, $00, $00, $02, $02
DecoyTownDigits8:
    .byte ShoutTile_1, ShoutTile_2, ShoutTile_3 ; ShoutTile_1, ShoutTile_2, ShoutTile_3
; Non-town side view: the villager-font digits exist only in 1 KB R4 variant
; banks (tools/build.py DECOY_R4_VARIANTS), first bank indexed by
; ($076E & $FE) / 2, plus digit 0..2. Each variant replaces only the XP popup
; '7' pair. 0 = no variant (towns, ending): the digit stays hidden.
DecoyWinBase8:
    .byte 104, 107, 107, 0, 107, 107, 107, 0, 110, 107, 107, 113, 107
DECOY_DIGIT_TILE = $A6
; Parting-pop shockwave R4 banks (tools/build.py DECOY_POP_BANKS), same index.
; Diagonal crescent at $A6 (bulges up-left), left half of the upward arch at $9E.
DecoyPopBank8:
    .byte 116, 117, 117, 0, 117, 117, 117, 0, 118, 117, 117, 119, 117
DECOY_POP_FIRST = 116
; Per burst piece (DecoyPopVx8/Vy8 order: UL, U, UR, L, R, DL, DR): the tile and
; flips that point it along its motion; the $88 fallback only faces left/right.
DecoyPopTile8:
    .byte $A6, $9E, $A6, $88, $88, $A6, $A6
DecoyPopFlip8:
    .byte $00, $00, $40, $00, $40, $80, $C0
DecoyPopOldFlip8:
    .byte $00, $00, $40, $00, $40, $00, $40
DecoyPopDx8:
    .byte $08, $04, $08, $08, $08, $08, $08   ; the up arch spans X+4..X+19

; Map the area's pop shockwave bank unless a score popup draws $9E or $A6
; this frame (or no bank exists here, e.g. towns): then restore the base bank
; and the burst falls back to $88 crescents.
DecoyPickPop8:
    lda $0707
    beq @sv
    cmp #$03
    bcc @no
@sv:
    lda $076E
    and #$FE
    lsr
    cmp #13
    bcs @no
    tax
    lda DecoyPopBank8,x
    beq @no
    sta $04
    ldx #$05
@popup:
    lda $B6,x
    cmp #$03
    bne @next
    stx $02
    lda $0414,x
    and #$0F
    tax
    lda $DD4C,x
    jsr DecoyPopTileBusy8
    beq @no
    lda $DD5C,x
    jsr DecoyPopTileBusy8
    beq @no
    ldx $02
@next:
    dex
    bpl @popup
    lda $04
    sta DECOY_R4_WANT
    sta DECOY_R4_CUR
    rts
@no:
    jmp DecoyRestoreR4_8
; X = OAM offset of the up piece (left half, already written; $03 = its X,
; $04 = its Y): draw the H-flipped right half 8 px right in $02F4.
DecoyArchRight8:
    lda DECOY_R4_CUR
    cmp #DECOY_POP_FIRST
    bcc @done
    lda $03
    clc
    adc #$08
    bcs @done               ; right half off screen
    sta $02F7
    lda $04
    sta $02F4
    lda #DECOY_POP_ARCH
    sta $02F5
    lda $02DA,x
    ora #$40
    sta $02F6
@done:
    rts
DecoyPopTileBusy8:          ; Z=1 if A is a tile the pop bank replaces
    cmp #DECOY_POP_ARCH
    beq :+
    cmp #DECOY_DIGIT_TILE
:   rts
DECOY_POP_ARCH = $9E

; Queue the area's normal R4 bank if a digit variant is mapped (clobbers A only).
DecoyRestoreR4_8:
    lda DECOY_R4_CUR
    beq @done
    lda $076E
    and #$FE
    asl
    asl
    ora #$02
    sta DECOY_R4_WANT
    lda #$00
    sta DECOY_R4_CUR
@done:
    rts

; Y = digit d (0..2). Queue the area's digit-d R4 variant unless an XP score
; popup ($B6,X = 3) draws the '7' pair this frame. Enemy dispatch runs after
; the spell hook, and a popup's first draw comes the frame after its slot
; reaches state 3, so the check is exact. Returns C=0, A = digit tile (Y kept),
; or C=1 (no variant here, or a 70/700 popup is up: the digit sits out).
DecoyPickSv8:
    lda $076E
    and #$FE
    lsr
    cmp #13
    bcs @hide
    tax
    lda DecoyWinBase8,x
    beq @hide
    sta $04                 ; first variant bank ($04 is rewritten by the body loop)
    ldx #$05
@popup:
    lda $B6,x
    cmp #$03
    bne @next_popup
    stx $02
    lda $0414,x
    and #$0F
    tax
    lda #DECOY_DIGIT_TILE
    cmp $DD4C,x             ; native score popup tiles (left, right)
    beq @hide
    cmp $DD5C,x
    beq @hide
    ldx $02
@next_popup:
    dex
    bpl @popup
    tya
    clc
    adc $04
    sta DECOY_R4_WANT
    sta DECOY_R4_CUR
    lda #DECOY_DIGIT_TILE
    clc
    rts
@hide:
    sec
    rts

DrawDecoy8:
    lda ARCADE_DECOY_POP
    bne :+
    jmp @normal
:   lda #$F8
    sta $02F4               ; hide countdown digit during pop (reused by the up arch)
    jsr DecoyPickPop8
    dec ARCADE_DECOY_POP
    bne :+
    jmp DecoyHideAll8
:   lda #15
    sec
    sbc ARCADE_DECOY_POP    ; age = 0..14
    cmp #$04
    bcs @pop_burst
    sta $05
    and #$01
    beq :+
    lda #$03
    .byte $2C
:   lda #$01
    sta $06                 ; flash palette (3/1)
    lda $05
    and #$01
    beq :+
    lda #$FE                ; -2 px
    .byte $2C
:   lda #$02                ; +2 px
    sta $07
    jmp @draw_body

@pop_burst:
    sec
    sbc #$04
    sta $05                 ; t = 0..10
    lda ARCADE_DECOY_SINK
    clc
    adc ARCADE_DECOY_Y
    sta $07                 ; same neck row as the decoy's body
    ldy #$06
    ldx #$18
    lda ARCADE_DECOY_SINK
    beq @burst_loop
    lda #$F8                ; lava covers the two downward shockwaves
    sta $02EC
    sta $02F0
    ldy #$04
    ldx #$10
@burst_loop:
    lda DecoyPopVy8,y
    jsr @scale_t
    clc
    adc $07
    cmp #$20
    bcc @b_hide
    cmp #$F0
    bcs @b_hide
    sta $04
    lda DecoyPopVx8,y
    jsr @scale_t
    clc
    adc DecoyPopDx8,y
    sta $00
    lda #$00
    bit $00
    bpl :+
    lda #$FF
:   pha
    lda $00
    clc
    adc ARCADE_DECOY_XLO
    sta $00
    pla
    adc ARCADE_DECOY_XHI
    sta $01
    lda $00
    sec
    sbc $072C
    sta $03
    lda $01
    sbc $072A
    bne @b_hide
    lda $04
    sta $02D8,x
    lda DECOY_R4_CUR
    cmp #DECOY_POP_FIRST
    bcc @b_old_tile
    lda DecoyPopTile8,y     ; shockwave pointed along its motion
    sta $02D9,x
    lda DecoyPopFlip8,y
    bcs @b_flip
@b_old_tile:
    lda #$88                ; universal 8x16 splatter/debris sprite
    sta $02D9,x
    lda DecoyPopOldFlip8,y  ; face left/right with its motion
@b_flip:
    sta $02
    tya
    clc
    adc $05
    and #$01
    clc
    adc #$01                ; palette 1 (gold) or 2 (red)
    ora $02
    sta $02DA,x
    lda $03
    sta $02DB,x
    cpy #$01                ; up piece: mirrored right half of the arch in $02F4
    bne @b_next
    jsr DecoyArchRight8
    jmp @b_next
@b_hide:
    lda #$F8
    sta $02D8,x
@b_next:
    dex
    dex
    dex
    dex
    dey
    bmi :+
    jmp @burst_loop
:   jmp DecoyRet0_8

@scale_t:
    stx $06
    sta $02
    lda #$00
    ldx $05
    beq @st_done
@st_add:
    clc
    adc $02
    dex
    bne @st_add
@st_done:
    ldx $06
    rts

@normal:
    lda ARCADE_ACTIVE_LO
    lsr
    bcs :+
    lda ARCADE_ACTIVE_LO
    and #$28                ; BARREL ($08) or LOCK ($20)
    beq @restore_r4
    lda $0707
    beq @sv_spell_r4
    cmp #$03
    bcc @restore_r4
@sv_spell_r4:
    lda $076E
    and #$FE
    lsr
    cmp #13
    bcs @restore_r4
    tax
    lda @spell_r4_tbl,x
    beq @restore_r4
    cmp #133
    bne @set_spell_r4
    ldy $0707
    cpy #$04                ; World 4 (Palaces 3/4/6): bank 184 keeps Raft/Boots/Cross intact
    bne @set_spell_r4
    lda #184
@set_spell_r4:
    sta DECOY_R4_WANT
    sta DECOY_R4_CUR
    jmp DecoyRet0_8
@restore_r4:
    jsr DecoyRestoreR4_8    ; decoy/spell gone: restore base R4
    jmp DecoyRet0_8
@spell_r4_tbl:
    .byte 132, 133, 133, 0, 133, 133, 133, 0, 181, 133, 133, 255, 133
:   lda #$00
    sta $07
    lda #$02
    sta $06
    ; Draw 3, 2, 1 countdown digit above Decoy's head in OAM $02F4
    lda ARCADE_DECOY_TMR
    beq @hide_digit
    cmp #181
    bcs @hide_digit
    ldy #$00                ; 1..60 -> '1'
    cmp #61
    bcc @have_digit
    iny                     ; 61..120 -> '2'
    cmp #121
    bcc @have_digit
    iny                     ; 121..180 -> '3'
@have_digit:
    lda ARCADE_DECOY_Y
    clc
    adc ARCADE_DECOY_SINK
    sec
    sbc #41                 ; five more pixels of clearance above the hat
    bcc @hide_digit
    cmp #$20
    bcc @hide_digit
    cmp #$F0
    bcs @hide_digit
    sta $02F4
    lda ARCADE_DECOY_XLO
    clc
    adc #$0C                ; centered above head
    sta $00
    lda ARCADE_DECOY_XHI
    adc #$00
    sta $01
    lda $00
    sec
    sbc $072C
    sta $03
    lda $01
    sbc $072A
    bne @hide_digit
    lda $03
    sta $02F7
    lda $0707
    beq @sv_digit
    cmp #$03
    bcs @sv_digit
    lda DecoyTownDigits8,y
    bne @store_digit
@sv_digit:
    jsr DecoyPickSv8
    bcs @hide_digit
@store_digit:
    sta $02F5
    lda #$02                ; Palette 2 (matches ShoutGlyphPalette)
    cpy #$00                ; '1' pulses between Pal 1 and Pal 2 every 4 frames
    bne :+
    lda ARCADE_DECOY_TMR
    and #$04
    beq :+
    lda #$01
    .byte $2C
:   lda #$02
    sta $02F6
    jmp @draw_body
@hide_digit:
    lda #$F8
    sta $02F4
    jsr DecoyRestoreR4_8
@draw_body:
    lda ARCADE_DECOY_Y
    clc
    adc ARCADE_DECOY_SINK
    sta $05                 ; top of neck, including cast-time submersion
    lda #$04
    clc
    adc $07                 ; signed shake, so the leftmost offset is 2..6
    clc
    adc ARCADE_DECOY_XLO
    sta $00
    lda ARCADE_DECOY_XHI
    adc #$00
    sta $01
    lda $00
    sec
    sbc $072C
    sta $00                 ; screen-relative left edge, including offscreen page
    lda $01
    sbc $072A
    sta $01
    lda ARCADE_DECOY_DIR
    ora $06
    sta $06                 ; shared attributes
    lda #<DecoyDx8
    ldy #>DecoyDx8
    bit ARCADE_DECOY_DIR
    bvc :+
    lda #<DecoyDxRight8
    ldy #>DecoyDxRight8
:   sta $02
    sty $03                 ; facing-specific X offsets
    ldy #$06
    ldx #$18
@spr_loop:
    cpy #$05
    bcc :+
    lda ARCADE_DECOY_SINK
    bne @hide_one           ; lava covers the bottom row, as it does for Barba
:
    lda $05
    clc
    adc DecoyDy8,y
    cmp #$20
    bcc @hide_one
    cmp #$F0
    bcs @hide_one
    sta $07
    lda ($02),y
    clc
    adc $00
    sta $04
    lda $01
    adc #$00
    bne @hide_one
    lda $07
    sta $02D8,x
    lda DecoyTiles8,y
    sta $02D9,x
    lda $06
    sta $02DA,x
    lda $04
    sta $02DB,x
    jmp @next
@hide_one:
    lda #$F8
    sta $02D8,x
@next:
    dex
    dex
    dex
    dex
    dey
    bpl @spr_loop
.ifdef WALDO_PORTAL
    jsr DrawDecoyHat8
.endif
DecoyRet0_8:
    lda #$00
    jmp $FFCC
DecoyHideAll8:
    lda #$F8
    ldx #$1C
@hloop:
    sta $02D8,x
    dex
    dex
    dex
    dex
    bpl @hloop
    jmp DecoyRet0_8

.ifdef WALDO_PORTAL
DrawDecoyHat8:
    lda BARBA_GEAR
    bmi @explicit
    lda WALDO_HAT
    cmp #WALDO_HAT_MAGIC
    bne @done
    beq @head
@explicit:
    and #$03
    cmp #$01
    bne @done
@head:
    lda $02DC               ; idle head tile $02, already clipped and shaken
    cmp #$F0
    bcs @done
    sec
    sbc #$05                ; match Barba's idle hat placement
    cmp #$20
    bcc @done
    sta $00                 ; hat Y
    lda $02DE
    sta $03                 ; head attributes, even if its OAM entry moves
    lda #$E0
    sta $05                 ; last head slot, promoted first when OAM is crowded
    bit ARCADE_DECOY_DIR
    bvs @right
    lda $02DF
    clc
    adc #$04
    bcs @done
    ldy #$00
    jsr @place_front
    clc
    adc #$07
    bcc @place_back
@done:
    rts
@right:
    lda $02DF
    sec
    sbc #$04
    bcc @done
    ldy #$00
    jsr @place_front
    sec
    sbc #$07
    bcc @done
@place_back:
    ldx #$5E                ; back half and puffball (rebased to $5F at DMA)
    bne @place
@place_front:
    ldx #$1C                ; front half (rebased to $1D at DMA)
@place:
    sta $01                 ; hat X
    stx $02                 ; tile
@find_slot:
    cpy #$02
    bcs @return_x
    ldx DecoyHatSlots8,y
    iny
    lda $0200,x
    cmp #$F0
    bcc @find_slot
    ; Promote the last head column into the free slot, then draw the hat in
    ; its place. The HUD owns $F8/$FC later in the frame.
    tya
    pha
    ldy $05
    .repeat 4, i
    lda $0200+i,y
    sta $0200+i,x
    .endrep
    ldx $05
    txa
    sec
    sbc #$04
    sta $05
    pla
    tay
    lda $00
    sta $0200,x
    lda $02
    sta $0201,x
    lda $03                 ; match the decoy's tint, facing, and pre-burst flash
    sta $0202,x
    lda $01
    sta $0203,x
@return_x:
    lda $01
    rts
DecoyHatSlots8:
    .byte $D0, $D4
.endif

TickLock8:
    ldx ARCADE_LOCK_SLOT
    bne @locked
    lda $12                 ; no target: look again every 4 frames
    and #$03
    bne @no_target
    beq @reacq
@locked:
    dex
    lda ARCADE_LOCK_MANUAL
    bne @validate
    lda $12                 ; periodic rescan for a closer target
    and #LOCK_RESCAN
    beq @reacq
@validate:
    jsr LockValid8          ; dead, off screen or ineligible: reacquire now
    bcs @have
@reacq:
    lda #$00
    sta ARCADE_LOCK_MANUAL
    jsr AcquireLockTarget8
    ldx ARCADE_LOCK_SLOT
    beq @no_target
    dex
@have:
    ; Homing target center ($04=Xlo, $05=Xhi, $06=Y)
    lda $4E,x
    clc
    adc #$04
    sta $04
    lda $3C,x
    adc #$00
    sta $05
    lda $2A,x
    clc
    adc #$08
    sta $06
    jmp @steer
@no_target:
    jsr LockRelease8        ; no target: captured shots fly straight again
    jmp @done
@steer:
    ; Steer native fireballs Y=1..0 toward target center ($04/$05, $06)
    ldy #$01
@sloop:
    lda $8D,y
    cmp #$01
    bne @snext
    lda $7D,y
    and #REBOUND_SPEED_BIT
    bne @snext
    lda #$00
    sta $7D,y
    lda VOLLEY_SLOT,y
    and #$3F
    ora #METEOR_WAVE
    sta VOLLEY_SLOT,y
    lda $5A,y
    sta $00
    lda $48,y
    sta $01
    lda $36,y
    sta $02
    lda $6D,y
    sta $03
    jsr LockSteerOne8
    lda $00
    sta $5A,y
    lda $01
    sta $48,y
    lda $02
    sta $36,y
    lda $03
    sta $6D,y
@snext:
    dey
    bpl @sloop
    ; Steer backed extra fireballs (EXTRA_BASE + $20/$10/$00)
    ldy #$20
@eloop:
    lda EXTRA_BASE,y
    cmp #$01
    bne @enext
    lda EXTRA_BASE+$04,y
    and #REBOUND_SPEED_BIT
    bne @enext
    lda #$00
    sta EXTRA_BASE+$04,y
    lda EXTRA_BASE+$09,y
    and #$3F
    ora #METEOR_WAVE
    sta EXTRA_BASE+$09,y
    lda EXTRA_BASE+$02,y
    sta $00
    lda EXTRA_BASE+$03,y
    sta $01
    lda EXTRA_BASE+$01,y
    sta $02
    lda EXTRA_BASE+$05,y
    sta $03
    jsr LockSteerOne8
    lda $00
    sta EXTRA_BASE+$02,y
    lda $01
    sta EXTRA_BASE+$03,y
    lda $02
    sta EXTRA_BASE+$01,y
    lda $03
    sta EXTRA_BASE+$05,y
@enext:
    tya
    sec
    sbc #$10
    tay
    bpl @eloop
@done:
    lda #$01
    jmp $FFCC

; LOCK targets only live, on-screen enemies that fire can destroy.
LOCK_RESCAN = $1F           ; frames between closest-target rescans (mask on $12)
LOCK_SWITCH_BIAS = 8        ; a rival must be 16 px closer (half-pixel units) to steal the lock
; Codes per area that $6E41 bit 4 (not sword-hittable) does not already exclude:
; items, hidden jars, the fire-immune Big Bubble, falling blocks, spawners
; and unused codes. The slow and fast bubbles take fire damage and award XP.
; Bit n of byte k = enemy code k*8+n. Rows are 5 bytes ($00-$27).
LockDeny8:
    .byte $02, $02, $00, $00, $0A   ; bank 1 West: 01 jar, 09 ?, 21 Moblin gen, 23 ?
    .byte $02, $02, $00, $00, $00   ; bank 2 East: 01 jar, 09 ?
    .byte $22, $0A, $00, $08, $00   ; bank 4 palaces: 01 item, 05 hidden jar,
                                    ;   09 falling block, 0B Tinsuit gen, 1B ceiling spawner
    .byte $22, $03, $80, $98, $0A   ; bank 5 Great Palace: 01, 05, 08, 09, 17 Big Bubble,
                                    ;   1B, 1C, 1F, 21, 23 Dark Link trigger
LockBit8:
    .byte $01, $02, $04, $08, $10, $20, $40, $80
LockSpeed8:
    .byte $00, $20, $E0             ; VolleySpeed by $6D direction (breath.inc)

; X = enemy slot. C=1 if LOCK may target it; then $02 = screen X, $03 = Y.
; Preserves X; clobbers A, Y, $07.
LockValid8:
    lda $B6,x
    cmp #$01
    bne @no_early
    lda $4E,x
    sec
    sbc $072C
    sta $02
    lda $3C,x
    sbc $072A
    bne @no_early           ; off screen horizontally
    lda $02
    cmp #$F0                ; 16 px crosshair must fit
    bcs @no_early
    lda $2A,x
    cmp #$10
    bcc @no_early
    cmp #$E0
    bcs @no_early
    sta $03
    ldy $A1,x
    cpy #$28
    bcs @no_early
    lda $6E41,y             ; drips, generators, crystals, doors, elevators
    and #$10
    beq :+
@no_early:
    clc
    rts
:   cpy #$20                ; Rebonack: skip invincible riderless horse ($81 != 0)
    bne :+
    lda $81,x
    bne @no
    beq @chk_world
:   cpy #$21                ; Lava Link: skip submerged/intro ($AF >= 0)
    bne :+
    lda $AF,x
    bpl @no
    bmi @chk_world
:   cpy #$22                ; Thunderbird: skip entrance timer ($0504 != 0)
    bne @chk_world
    lda $0504,x
    bne @no
@chk_world:
    lda $0769
    ldy #$00
    cmp #$01
    beq @row
    ldy #$05
    cmp #$02
    beq @row
    ldy #$0A
    cmp #$04
    beq @row
    ldy #$0F
    cmp #$05
    beq @row
    cmp #$03
    bne @no
    lda $C2,x               ; towns: Moas have HP, villagers have none
    beq @no
    sec
    rts
@row:
    sty $07
    lda $A1,x
    lsr
    lsr
    lsr
    clc
    adc $07
    tay
    lda LockDeny8,y
    sta $07
    lda $A1,x
    and #$07
    tay
    lda LockBit8,y
    and $07
    bne @no
    sec
    rts
@no:
    clc
    rts

; After LockValid8: A = |dx|/2 + |dy|/2 from Barba, in screen space. Preserves X.
LockDist8:
    lda $4D
    sec
    sbc $072C
    sta $07
    lda $02
    sec
    sbc $07
    bcs :+
    eor #$FF
    adc #$01
:   lsr
    sta $07
    lda $03
    sec
    sbc $29
    bcs :+
    eor #$FF
    adc #$01
:   lsr
    clc
    adc $07
    rts

; Lock the closest valid enemy (ARCADE_LOCK_SLOT = slot+1, 0 = none). A still
; valid current target is kept unless a rival is LOCK_SWITCH_BIAS closer.
AcquireLockTarget8:
    lda #$FF
    sta $00                 ; best distance
    lda #$00
    sta $01                 ; best slot+1
    ldx ARCADE_LOCK_SLOT
    beq @scan
    dex
    jsr LockValid8
    bcc @scan
    jsr LockDist8
    sec
    sbc #LOCK_SWITCH_BIAS
    bcs :+
    lda #$00
:   sta $00
    inx
    stx $01
@scan:
    ldx #$05
@loop:
    jsr LockValid8
    bcc @next
    jsr LockDist8
    cmp $00
    bcs @next
    sta $00
    inx
    stx $01
    dex
@next:
    dex
    bpl @loop
    lda $01
    sta ARCADE_LOCK_SLOT
    rts

; Entered via the guarded Select cast path with LOCK still selected. Step
; through slots once in order, wrapping and skipping ineligible enemies.
CycleLockTarget8:
    lda ARCADE_LOCK_SLOT
    beq @done
    tax                     ; slot+1 is already the next zero-based slot
    tay
    dey
    sty $00                 ; original zero-based slot
@loop:
    cpx #$06
    bcc :+
    ldx #$00
:   cpx $00
    beq @done               ; no other eligible enemy
    jsr LockValid8
    bcs @picked
    inx
    bne @loop
@picked:
    inx
    stx ARCADE_LOCK_SLOT
    lda #$01
    sta ARCADE_LOCK_MANUAL
@done:
    jmp $FFC5

LockReleaseFar8:            ; from ReleaseLock2 (bank 1) when another cast ends LOCK
    jsr LockRelease8
    lda #$01
    jmp $FFCC

; Steering zeroes a shot's X speed; with no target, give captured shots
; (zero speed + flat METEOR_WAVE) their straight speed back.
LockRelease8:
    ldy #$01
@native:
    lda $8D,y
    cmp #$01
    bne @nnext
    lda $7D,y
    bne @nnext
    lda VOLLEY_SLOT,y
    and #METEOR_WAVE
    cmp #METEOR_WAVE
    bne @nnext
    ldx $6D,y
    cpx #$03
    bcs @nnext
    lda LockSpeed8,x
    sta $7D,y
@nnext:
    dey
    bpl @native
    ldy #$20
@extra:
    lda EXTRA_BASE,y
    cmp #$01
    bne @enext
    lda EXTRA_BASE+$04,y
    bne @enext
    lda EXTRA_BASE+$09,y
    and #METEOR_WAVE
    cmp #METEOR_WAVE
    bne @enext
    ldx EXTRA_BASE+$05,y
    cpx #$03
    bcs @enext
    lda LockSpeed8,x
    sta EXTRA_BASE+$04,y
@enext:
    tya
    sec
    sbc #$10
    tay
    bpl @extra
    rts

; Draw after room and boss sprite edits. Read native OAM for the target's
; bounds so shadow reordering cannot change the anchor.
DrawLockReticle8:
    lda $0736
    cmp #$0B
    bne @skip
    lda $0726
    bne @skip
    bit $0100
    bvc @skip
    ldx ARCADE_LOCK_SLOT
    beq @skip
    dex
    lda $B6,x
    cmp #$01
    bne @skip
    ldy $91,x
    cpy #$50
    bcs @scan
@skip:
    lda #$06
    jmp $FFCC
@scan:
    tya
    clc
    adc #$18
    sta $04                 ; end of the enemy's six native OAM entries
    lda #$FF
    sta $00                 ; min Y
    sta $02                 ; min X
    sta $05                 ; target palette not seen yet
    lda #$00
    sta $01                 ; max Y
    sta $03                 ; max X
@bounds:
    cpy #$C4                ; Barba's third head column overwrites this entry
    beq @next
    lda $0201,y
    cmp #$F5
    beq @next
    lda $0200,y
    cmp #$F0
    bcs @next
    tax
    lda $05
    bpl :+
    lda $0202,y
    and #$03
    sta $05                 ; target palette (first drawn entry)
:   txa
    cmp $00
    bcs :+
    sta $00
:   cmp $01
    bcc :+
    sta $01
:   lda $0203,y
    cmp $02
    bcs :+
    sta $02
:   cmp $03
    bcc @next
    sta $03
@next:
    iny
    iny
    iny
    iny
    cpy $04
    bne @bounds
    lda $00
    cmp #$FF                ; no visible sprite to center on
    beq @skip
    clc
    adc $01
    ror
    cmp #$1F                ; clip to the playfield below the HUD
    bcs :+
    lda #$1F
:   sta $00
    lda $02
    clc
    adc $03
    ror
    sec
    sbc #$04                ; 8px-wide cells, 16px-wide reticle
    bcs :+
    lda #$00
:   ldx $0728
    cpx #$02
    bne :+
    sec
    sbc LAIR_SHAKE_X
    bit LAIR_SHAKE_X
    bmi @shift_right
    bcs :+
    lda #$00
    beq :+
@shift_right:
    bcc :+
    lda #$F0
:   cmp #$F0
    bcc :+
    lda #$F0
:   sta $02
    jsr LockMakeFrontSlots8
    lda #$9B                ; rebased sprite pair ($9A in outdoor town 229 and non-town 132/133/181/184/255)
    ldx $0707
    beq :+
    cpx #$03
    bcs :+
    ldx IS_CLOUD_ROOM
    beq :+
    lda #$8D                ; indoor town R4 bank 183: LOCK at $8C so Magic Key ($9A) stays vanilla
:   sta $6501
    sta $6505
    lda $05                 ; blue/purple target (palette 3): red outline
    and #$03                ; anything else: palette 3's dark outline
    cmp #$03
    lda #$03
    bcc :+
    lda #$01
:   sta $6502
    ora #$40
    sta $6506
    lda $02
    sta $6503
    clc
    adc #$08
    sta $6507
    lda $00
    sta $6500
    sta $6504
@done:
    lda #$06
    jmp $FFCC

; Preserve occupied front entries in the earliest available shadow slots.
; If OAM is full, prefer the reticle over the last entries in sprite order.
LockMakeFrontSlots8:
    ldx #$00
    ldy #$08
@front:
    lda $6500,x
    cmp #$F0
    bcs @next_front
@find:
    lda $6500,y
    cmp #$F0
    bcs @move
    cpy #$F8
    bcs @move
    iny
    iny
    iny
    iny
    bne @find
@move:
    .repeat 4, i
    lda $6500+i,x
    sta $6500+i,y
    .endrep
    iny
    iny
    iny
    iny
@next_front:
    txa
    clc
    adc #$04
    tax
    cpx #$08
    bcc @front
    rts

; Steer fireball ($00/$01=X, $02=Y, $03=dir) toward target ($04/$05=X, $06=Y)
; by up to 3 px/frame per axis without overshooting. Preserves Y.
LockSteerOne8:
    lda $00
    sec
    sbc $04
    tax
    lda $01
    sbc $05
    bcs @x_ge
    lda $04
    sec
    sbc $00
    tax
    lda $05
    sbc $01
    bne @xr3
    cpx #$03
    bcc @xr_add
@xr3:
    ldx #$03
@xr_add:
    txa
    beq @do_y
    clc
    adc $00
    sta $00
    bcc :+
    inc $01
:   lda #$01
    sta $03
    bne @do_y
@x_ge:
    bne @xl3
    cpx #$03
    bcc @xl_sub
@xl3:
    ldx #$03
@xl_sub:
    txa
    beq @do_y
    sta $07
    lda $00
    sec
    sbc $07
    sta $00
    bcs :+
    dec $01
:   lda #$02
    sta $03
@do_y:
    lda $02
    cmp $06
    beq @sdone
    bcc @y_down
    sec
    sbc $06
    cmp #$03
    bcc :+
    lda #$03
:   sta $07
    lda $02
    sec
    sbc $07
    sta $02
    rts
@y_down:
    lda $06
    sec
    sbc $02
    cmp #$03
    bcc :+
    lda #$03
:   clc
    adc $02
    sta $02
@sdone:
    rts

.segment "PORTAL_BANK"
BarrelBreakTileByBank8:
    .byte $00, $61, $61, $00, $4C, $4E

; One BARREL slot's block probe for BarbaBarrelFind8 (unrolled per slot; same order and
; side effects as the old table loop). Falls through to the next slot on a miss.
.macro BARREL_FIND_SLOT tmr, ypos, xlo, xhi, vx
    .local next, ychk, xprobe, xsub
    lda tmr
    beq next
    lda ypos
    cpx #$01
    bcc ychk
    clc
    adc #$0F
    bcs next
ychk:
    cmp #$20
    bcc next
    cmp #$F0
    bcs next
    sta $39
    lda xlo
    sta $00
    lda xhi
    sta $01
    lda vx
    bmi xprobe
    lda $00
    clc
    adc #$0F
    sta $00
    bcc xprobe
    inc $01
xprobe:
    lda $00
    sec
    sbc $072C
    sta $03
    lda $01
    sbc $072A
    bne next
    lda $03
    cmp #$04
    bcc xsub
    sbc #$04
    .byte $2C
xsub:
    lda #$00
    jsr BarrelFindTile8
    bne next
    jmp BarrelFindHit8
next:
.endmacro

; Probe leading-edge corner X (0=top, 1=bottom) of any active BARREL's 16x16 outside border.
; Sets $0480 = #$F8 on miss, or ($047E, $0480) on a breakable block hit.
; Preserves X and returns to Bank 0 via $FFC5.
BarbaBarrelFind8:
    lda #$F8
    sta $0480
    lda $0786
    beq @miss
    lda $0707
    bne @chk_bank
    lda $0561
    ora $0706
    bne @chk_bank
@miss:
    jmp $FFC5
@chk_bank:
    ldy $0769
    cpy #$06
    bcs @miss
    lda BarrelBreakTileByBank8,y
    beq @miss
    BARREL_FIND_SLOT $6688, $669B, $6689, $668A, $668C
    BARREL_FIND_SLOT $66D6, $66DC, $66D7, $66D8, $66DA
    BARREL_FIND_SLOT $66DF, $66E5, $66E0, $66E1, $66E3
    jmp $FFC5

BarrelFindHit8:
    lda $39
    sec
    sbc #$03
    sta $0480
    jmp $FFC5

; A = column offset (0..11) inside the screen; looks up the tile at ($072A/$072C + A + 4, $39).
; Returns Z=1 when it is this palace's breakable block. Preserves X.
BarrelFindTile8:
    sta $047E
    clc
    adc #$04
    adc $072C
    sta $5D
    lda $072A
    adc #$00
    sta $4B
    txa
    pha
    ldx #$10
    ldy #$1C
    jsr $EAE8
    tay
    pla
    tax
    tya
    ldy $0769
    cmp BarrelBreakTileByBank8,y
    rts

; Check leading edge of rolling BARREL against solid tiles (Y+4, Y+11) and
; bottom edge (X+3, X+12 at Y+16) against solid floor tiles.
; Skips glove-breakable blocks on walls when Barba has the Glove ($0786 != 0) so BarbaBlocks breaks them,
; while keeping breakable blocks solid as floor underneath.
; Returns C=1 on wall hit, C=0 otherwise, and $00 bit 0 = floor solid, swapping back to Bank 1.
CheckBarrelWall8:
    lda $0769
    sec
    sbc #$01
    cmp #$05
    bcs @wall_ret
    lda ARCADE_BARREL_XHI
    cmp #$04
    bcs @wall_ret
    lda ARCADE_BARREL_Y
    cmp #$10
    bcc @wall_ret
    cmp #$E0
    bcc :+
@wall_ret:
    lda #$00
    sta $00
    rts
:   cmp #$20
    bcc @floor_probe
    cmp #$D0
    bcs @floor_probe
    lda ARCADE_BARREL_XLO
    bit ARCADE_BARREL_VX
    bmi @left_edge
    clc
    adc #$0E                ; right leading edge (X + 14)
    jmp @x_carry
@left_edge:
    clc
    adc #$01                ; left leading edge (X + 1)
@x_carry:
    sta $5D
    lda ARCADE_BARREL_XHI
    adc #$00
    cmp #$04
    bcs @floor_probe
    sta $4B
    lda ARCADE_BARREL_Y
    clc
    adc #$04
    sta $39
    ldx #$10
    ldy #$1C
    jsr $EAE8
    jsr @filter_break
    jsr @chk_solid8
    bcs @has_wall
    lda ARCADE_BARREL_Y
    and #$0F
    cmp #$05
    bcc @floor_probe        ; Y+4 and Y+11 share the same 16px tile row
    lda ARCADE_BARREL_Y
    clc
    adc #$0B
    sta $39
    ldx #$10
    ldy #$1C
    jsr $EAE8
    jsr @filter_break
    jsr @chk_solid8
    bcc @floor_probe
@has_wall:
    lda #$01
    sta $00                 ; bit 0 = wall hit
    rts
@floor_probe:
    bit ARCADE_BARREL_FALL
    bmi @wall_ret           ; rising barrel ignores floor
    lda ARCADE_BARREL_Y
    clc
    adc #$10
    sta $39
    lda ARCADE_BARREL_XLO
    clc
    adc #$03                ; left floor probe (X + 3, Y + 16)
    sta $5D
    lda ARCADE_BARREL_XHI
    adc #$00
    sta $4B
    ldx #$10
    ldy #$1C
    jsr $EAE8
    jsr @chk_solid8
    bcs @has_floor
    lda ARCADE_BARREL_XLO
    and #$0F
    cmp #$04
    bcc @wall_miss          ; X+3 and X+12 share the same 16px tile column
    lda ARCADE_BARREL_XLO
    clc
    adc #$0C                ; right floor probe (X + 12, Y + 16)
    sta $5D
    lda ARCADE_BARREL_XHI
    adc #$00
    sta $4B
    ldx #$10
    ldy #$1C
    jsr $EAE8
    jsr @chk_solid8
    bcc @wall_miss
@has_floor:
    lda #$02
    sta $00                 ; bit 1 = floor solid
    rts
@wall_miss:
    lda #$00
    sta $00
    rts

@chk_solid8:
    cmp #$41
    bcc @not_solid          ; <= $40 (air / bg)
    jsr IsBarrelLava8
    bcs @not_solid          ; palace lava is never solid (barrel sinks into it)
    pha
    ldy $0769
    lda BarrelSolidOff8-1,y
    sta $02
    pla
    pha
    and #$C0
    asl
    rol
    rol                     ; A = 1 ($41..$7F), 2 ($80..$BF), 3 ($C0..$FF); C = 0
    adc $02
    tay
    pla
    cmp BarrelSolidTbl8-1,y
    rts
@not_solid:
    clc
    rts

@filter_break:
    ldy $0786
    beq @f_done
    ldy $0707
    bne @f_chk
    ldy $0561
    bne @f_chk
    ldy $0706
    beq @f_done
@f_chk:
    ldy $0769
    cpy #$06
    bcs @f_done
    cmp BarrelBreakTileByBank8,y
    bne @f_done
    lda #$40                ; treat breakable block as air so BarbaBlocks breaks it
@f_done:
    rts

BarrelSolidOff8:
    .byte 0, 0, 3, 6, 9
BarrelSolidTbl8:
    .byte $52, $8F, $C9
    .byte $53, $FF, $E5
    .byte $4B, $85, $D1
    .byte $4C, $88, $C5

BarrelBurstY8:
    .byte 0, 3, 5, 6, 7, 7, 6, 5, 3, 1, $FE, $FB, $F8, $F5

LavaSplashCrownY8:
    .byte 2, 6, 9, 11, 12, 12, 10, 8, 5, 2, 0
LavaSplashOuterY8:
    .byte 1, 5, 8, 10, 12, 13, 13, 12, 10, 8, 5, 2, $FF, $FC, $F9, $F6

TickBarrelBurst8:
    ldx ARCADE_BARREL_BURST
    beq BurstHide8
    bpl @wall_burst
    jmp TickLavaSplash8
@wall_burst:
    dex
    stx ARCADE_BARREL_BURST
    beq BurstHide8
    lda #$0D
    sec
    sbc ARCADE_BARREL_BURST ; age = 0..12
    tay
    lda BARREL_BURST_Y
    sec
    sbc BarrelBurstY8,y
    sta $02
    tya
    pha                     ; save age
    eor #$FF
    sec
    adc BARREL_BURST_XLO    ; X - age
    sta $00
    lda BARREL_BURST_XHI
    sbc #$00
    sta $01
    tya
    and #$02
    beq :+
    ldy #$81
    bne :++
:   ldy #$01
:   lda #$88                ; universal 8x16 splatter/debris sprite
    ldx #$F0
    jsr DrawBurstSprite8
    pla
    tay
    clc
    adc #$08
    adc BARREL_BURST_XLO    ; X + 8 + age
    sta $00
    lda BARREL_BURST_XHI
    adc #$00
    sta $01
    tya
    and #$02
    beq :+
    ldy #$41
    bne :++
:   ldy #$C1
:   lda #$88
    ldx #$F4
    jsr DrawBurstSprite8
BurstRet18:
    lda #$01
    jmp $FFCC
BurstHide8:
    lda #$F8
    sta $02D0
    sta $02D4
    sta $02F0
    sta $02F4
    bne BurstRet18

; 4-sprite lava splash (bit 7 of ARCADE_BARREL_BURST = $92..$81 -> 18 frames, age 0..17):
;   $F0/$F4: 16x16 erupting lava crown ($88 burst debris, H-mirrored) for ages 0..10
;   ($F8/$FC are the side-view HUD meter slots: the splash never writes them.)
;   $D0/$D4: outer wide-arcing molten droplets ($86 DOUBLE sparks) for ages 0..15
TickLavaSplash8:
    dex
    txa
    and #$7F
    bne @splash_active
    lda #$00
    sta ARCADE_BARREL_BURST
    beq BurstHide8
@splash_active:
    stx ARCADE_BARREL_BURST
    lda #$91
    sec
    sbc ARCADE_BARREL_BURST ; age = 0..17
    sta $06
    ; --- Center crown ($88, ages 0..10) ---
    cmp #$0B
    bcc @draw_crown
    lda #$F8
    sta $02F0
    sta $02F4
    bcs @do_inner
@draw_crown:
    tay
    lda BARREL_BURST_Y
    sec
    sbc LavaSplashCrownY8,y
    sta $02
    lda #$01
    cpy #$07
    bcc :+
    lda #$21
:   sta $07
    lda BARREL_BURST_XLO
    sta $00
    lda BARREL_BURST_XHI
    sta $01
    ldy $07
    lda #$88
    ldx #$F0
    jsr DrawBurstSprite8
    lda BARREL_BURST_XLO
    clc
    adc #$08
    sta $00
    lda BARREL_BURST_XHI
    adc #$00
    sta $01
    lda $07
    ora #$40
    tay
    lda #$88
    ldx #$F4
    jsr DrawBurstSprite8
@do_inner:
    ; --- Outer wide droplets ($86, ages 0..15) ---
    lda $06
    cmp #$10
    bcc @draw_outer
    lda #$F8
    sta $02D0
    sta $02D4
    jmp BurstRet18
@draw_outer:
    tay
    lda BARREL_BURST_Y
    sec
    sbc LavaSplashOuterY8,y
    sta $02
    lda #$01
    cpy #$0B
    bcc :+
    lda #$21
:   sta $07
    tya
    lsr
    clc
    adc $06
    adc #$02                ; dx = 2 + age + (age >> 1)
    sta $05
    lda BARREL_BURST_XLO
    sec
    sbc $05
    sta $00
    lda BARREL_BURST_XHI
    sbc #$00
    sta $01
    ldy $07
    lda #$78
    ldx #$D0
    jsr DrawBurstSprite8
    lda BARREL_BURST_XLO
    clc
    adc #$0A
    adc $05
    sta $00
    lda BARREL_BURST_XHI
    adc #$00
    sta $01
    lda $07
    ora #$40
    tay
    lda #$78
    ldx #$D4
    jsr DrawBurstSprite8
    jmp BurstRet18

DrawBurstSprite8:
    pha
    lda $00
    sec
    sbc $072C
    sta $03
    lda $01
    sbc $072A
    bne @bhid
    lda $02
    sta $0200,x
    pla
    sta $0201,x
    tya
    sta $0202,x
    lda $03
    sta $0203,x
    rts
@bhid:
    pla
    lda #$F8
    sta $0200,x
    rts


BarrelBounceTbl8:
    .byte 0, 1, 2, 3, 4, 4, 4, 4, 4, 4, 3, 2, 1, 0, 0, 0
; Second bounce uses the same cadence with a rounded 8px crest.
BarrelSecondBounceTbl8:
    .byte 0, 2, 4, 6, 7, 8, 8, 8, 8, 7, 6, 4, 2, 0, 0, 0
; Initial ARCADE_BARREL_FALL when leaving a ledge mid-bounce, indexed by bounce phase (0..15).
; Rising phases (1..4) and apex (5..9) continue arcing via negative FALL before gravity pulls down.
BarrelLedgeFall8:
    .byte $01, $FA, $FB, $FC, $FD, $FE, $FE, $FE
    .byte $FF, $FF, $01, $01, $01, $01, $01, $01

; Indexed by barrel X & $0F after this tick's move. Bit 0 (moving right) / bit 1 (moving left)
; set = none of CheckBarrelWall8's probe columns (X+0 room edge, X+3/X+12 floor, X+14 right or
; X+1 left leading edge) crossed a 16px tile boundary during a move of up to 2px, so the
; previous tick's result still holds while Y is unchanged.
BarrelProbeSkip8:
    .byte $02, $02, $00, $00, $02, $02, $03, $03
    .byte $03, $03, $03, $01, $01, $00, $00, $01

; Swap Slot 0 ($6688..$66D5) with Slot 1 (X=0) or Slot 2 (X=9).
; Straight-line copy: clobbers A and Y only (~150 cycles vs ~690 for the old table loop).
.macro SWAP_BARREL_BYTE a0, a1
    lda a0
    ldy a1
    sta a1
    sty a0
.endmacro
SwapBarrelSlot8:
    cpx #$00
    bne @slot2
    SWAP_BARREL_BYTE $6688, $66D6
    SWAP_BARREL_BYTE $6689, $66D7
    SWAP_BARREL_BYTE $668A, $66D8
    SWAP_BARREL_BYTE $668B, $66D9
    SWAP_BARREL_BYTE $668C, $66DA
    SWAP_BARREL_BYTE $668D, $66DB
    SWAP_BARREL_BYTE $669B, $66DC
    SWAP_BARREL_BYTE $669D, $66DD
    SWAP_BARREL_BYTE $66D5, $66DE
    rts
@slot2:
    SWAP_BARREL_BYTE $6688, $66DF
    SWAP_BARREL_BYTE $6689, $66E0
    SWAP_BARREL_BYTE $668A, $66E1
    SWAP_BARREL_BYTE $668B, $66E2
    SWAP_BARREL_BYTE $668C, $66E3
    SWAP_BARREL_BYTE $668D, $66E4
    SWAP_BARREL_BYTE $669B, $66E5
    SWAP_BARREL_BYTE $669D, $66F8
    SWAP_BARREL_BYTE $66D5, $66F9
    rts

SpawnBarrel8:
    lda ARCADE_BARREL_TMR
    bne @try_s1
    lda #$00
    beq @do_spawn
@try_s1:
    lda BARREL1_TMR
    bne @try_s2
    lda #$01
    bne @do_spawn
@try_s2:
    lda #$02
@do_spawn:
    pha
    beq @in_slot0
    cmp #$01
    bne @pre_s2
    ldx #$00
    beq @pre_swap
@pre_s2:
    ldx #$09
@pre_swap:
    jsr SwapBarrelSlot8
@in_slot0:
    jsr @spawn_barrel0
    pla
    beq @ret1
    cmp #$01
    bne @move_s2
    ldx #$00
    beq @move_swap
@move_s2:
    ldx #$09
@move_swap:
    jsr SwapBarrelSlot8
@ret1:
    lda #$01
    jmp $FFCC

@spawn_barrel0:
    lda #$80
    sta ARCADE_BARREL_TMR
    lda $29                 ; start at Barba's head (32px above floor) and toss up slightly
    sec
    sbc #$10
    bcs :+
    lda #$00
:   sta ARCADE_BARREL_Y
    sta ARCADE_BARREL_DRAW_Y
    ldx $9F
    cpx #$01
    beq @barrel_right
    lda $4D                 ; facing left: spawn 8px ahead of body at snout
    sec
    sbc #$08
    sta ARCADE_BARREL_XLO
    lda $3B
    sbc #$00
    sta ARCADE_BARREL_XHI
    lda #$FE
    bne @barrel_vx
@barrel_right:
    lda $4D                 ; facing right: spawn 8px ahead of body at snout
    clc
    adc #$08
    sta ARCADE_BARREL_XLO
    lda $3B
    adc #$00
    sta ARCADE_BARREL_XHI
    lda #$02
@barrel_vx:
    sta ARCADE_BARREL_VX
    lda #$00
    sta ARCADE_BARREL_VY
    lda #$FA                ; -6 frames: initial upward throw arc before falling
    sta ARCADE_BARREL_FALL
    lda #$03
    sta ARCADE_BARREL_STAGE
    rts

; Step barrel slot Y (0..2) in Bank 8. Returns $00/$01 (X), $02 (Y), $06 (VX), $07 (1=alive, 0=dead).
TickBarrelStep8:
    tya
    pha
    beq @step_run
    cmp #$01
    bne @swap_in2
    ldx #$00
    beq @swap_in
@swap_in2:
    ldx #$09
@swap_in:
    jsr SwapBarrelSlot8
@step_run:
    jsr @tick_one
    pla
    beq @done_step
    cmp #$01
    bne @swap_out2
    ldx #$00
    beq @swap_out
@swap_out2:
    ldx #$09
@swap_out:
    jsr SwapBarrelSlot8     ; A/Y only: the $00-$02/$06/$07 results survive
@done_step:
    lda #$01
    jmp $FFCC

@tick_one:
    lda ARCADE_BARREL_TMR
    beq @clr_done
    bit ARCADE_BARREL_STAGE
    bpl @alive
    jmp @lava_sink
@clr_done:
    lda #$00
    sta ARCADE_BARREL_TMR
    sta $07
    rts
@alive:
    lda $12
    lsr                     ; C = odd frame
    lda ARCADE_BARREL_VX
    bpl @pos_x
    bcc :+
    lda #$FF                ; -1px on odd frames (-1.5 px/frame avg)
:   clc
    adc ARCADE_BARREL_XLO
    sta ARCADE_BARREL_XLO
    bcs @chk_fall
    dec ARCADE_BARREL_XHI
    bcc @chk_fall
@pos_x:
    bcc :+
    lda #$01                ; +1px on odd frames (+1.5 px/frame avg)
:   clc
    adc ARCADE_BARREL_XLO
    sta ARCADE_BARREL_XLO
    bcc @chk_fall
    inc ARCADE_BARREL_XHI
@chk_fall:
    lda ARCADE_BARREL_FALL
    beq @chk_wall
    bpl @fall_down
    cmp #$FC
    bcs :+
    dec ARCADE_BARREL_Y     ; -2px/frame at launch ($FA, $FB)
:   cmp #$FF
    beq :+
    dec ARCADE_BARREL_Y     ; -1px/frame approaching apex ($FC..$FE)
:   lda ARCADE_BARREL_Y
    cmp #$10
    bcs :+
    lda #$10
    sta ARCADE_BARREL_Y
:   inc ARCADE_BARREL_FALL
    bne @chk_wall
    lda #$01                ; apex reached -> start downward fall
    sta ARCADE_BARREL_FALL
    bne @chk_wall
@fall_down:
    cmp #$10
    bcs :+
    inc ARCADE_BARREL_FALL
:   lda ARCADE_BARREL_FALL
    lsr
    lsr
    sec                     ; +1 => 1..5 px/frame downward velocity
    adc ARCADE_BARREL_Y
    sta ARCADE_BARREL_Y
    cmp #$E0
    bcs @clr_done
@chk_wall:
    lda ARCADE_BARREL_FALL
    bne @probe              ; airborne: always probe
    lda ARCADE_BARREL_XLO   ; rolling on the floor (Y unchanged): reuse last tick's
    and #$0F                ; "floor, no wall" unless a probe column changed
    tay
    lda BarrelProbeSkip8,y
    bit ARCADE_BARREL_VX
    bpl :+
    lsr                     ; moving left: bit 1
:   lsr
    bcc @probe
    lda #$01                ; same tiles as last tick: floor solid, no wall
    sta $00
    bne @chk_floor
@probe:
    jsr CheckBarrelWall8
    lsr $00
    bcc @chk_floor
    lda ARCADE_BARREL_XLO
    sta BARREL_BURST_XLO
    lda ARCADE_BARREL_XHI
    sta BARREL_BURST_XHI
    lda ARCADE_BARREL_Y
    sta BARREL_BURST_Y
    lda #$0E                ; 14-frame shatter particle burst
    sta ARCADE_BARREL_BURST
    lda #$10
    sta $07FD               ; noise explosion SFX (L9123)
    lda #$0A
    sta $07F5               ; 10-frame tail chunk (Y=5..1) for barrel shatter
    jmp @clr_done
@chk_floor:
    lda $00                 ; bit 0 = floor solid under barrel
    bne @on_floor
    lda ARCADE_BARREL_FALL
    bne @falling_draw
    lda ARCADE_BARREL_DRAW_Y
    sta ARCADE_BARREL_Y
    lda ARCADE_BARREL_VY
    and #$0F
    tax
    lda BarrelLedgeFall8,x
    sta ARCADE_BARREL_FALL
    bmi @ledge_rise
    inc ARCADE_BARREL_Y
    bne @falling_draw
@ledge_rise:
    cmp #$FE
    bcs @falling_draw
    lda ARCADE_BARREL_Y
    cmp #$11
    bcc @falling_draw
    dec ARCADE_BARREL_Y
@falling_draw:
    lda ARCADE_BARREL_Y
    jmp @set_draw_y
@on_floor:
    lda ARCADE_BARREL_FALL
    beq @bounce
    bmi @falling_draw
    lda ARCADE_BARREL_Y
    and #$F0
    sta ARCADE_BARREL_Y
    lda #$00
    sta ARCADE_BARREL_FALL
    sta ARCADE_BARREL_VY
@bounce:
    lda ARCADE_BARREL_STAGE
    beq @half_rate
    cmp #$03
    bne @step_vy
@half_rate:
    lda $12
    lsr
    bcc @step_vy            ; stages 3 & 0 advance every 2nd frame (32-frame heavy cadence)
    lda ARCADE_BARREL_VY
    and #$0F
    bpl @have_vy            ; a held phase zero is still the start of this bounce
@step_vy:
    inc ARCADE_BARREL_VY
    lda ARCADE_BARREL_VY
    and #$0F
    bne @have_vy
    lda ARCADE_BARREL_STAGE
    beq @roll_boost
    dec ARCADE_BARREL_STAGE
@roll_boost:
    lda $051A               ; new bounce: pick random +0..+2px peak boost
    and #$03
    cmp #$03
    bcc :+
    lda #$01
:   asl
    asl
    asl
    asl
    sta ARCADE_BARREL_VY    ; phase = 0, bits 4..5 = boost (0, 1, or 2)
    lda #$00
@have_vy:
    tax
    lda BarrelBounceTbl8,x
    ldy ARCADE_BARREL_STAGE
    beq @normal_bounce
    cpy #$03
    beq @big_bounce
    cpy #$02
    beq @med_bounce
    jmp @no_boost           ; stage 1 (3rd bounce): 1x (up to 4px)
@big_bounce:
    sta $03                 ; stage 3 (1st bounce): 2.5x (up to 10px)
    asl
    lsr $03
    adc $03
    bcc @no_boost
@med_bounce:
    lda BarrelSecondBounceTbl8,x
    bpl @no_boost
@normal_bounce:
    lsr
    lsr                     ; 0 normally, 1 at crest (phases 4..9)
    beq @no_boost
    sta $03
    lda ARCADE_BARREL_VY
    lsr
    lsr
    lsr
    lsr
    and #$01                ; +0 or +1px -> 1..2px heavy roll rumble
    clc
    adc $03
@no_boost:
    sta $03
    lda ARCADE_BARREL_Y
    sec
    sbc $03
@set_draw_y:
    sta ARCADE_BARREL_DRAW_Y
    lda ARCADE_BARREL_FALL
    beq @not_in_lava        ; rolling on solid floor: lava is never solid, so it must leave the floor first
    lda $0707
    cmp #$03
    bcc @not_in_lava
    lda ARCADE_BARREL_DRAW_Y
    cmp #$20
    bcc @not_in_lava
    cmp #$D8
    bcs @not_in_lava
    lda ARCADE_BARREL_XLO
    clc
    adc #$08
    sta $5D
    lda ARCADE_BARREL_XHI
    adc #$00
    cmp #$04
    bcs @not_in_lava
    sta $4B
    lda ARCADE_BARREL_DRAW_Y
    clc
    adc #$04
    sta $39
    ldx #$10
    ldy #$1C
    jsr $EAE8
    jsr IsBarrelLava8
    bcc @not_in_lava
    lda $39
    and #$F0
    sta ARCADE_BARREL_Y
    lda #$80
    sta ARCADE_BARREL_STAGE
    lda #$00
    sta ARCADE_BARREL_VY
    sta ARCADE_BARREL_FALL
    lda ARCADE_BARREL_XLO
    sta BARREL_BURST_XLO
    lda ARCADE_BARREL_XHI
    sta BARREL_BURST_XHI
    lda ARCADE_BARREL_Y
    sec
    sbc #$04
    sta BARREL_BURST_Y
    lda #$92                ; bit 7 + 18 frames: 6-sprite lava splash
    sta ARCADE_BARREL_BURST
    jmp @sink_no_x
@not_in_lava:
    lda ARCADE_BARREL_DRAW_Y
    sta $02
    lda ARCADE_BARREL_XLO
    sta $00
    lda ARCADE_BARREL_XHI
    sta $01
    lda ARCADE_BARREL_VX
    sta $06
    lda #$01
    sta $07
    rts

@lava_sink:
    lda $12
    lsr
    bcs @sink_no_x
    lda ARCADE_BARREL_VX
    bpl @sink_pos_x
    dec ARCADE_BARREL_XLO
    lda ARCADE_BARREL_XLO
    cmp #$FF
    bne @sink_no_x
    dec ARCADE_BARREL_XHI
    jmp @sink_no_x
@sink_pos_x:
    inc ARCADE_BARREL_XLO
    bne @sink_no_x
    inc ARCADE_BARREL_XHI
@sink_no_x:
    ldx ARCADE_BARREL_VY
    cpx #$17
    bcc :+
    jmp @clr_done
:   inc ARCADE_BARREL_VY
    lda BarrelLavaSinkTbl8,x
    clc
    adc ARCADE_BARREL_Y
    cmp #$E8
    bcc :+
    jmp @clr_done
:   sta $02
    sta ARCADE_BARREL_DRAW_Y
    lda ARCADE_BARREL_XLO
    sta $00
    lda ARCADE_BARREL_XHI
    sta $01
    lda ARCADE_BARREL_VX
    sta $06
    lda #$21
    sta $07
    rts

; Return C=1 if metatile A is palace lava ($83 in P1-6/GP), else C=0.
IsBarrelLava8:
    ldy $0707
    cpy #$03
    bcc @not_lava
    cmp #$83
    beq @is_lava
@not_lava:
    clc
    rts
@is_lava:
    sec
    rts

; Plunge into lava, splash back up slightly (frames 4..10), then sink behind solid lava.
BarrelLavaSinkTbl8:
    .byte 2, 4, 6, 7
    .byte 6, 4, 3, 2, 2, 3, 4
    .byte 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16
.endif ; !LINK_MODE
