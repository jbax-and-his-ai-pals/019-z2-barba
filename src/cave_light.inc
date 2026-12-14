; Dark cave firelight envelope + rounded fireball glow halo.
; CaveFireLightHop6 (Bank 6, BANK6_HAZE) gates on West Hyrule / Death Mountain
; side-view ($0736=$0B, $0707=0) without the Candle ($0785=0) under the dark
; grotto palette ($07AF & $38 == $08). Fast-returns in Bank 6 with 0 bank
; switches when idle; otherwise hops to CaveFireLight1 in BANK1_SOULS.
;
; 1. Glow halo: checks live fireball RAM ($8D, $8E, $6400, $6410, $6420) and
;    places a rounded, stippled behind-BG OAM halo ($87, Pal 2, rotating flip)
;    in free shadow slots (CLOUD_OAM_START down to $60) behind each live fireball.
; 2. Envelope lighting: computes target intensity 0..9 from live fireball count
;    (1->4, 2->6, 3->8, 4-5->9 capped), ignites immediately to dim ember (1),
;    swells (+1 / 3 frames) to crescendo with subtle top-end PRNG shimmer,
;    descends as fireballs expire, and fades smoothly (-1 / 2 frames) back to
;    cold blue (0) when no fireballs remain. Applies palettes directly in VBlank
;    (CaveApplyPalHop6 -> CaveApplyPal2) and $2001 emphasis below scanline 31
;    via CAVE_LIGHT_DISP ($6741).
CAVE_GLOW_ON    = $64FF         ; bits 0..3 = Cur (0..9), bits 4..7 = Tick (0..3)
CAVE_PAL_PEND   = $635F         ; bits 0..3 = pending level+1 (1..10), bit 7 = Barba defer
CAVE_LIGHT_DISP = $6741         ; bits 0..3 = Disp (0..9), bits 5..7 = $2001 emph ($00/$20/$E0)

.segment "BANK6_HAZE"

CaveFireLightHop6:
    lda $0736
    cmp #$0B
    beq @in_sideview
    cmp #$09
    beq @chk_trans
    cmp #$0A
    bne @not_dark
@chk_trans:
    lda SD_ACTIVE
    beq @not_dark
    lda SD_DARK_ROOM
    bne @done
    beq @not_dark
@in_sideview:
    lda $074C
    ora $0524
    bne @done
    lda SD_ACTIVE
    beq @chk_fire
    lda $0785
    ora $0726
    bne @chk_fire
    lda SD_DARK_ROOM
    bne @hop1
@chk_fire:
    lda $8D
    ora $8E
.ifndef LINK_MODE
    ora EXTRA_LIVE
.endif
    ora CAVE_GLOW_ON
    ora CAVE_PAL_PEND
    beq @done
@chk_room:
    lda $0707
    ora $0785
    ora $0726
    bne @chk_double
    lda $07AF
    and #$38
    cmp #$08
    beq @hop1
@chk_double:
    lda $0707
    cmp #$01
    beq @not_dark
    cmp #$02
    beq @not_dark
    lda ARCADE_ACTIVE_LO
    and #$04
    bne @hop1
@not_dark:
    lda #$00
    sta CAVE_GLOW_ON
    sta CAVE_PAL_PEND
    sta CAVE_LIGHT_DISP
@done:
    rts
@hop1:
    jmp CaveFireLightHop1_6

.segment "BANK6"
CaveFireLightHop1_6:
    lda #>(CaveFireLight1 - 1)
    pha
    lda #<(CaveFireLight1 - 1)
Bank1Hop6_Cave:
    pha
    lda #$08
    jmp $FFCC

.segment "BANK6"

CaveEmph6:
    lda $0524
    bne :+
    lda CAVE_LIGHT_DISP
    and #$E0
    beq :+
    ora $FE
    sta IRQ_MASK
:
    rts

.segment "BANK6"

CaveApplyPalHop6:
    lda $0726
    ora $0524
    bne @skip_pal
    jsr @hop2
    jmp VblankHudReset6
@skip_pal:
    rts
@hop2:
    lda #>(CaveApplyPal2 - 1)
    pha
    lda #<(CaveApplyPal2 - 1)
    pha
    lda #$0C
    jmp $FFCC

.segment "PORTAL_BANK"

CaveFireLight1:
    lda $12
    lsr
    tay
    lda ARCADE_ACTIVE_LO
    and #$04
    bne :+
    tya
    lsr
    tay
:   tya
    and #$03
    tay
    lda CaveHaloDx,y
    sta $00                     ; halo dx (-1 / 0 / +1)
    lda CaveHaloDy,y
    sta $01                     ; halo dy (-1 / 0 / +1)
    lda CaveHaloFlip,y
    sta $05                     ; rotating H/V-flip ($00/$40/$C0/$80)
    lda #$00
    sta $02                     ; live fireball count
    ldx HALO_OAM_START          ; scan below Barba's trail down to $60
    lda $8D
    beq :+
    bmi :+
    ldy #$38
    jsr CaveTryHalo1
:   lda $8E
    beq :+
    bmi :+
    ldy #$40
    jsr CaveTryHalo1
.ifndef LINK_MODE
:   lda EXTRA_LIVE
    beq @after_halos
    lda $6400
    beq :+
    bmi :+
    ldy #$3C
    jsr CaveTryHalo1
:   lda $6410
    beq :+
    bmi :+
    ldy #$44
    jsr CaveTryHalo1
:   lda $6420
    beq @after_halos
    bmi @after_halos
    ldy #$48
    jsr CaveTryHalo1
.else
:
.endif
@after_halos:
    lda SD_ACTIVE
    beq @vanilla_dark_chk
    lda $0785
    ora $0726
    bne @clear_cave
    lda SD_DARK_ROOM
    bne @in_dark
@vanilla_dark_chk:
    lda $0707
    ora $0785
    ora $0726
    bne @clear_cave
    lda $07AF
    and #$38
    cmp #$08
    beq @in_dark
@clear_cave:
    lda #$00
    sta CAVE_GLOW_ON
    sta CAVE_PAL_PEND
    sta CAVE_LIGHT_DISP
    jmp @done
@in_dark:
    lda SD_ACTIVE
    beq :+
    stx $06                     ; preserve halo OAM cursor across DarkEnemyOam1
    jsr DarkEnemyOam1
:   ldx $02                     ; live fireball + enemy fire count
    cpx #$06
    bcc :+
    ldx #$05                    ; clamp to CaveCountToTarget max index (5)
:   lda INFERNO_TIMER
    beq :+
    cpx #$04
    bcs :+
    ldx #$04
:   lda CaveCountToTarget,x
    sta $03                     ; Target (0..9)
    lda CAVE_GLOW_ON
    and #$0F
    sta $04                     ; Cur (0..9)
    lda CAVE_GLOW_ON
    lsr
    lsr
    lsr
    lsr
    tay                         ; Tick (0..3)
    lda $03
    beq @no_fb
    lda $04
    bne @chk_slew
    lda #$01                    ; immediate dim ember ignition on frame 0
    sta $04
    ldy #$00
    beq @store_env
@chk_slew:
    cmp $03
    beq @at_target
    bcc @ramp_up
    iny
    cpy #$03                    ; descend 1 step every 3 frames
    bcc @store_env
    dec $04
    ldy #$00
    beq @store_env
@ramp_up:
    iny
    cpy #$03                    ; swell 1 step every 3 frames
    bcc @store_env
    inc $04
    ldy #$00
    beq @store_env
@at_target:
    ldy #$00
    beq @store_env
@no_fb:
    lda $04
    beq @store_env
    iny
    cpy #$02                    ; smooth ember fadeout: -1 step every 2 frames
    bcc @store_env
    dec $04
    ldy #$00
@store_env:
    tya
    asl
    asl
    asl
    asl
    ora $04
    sta CAVE_GLOW_ON
    ; Top-end gentle shimmer when >=3 fireballs and Cur == 9:
    ; hold each state for >=8 frames, occasionally breathing 9 <-> 8 ($20 tint).
    lda $04
    cpx #$03
    bcc @no_flicker
    cmp #$09
    bcc @no_flicker
    lda $12
    and #$07
    beq @roll_flicker
    lda CAVE_LIGHT_DISP
    and #$0F
    cmp #$08
    bcs @no_flicker
@roll_flicker:
    lda $051A
    and #$03
    bne @flick_max
    lda #$08
    bne @no_flicker
@flick_max:
    lda #$09
@no_flicker:
    tax                         ; X = Disp (0..9)
    lda CAVE_LIGHT_DISP
    and #$0F
    sta $06                     ; prev Disp
    txa
    ora CaveLevelToEmph,x       ; Emph | Disp (Disp in 0..9)
    sta CAVE_LIGHT_DISP
    cpx $06
    bne @queue_disp
    lda CAVE_PAL_PEND
    bpl @done
    lda $074B
    ora $070F
    bne @done
@queue_disp:
    txa
    clc
    adc #$01                    ; pending = Disp + 1 (1..10)
    sta $06
    lda $074B
    ora $070F
    beq @set_pend
    lda $06
    ora #$80
    sta $06
@set_pend:
    lda $06
    sta CAVE_PAL_PEND
@done:
    lda #$06
    jmp $FFCC

CaveTryHalo1:
    lda $6501,y                 ; confirm fireball tile ($85) without touching X
    cmp #$85
    bne @done
    inc $02
    jsr CaveFindFreeOam1
    bcs @done
    jmp CavePlaceHalo1
@done:
    rts

; Place a behind-BG dark-cave halo for an already-counted enemy fire sprite at $6500,y.
; Preserves $00, $01, $05; updates X (free OAM cursor) and increments $02.
CaveTryEnemyHalo1:
    inc $02
    jsr CaveFindFreeOam1
    bcs :+
    jmp CavePlaceDarkHalo1
:   rts

; Compute halo (Y, X) into ($03, $04) from $6500,y and scan X down to $60 for a free OAM slot.
; Returns C=0 if ready at $6500,x, C=1 if off-bounds or no slot.
CaveFindFreeOam1:
    lda $6500,y                 ; fireball Y
    cmp #$F0
    bcs @fail
    clc
    adc $01                     ; + dy
    cmp #$10
    bcc @fail
    cmp #$F0
    bcs @fail
    sta $03                     ; halo Y
    lda $6503,y                 ; fireball X
    cmp #$02
    bcc @fail
    cmp #$FE
    bcs @fail
    clc
    adc $00                     ; + dx
    sta $04                     ; halo X
@find_oam:
    cpx #$60
    bcc @fail
    lda $6500,x
    cmp #$EF
    bcs @ok
    txa
    sbc #$03                    ; C=0 from cmp #$EF -> subtracts 4
    tax
    bcs @find_oam
@fail:
    sec
    rts
@ok:
    clc
    rts

CavePlaceHalo1:
    lda ARCADE_ACTIVE_LO
    and #$04
    beq CavePlaceDarkHalo1
    ; DOUBLE active: place fireball ($85) behind in $6500,x with 4f H / 8f V rotate (Pal 0),
    ; and place corner sparks ($87) in front at $6500,y with 1px orbit, 2f H/V rotate, Pal 0/1.
    lda $6500,y
    sta $6500,x
    lda #$85
    sta $6501,x
    lda $12
    and #$0C
    asl
    asl
    asl
    asl
    sta $6502,x
    lda $6503,y
    sta $6503,x
    dex
    dex
    dex
    dex
    lda $03
    sta $6500,y
    lda #$79
    sta $6501,y
    lda $12
    lsr
    and #$01
    eor $05
    sta $6502,y
    lda $04
    sta $6503,y
    rts
CavePlaceDarkHalo1:
    lda $03
    sta $6500,x
    lda #$79                    ; corner sparks / halo tile ($86/$87 in side-view banks)
    sta $6501,x
    lda #$22                    ; behind BG ($20) + Sprite Palette 2 ($02)
    eor $05                     ; rotating H/V-flip
    sta $6502,x
    lda $04
    sta $6503,x
    dex
    dex
    dex
    dex
    rts

.segment "BANK12"
; 4 palettes x 18 bytes = 72 bytes:
;   BG1(3), BG2(3), BG3(3), Pal2(3), Pal3(3), Pal0/Barba(3)
; Combined with $2001 emphasis ($E0/$20/$00) for 10 smooth levels (0..9):
;   Disp 0 -> Pal 0 ($00); Disp 1-3 -> Pal 1 ($E0/$20/$00);
;   Disp 4-6 -> Pal 2 ($E0/$20/$00); Disp 7-9 -> Pal 3 ($E0/$20/$00).
CaveLightPalettes:
    ; Pal 0 (Disp 0): Cold unlit cave
    .byte $12,$01,$0F, $0F,$0F,$0F, $0F,$0F,$0F
    .byte $0F,$0F,$0F, $0F,$0F,$0F, $01,$21,$11
    ; Pal 1 (Disp 1-3): First spark -> Dim/Warm Ember (zero blue)
    .byte $06,$07,$0F, $0F,$0F,$0F, $0F,$07,$0F
    .byte $0F,$06,$16, $0F,$07,$06, $07,$16,$06
    ; Pal 2 (Disp 4-6): Low -> Rising -> Warm Firelight
    .byte $16,$07,$06, $0F,$07,$06, $0F,$06,$16
    .byte $06,$16,$17, $0F,$07,$16, $07,$17,$16
    ; Pal 3 (Disp 7-9): Bright -> Strong -> Max Golden-Orange Crescendo
    .byte $27,$17,$07, $0F,$17,$07, $0F,$07,$27
    .byte $07,$17,$27, $0F,$07,$17, $07,$27,$16

; Superdungeon unlit palace palettes (offset +72 from CaveLightPalettes).
; Disp 0 hides BG2/BG3 ($0F) while keeping BG1 floor/walls ($12/$01/$0F);
; Disp 1+ lights both color 1 (back wall $68/$69 in CHR 04..06) and color 2
; (back wall in CHR 09..0C, plus columns/statues/curtains/windows).
SdLightPalettes:
    ; Pal 0 (Disp 0): Cold unlit palace (floor/walls only)
    .byte $12,$01,$0F, $0F,$0F,$0F, $0F,$0F,$0F
    .byte $0F,$0F,$0F, $0F,$0F,$0F, $01,$21,$11
    ; Pal 1 (Disp 1-3): First spark -> Dim/Warm Ember (reveals back wall & columns)
    .byte $06,$07,$0F, $07,$06,$0F, $07,$06,$0F
    .byte $0F,$06,$16, $0F,$07,$06, $07,$16,$06
    ; Pal 2 (Disp 4-6): Low -> Rising -> Warm Firelight
    .byte $16,$07,$06, $07,$16,$06, $17,$16,$07
    .byte $06,$16,$17, $0F,$07,$16, $07,$17,$16
    ; Pal 3 (Disp 7-9): Bright -> Strong -> Max Golden-Orange Crescendo
    .byte $27,$17,$07, $07,$17,$27, $17,$27,$07
    .byte $07,$17,$27, $0F,$07,$17, $07,$27,$16

CavePendToOff:
    .byte 0, 18, 18, 18, 36, 36, 36, 54, 54, 54

.segment "BANK12"
CaveApplyPal2:
    lda CAVE_PAL_PEND
    and #$0F
    beq @clear_exit
    tax
    lda CavePendToOff-1,x
    ldx SD_ACTIVE
    beq :+
    clc
    adc #72
:   tay
    lda CaveLightPalettes,y     ; expected $3F05 color
    pha
@pal_ready:
    bit $2002
    lda #$05
    jsr @ppu_addr
    jsr @grp3_sep               ; $3F05..$3F07 + $0F
    jsr @grp3_sep               ; $3F09..$3F0B + $0F
    jsr @grp3                   ; $3F0D..$3F0F
    lda #$19
    jsr @ppu_addr
    jsr @grp3_sep               ; $3F19..$3F1B + $0F
    jsr @grp3                   ; $3F1D..$3F1F
    ; Reject VBlank overruns: confirm $3F05 actually landed before clearing CAVE_PAL_PEND.
    lda #$05
    jsr @ppu_addr
    pla
    eor $2007
    and #$3F
    bne @missed_vblank
    lda $074B
    ora $070F
    bne @skip_barba
    lda #$11
    jsr @ppu_addr
    jsr @grp3                   ; $3F11..$3F13
    lda #$00
    beq @reset_addr
@skip_barba:
    lda #$80
@reset_addr:
    sta CAVE_PAL_PEND
@missed_vblank:
    ldx #$3F
    stx $2006
    ldx #$00
    stx $2006
    stx $2006
    stx $2006
    lda #$06
    jmp $FFCC
@clear_exit:
    lda #$00
    sta CAVE_PAL_PEND
    lda #$06
    jmp $FFCC
@ppu_addr:
    ldx #$3F
    stx $2006
    sta $2006
    rts
@grp3_sep:
    jsr @grp3
    lda #$0F
    sta $2007
    rts
@grp3:
    ldx #$03
:   lda CaveLightPalettes,y
    sta $2007
    iny
    dex
    bne :-
    rts

.export SdFixColAttr12
; Upgrade BG1 (%01) -> BG3 (%11) in $0471..$0477 for hidden decor in unlit Superdungeon rooms.
; Preserves $00; reads $05 bit 0 (0=left attr col, 1=right attr col) and $0464+0..12.
SdFixColAttr12:
    ldx #$00
@lp:
    lda $0464,x
    jsr SdIsDarkDecor12
    bcc @next
    lda $05
    and #$01
    asl
    sta SD_TMP0             ; ($05 & 1) << 1
    txa
    and #$01
    ora SD_TMP0
    tay
    lda SdAttrQuadMask12,y
    sta SD_TMP0
    txa
    lsr
    tay                     ; attr byte index 0..6
    lda $0471,y
    ora SD_TMP0             ; %01 | %11 = %11 (BG3)
    sta $0471,y
@next:
    inx
    cpx #$0D
    bcc @lp
    jmp $FFC5               ; SwapToPRG0 and return to SdColAttr0's caller ($9B00)

; Return C = 1 if palace metatile A (in saved PRG bank $0769 = 4 or 5) should render
; on BG3 in unlit rooms so it stays black until fireballs light the room. Preserves X, Y.
SdIsDarkDecor12:
    cmp #$42
    bcc @no                 ; < $42 -> no ($40 black sky, $41 unused)
    beq @yes                ; $42 -> interior back wall ($68/$69) in both W3/4 and W5
    pha
    lda $0769
    cmp #$05
    beq @w5
    pla
    cmp #$47
    bcc @yes                ; W3/W4 $43..$46 (columns + Mau/Ra statues)
    cmp #$49
    bcc @no                 ; W3/W4 $47..$48 (false bricks, bridge top)
    cmp #$4B
    bcc @yes                ; W3/W4 $49..$4A (Ironknuckle statue)
@no:
    clc
    rts
@w5:
    pla
    cmp #$45
    bcc @yes                ; W5 $43..$44 (Mau/Ra statues)
    beq @no                 ; W5 $45 (bridge top)
    cmp #$48
    bcc @yes                ; W5 $46..$47 (columns)
    cmp #$4A
    bcc @no                 ; W5 $48..$49 (North Castle bricks, false bricks)
    cmp #$4C
    bcc @yes                ; W5 $4A..$4B (Fokka statue)
    clc
    rts
@yes:
    sec
    rts

.ifndef LINK_MODE
; Called via SwapPRG ($FFCC) from BANK1 (SdMenuAttrBits2); returns via $FFCC to BANK1.
; Reads metatile ID in SD_TMP0 ($42..$4B); stores $C0 (BG3) if dark decor else $40 in SD_TMP0.
; Preserves X and Y ($FFCC only modifies A and stack).
SdMenuDarkDecor12:
    lda SD_TMP0
    jsr SdIsDarkDecor12
    lda #$40
    bcc :+
    lda #$C0
:   sta SD_TMP0
    lda #$01
    jmp $FFCC
.endif

SdAttrQuadMask12:
    .byte $03, $30, $0C, $C0

.export SpellFlashDark12
; Called from Bank 0 $9260 (Spell Flash Counter $074B) via SwapPRG ($FFCC).
; Preserves X ($0301 buffer offset); returns Y = 4 (lit) or 5 (cold blue dark room).
SpellFlashDark12:
    ldy #$04
    lda SD_ACTIVE
    beq @vanilla
    lda $0785
    bne @done
    lda SD_DARK_ROOM
    beq @done
    bne @is_dark
@vanilla:
    lda $07AF
    and #$38
    cmp #$08
    bne @done
    lda $0707
    ora $0785
    bne @done
@is_dark:
    iny                     ; Y = 5 ($69D3/$69D9/$69DF = cold blue $01,$21,$11)
    lda CAVE_GLOW_ON
    beq @done
    lda CAVE_PAL_PEND
    ora #$80                ; re-apply warm Barba firelight once $074B finishes
    sta CAVE_PAL_PEND
@done:
    jmp $FFC5

.segment "PORTAL_BANK"
; Remap SP1 (%01) -> SP2 (%10) on active enemies and non-fire projectiles in unlit
; Superdungeon rooms so Orange Ironknuckle/Mago/Moa/Ra and non-fire shots vanish at Disp 0
; while keeping Elevators ($13), drops ($00-$02), XP ($B6=3), and fireballs lit.
; Enemy fire ($04, $07, and W5 $08) stays visible on SP1, gets a glow halo via $06,
; and increments $02 (live light count). Preserves $00, $01, $02, $05; uses $06/$07.
DarkEnemyOam1:
    ldx #$05
@slot:
    lda $B6,x
    beq @chk_proj
    cmp #$03
    bcs @chk_proj
    lda $A1,x
    cmp #$03
    bcc @chk_proj
    cmp #$13
    beq @chk_proj
    ldy $91,x
    lda #$06
    sta $07
@en_sub:
    jsr DarkenOamSp1_1
    iny
    iny
    iny
    iny
    dec $07
    bne @en_sub
    ; TrailOddPlace2 (and ShareDecoyOam2 when DECOY is active) can displace $6550-$655C
    ; sprites into OAM_CURSOR..HALO_OAM_START+4 (or $D0..$EC) without updating $91,x.
    lda $91,x
    cmp #$50
    bne @chk_proj
    ldy OAM_CURSOR
@disp_lp:
    cpy HALO_OAM_START
    beq @after_disp
    bcc @after_disp
    cpy #$60
    bcc @after_disp
    jsr DarkenOamSp1_1
    dey
    dey
    dey
    dey
    jmp @disp_lp
@after_disp:
    lda ARCADE_DECOY_TMR
    beq @chk_proj
    ldy #$D0
@decoy_lp:
    jsr DarkenOamSp1_1
    iny
    iny
    iny
    iny
    cpy #$F0
    bcc @decoy_lp
@chk_proj:
    lda $87,x
    beq @next_slot
    cmp #$07                    ; Moa dumped fire (W4), Mago fire (W3), Fokkeru fire (W5)
    beq @fire_proj
    cmp #$04                    ; enemy fireball (W3/W4/W5)
    beq @fire_proj
    cmp #$08                    ; W5 Fire Bago-Bago / Lava Bubble fire (W3/W4 $08 is water drip)
    bne @not_fire_proj
    lda $0707
    cmp #$05
    beq @fire_proj
@not_fire_proj:
    ldy $97,x
    lda #$02
    sta $07
@pr_sub:
    jsr DarkenOamSp1_1
    iny
    iny
    iny
    iny
    dec $07
    bne @pr_sub
    beq @next_slot
@fire_proj:
    ldy $97,x
    lda $6500,y
    cmp #$F0
    bcs @chk_blink
    lda $6502,y
    and #$FC
    ora #$01                    ; keep/force SP1 so flame itself glows brightly from frame 0
    sta $6502,y
    stx $07
    ldx $06
    jsr CaveTryEnemyHalo1
    stx $06
    ldx $07
    jmp @next_slot
@chk_blink:
    lda $87,x
    cmp #$07
    bne @next_slot
    lda $044C,x                 ; Moa/Fokkeru burnout blink hides Y=$F8 briefly; keep room lit
    beq @next_slot
    cmp #$50
    bcs @next_slot
    inc $02
@next_slot:
    dex
    bmi :+
    jmp @slot
:   rts

DarkenOamSp1_1:
    lda $6500,y
    cmp #$EF
    bcs @done
    lda $6502,y
    and #$03
    cmp #$01
    bne @done
    lda $6502,y
    eor #$03
    sta $6502,y
@done:
    rts

CaveHaloDx:
    .byte $FF, $01, $00, $00
CaveHaloDy:
    .byte $00, $00, $FF, $01
CaveHaloFlip:
    .byte $00, $40, $C0, $80
CaveCountToTarget:
    .byte $00, $04, $06, $08, $09, $09
CaveLevelToEmph:
    .byte $00, $E0, $20, $00, $E0, $20, $00, $E0, $20, $00

.ifndef LINK_MODE
.segment "BANK1"
; Read metatile ($0E),y for SpellMenuAttrSave2 (@store_bits), returning attribute
; bits in $C0 (A = $00/$40/$80/$C0) while preserving X, Y, and Carry (row parity).
SdMenuAttrBits2:
    php                     ; preserve Carry (bit 0 of row for bcs @bot_row)
    lda SD_DARK_ROOM
    beq @normal
    lda ($0E),y
    cmp #$42
    bcc @plain
    cmp #$4C
    bcs @plain
    sta SD_TMP0
    jsr @hop12
    lda SD_TMP0
    plp
    rts
@hop12:
    lda #>(SdMenuDarkDecor12 - 1)
    pha
    lda #<(SdMenuDarkDecor12 - 1)
    pha
    lda #$0C
    jmp $FFCC
@normal:
    lda ($0E),y
@plain:
    plp
    and #$C0
    rts
.endif

.segment "BANK0"
