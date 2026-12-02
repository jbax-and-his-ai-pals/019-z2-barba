; In-ROM Rauru <-> Where's Waldo? portal (enabled with -D WALDO_PORTAL=1).
; Runs on NES 2.0 Mapper 176 (FK23C):
;   PRG: 0..256KB Barba, 256..512KB Waldo
;   CHR: 0..256KB Barba, 256..512KB Waldo
;   WRAM ($A001): bank 0 = Barba, bank 1 = snapshot, bank 2 = Waldo

PORTAL_DEBOUNCE  = $6478
MELT_FRAME       = $6479
MELT_WIPE        = $647A
MELT_BAND        = $647B
MELT_NT          = $647C
MELT_BASE        = $647D
WALDO_RETURN_MSG = $647E
WALDO_ENTER_MSG  = $647F
MELT_DIR         = $6480
PORTAL_GAME      = $648A
WALDO_HAT        = $648B
WALDO_HAT_MAGIC  = $57
DOWNSTAB_HAT_WANT = $6759 ; bit 0: map R2 = DOWNSTAB_HAT_BANK in the next VBlank (one-shot)
DOWNSTAB_HAT_BANK = 254   ; bank 155 + hat-painted downstab head at $38/$3A, cone tip at $3C
SUBGAME_REWARDS  = $63B0   ; 16 bytes ($63B0-$63BF): per-slot completion flags
ARCADE_DLG_BUF   = $63C0   ; 64 bytes ($63C0-$63FF): dynamic booth enter / return dialogue
ARCADE_SIGN_COL_LO = $6360 ; 16 bytes: per-slot drawn bitmask for columns 0..7
ARCADE_SIGN_COL_HI = $6370 ; 16 bytes: per-slot drawn bitmask for columns 8..9
ARCADE_SIGN_ROOM   = $6380 ; 1 byte: last room ($0561) drawn by UpdateArcadeSigns8
ARCADE_SIGN_WORLD  = $6381 ; 1 byte: last world ($0707) drawn by UpdateArcadeSigns8
ARCADE_SIGN_CAM_LO = $6382 ; 1 byte: last cam_x ($072C) on completed UpdateArcadeSigns8 pass
ARCADE_SIGN_CAM_HI = $6383 ; 1 byte: last cam_page ($072A) on completed pass
ARCADE_SIGN_PEND   = $6384 ; 1 byte: nonzero if previous pass hit buffer cap or reset
ARCADE_AD_SPEED    = 2
ARCADE_AD_STEP     = $6385 ; 1 byte: 0..3=rails/attrs, 4..5=row1 init, 6=live scroll
ARCADE_AD_PTR_LO   = $6386 ; 1 byte: current scroll pointer lo
ARCADE_AD_PTR_HI   = $6387 ; 1 byte: current scroll pointer hi
ARCADE_AD_TIMER    = $6388 ; 1 byte: frame divider for 1px/2-frame ticker
ARCADE_AD_PX_LO    = $6389 ; 1 byte: ticker X offset (0..255)
ARCADE_AD_PX_HI    = $638A ; 1 byte: ticker NT bit (0..1)
ARCADE_AD_COL      = $638B ; 1 byte: last rendered leftmost visible column (0..63)

.macro WaldoLine text, terminator
    .assert .strlen(text) <= 14, error, "Waldo dialogue line is too wide"
    .repeat .strlen(text), character
        .if .strat(text, character) = ' '
            .byte $F4
        .elseif .strat(text, character) = '.'
            .byte $CF
        .elseif .strat(text, character) = '/'
            .byte $CE
        .elseif .strat(text, character) = ','   ; comma (TEXT_GLYPHS, bank-7 tile $33)
            .byte $33
        .elseif .strat(text, character) = '!'
            .byte $36
        .elseif .strat(text, character) = $3F   ; '?' (vanilla font, bank-7 tile $34)
            .byte $34
        .elseif .strat(text, character) = $27   ; apostrophe (TEXT_GLYPHS, bank-7 tile $35)
            .byte $35
        .elseif .strat(text, character) >= 'A' .and .strat(text, character) <= 'Z'
            .byte .strat(text, character) - 'A' + $DA
        .elseif .strat(text, character) >= '0' .and .strat(text, character) <= '9'
            .byte .strat(text, character) - '0' + $D0
        .else
            .error "Unsupported Waldo dialogue character"
        .endif
    .endrepeat
    .byte terminator
.endmacro

.macro ArcadeFixedLine text, width
    .assert .strlen(text) = width, error, "Arcade sign/ad line width mismatch"
    .repeat width, character
        .if .strat(text, character) = ' '
            .byte $F4
        .elseif .strat(text, character) = '.'
            .byte $CF
        .elseif .strat(text, character) = '/'
            .byte $CE
        .elseif .strat(text, character) = ','   ; comma (TEXT_GLYPHS, bank-7 tile $33)
            .byte $33
        .elseif .strat(text, character) = '!'
            .byte $36
        .elseif .strat(text, character) = $3F
            .byte $34
        .elseif .strat(text, character) = $27
            .byte $35
        .elseif .strat(text, character) >= 'A' .and .strat(text, character) <= 'Z'
            .byte .strat(text, character) - 'A' + $DA
        .elseif .strat(text, character) >= '0' .and .strat(text, character) <= '9'
            .byte .strat(text, character) - '0' + $D0
        .else
            .error "Unsupported Arcade sign character"
        .endif
    .endrepeat
.endmacro

.macro ArcadeSignLine text
    ArcadeFixedLine text, 8
.endmacro

.macro ArcadeAdLine text
    ArcadeFixedLine text, 30
.endmacro

.macro ArcadeScrollText text
    ArcadeFixedLine text, .strlen(text)
.endmacro

.segment "BANK6"
.export BarbaWaldoPortal6, UpdateWaldoHatChr6

BarbaWaldoPortal6:
    lda $0736
    cmp #$0B
    bne @clear_quick
    lda $0707
    beq @world0_check
    cmp #$03
    bcs @clear_quick
@hop8:
    lda #>(BarbaWaldoPortal8 - 1)
    pha
    lda #<(BarbaWaldoPortal8 - 1)
    pha
    lda #$08
    jmp $FFCC
@world0_check:
    lda $0706
    cmp #$02
    bne @clear_w0
    lda $0561
    cmp #$07
    beq @hop8
@clear_w0:
    lda #$FF
    sta ARCADE_SIGN_ROOM
@clear_quick:
    lda #$00
    sta WALDO_ENTER_MSG
    sta PORTAL_DEBOUNCE
    rts

.segment "PORTAL_BANK"
; Bank 8 tail of CopyAndFinishScene6, entered on downstab frames or while LOCK
; is active. Returns to CopyAndFinishScene6's bank-6 caller.
SceneTail8:
    lda $0707
    cmp #$01
    bne @not_arcade
    lda $056B
    bne @not_arcade
    lda $0561
    cmp #$1C
    bne @not_arcade
    lda #$F8
    ldx $65F8
    cpx #$20
    bcs :+
    sta $65F8
:
    ldx $65FC
    cpx #$20
    bcs @not_arcade
    sta $65FC
@not_arcade:
    lda $0524
    beq :+
    lda $074C
    cmp #$02
    beq :+
    lda SPELL_MENU_ACTIVE
    cmp #$03                  ; Barba's Arcade player card
    bne @ret
    lda #>(CardBust9-1)       ; returns to our bank-6 caller
    pha
    lda #<(CardBust9-1)
    pha
    lda #CARD_BANK_NUM
    jmp $FFCC
:
    lda DRAW_FRAME
    cmp #$51
    bne @lock
    jsr DownstabHat8
@lock:
    lda ARCADE_ACTIVE_LO
    and #$20
    beq @ret
    jmp DrawLockReticle8
@ret:
    lda #$06
    jmp $FFCC

; Waldo hat on the downstab head. The turned head's crown ($4B) and eye ($4D)
; columns point at hat-painted copies in R2 bank 254 ($39/$3B), and the floppy
; cone + puffball ($3D) trails 16px above the crown column with the same
; attributes, so facing, palette and hurt flash follow the head. Only runs on
; pose $51 frames; the want flag maps bank 254 for exactly the OAM built here.
DownstabHat8:
    lda BARBA_GEAR            ; GetEffectiveHead6 == Waldo Hat
    bmi @explicit
    lda WALDO_HAT
    cmp #WALDO_HAT_MAGIC
    bne @done
    beq @hat
@explicit:
    and #$03
    cmp #$01
    bne @done
@hat:
    lda $0736
    cmp #$0B
    bne @done
    lda $076C
    cmp #$04                  ; ending cutscene
    beq @done
    lda $076E
    and #$FE
    cmp #$10                  ; Great Palace: Dark Barba draws every player pair
    beq @done
    lda #$F0
    sta $00                   ; topmost visible crown Y
    ldx #(DownstabHatSlotsEnd8 - DownstabHatSlots8 - 1)
@scan:
    ldy DownstabHatSlots8,x
    lda $6501,y
    cmp #$4D
    bne @not_eye
    lda #$3B
    sta $6501,y
    bne @next
@not_eye:
    cmp #$4B
    bne @next
    lda #$39
    sta $6501,y
    lda $6500,y
    cmp $00
    bcs @next
    sta $00
    lda $6502,y
    sta $02
    lda $6503,y
    sta $01
@next:
    dex
    bpl @scan
    lda #$01
    sta DOWNSTAB_HAT_WANT
    lda $00
    cmp #$30                  ; tip at crown Y - 16 must stay below the HUD split
    bcc @done
    cmp #$F0
    bcs @done
    sbc #$0F                  ; carry clear from cmp #$F0: Y - 16
    sta $00
    ldx #$20                  ; high-priority slots, like DrawWaldoHatWrite6
@find:
    lda $6500,x
    cmp #$F0
    bcs @write
    inx
    inx
    inx
    inx
    bne @find
@done:
    rts
@write:
    lda $00
    sta $6500,x
    lda #$3D
    sta $6501,x
    lda $02
    sta $6502,x
    lda $01
    sta $6503,x
    rts
; Player head slots in the $6500 shadow: rows 0/1 ($04/$4C/$C4 row 0 or the
; low-ceiling tuck, $08/$0C/$10 row 1), plus where ShoutOamPriority6 moves them.
DownstabHatSlots8:
    .byte $00, $04, $08, $0C, $10, $28, $38, $3C, $4C, $C4
DownstabHatSlotsEnd8:

BarbaWaldoPortal8:
    lda RA_DISCOVERY_LO
    ora #$01                ; slot 0 (Where's Barba?) is always open
    sta RA_DISCOVERY_LO
    lda $0707
    bne @active_world
    ; World 0: only run portal logic on East Hyrule Ocean Island ($0706=2, $0561=$07).
    lda $0706
    cmp #$02
    bne @w0_exit
    lda $0561
    cmp #$07
    beq @active_world
@w0_exit:
    lda #$00
    sta WALDO_ENTER_MSG
    sta PORTAL_DEBOUNCE
    lda #$FF
    sta ARCADE_SIGN_ROOM
    lda #$06
    jmp $FFCC
@active_world:
    jsr ArcadeNpcTick8
    jsr DiscoverHyruleSpot8
    jsr UpdateArcadeSigns8
    jsr UpdateArcadeAd8
@in_world:
    lda WALDO_ENTER_MSG
    bne @wait_enter_msg
    lda $074C
    ora $0479               ; must be grounded & not in dialogue
    ora $0524               ; nor in the pause / level-up pane ($074C = 0)
    bne @clear_deb
    jsr CheckPortalDoor8
    lda WALDO_ENTER_MSG
    beq @clear_deb
    jsr PollUpKey8
    beq @clear_enter_flag
@on_door:
    lda PORTAL_DEBOUNCE
    bne @clear_enter_flag
    lda $0707
    bne @town_enter_dlg
    ; World 0 (East Hyrule Ocean Island): Bank 3 dialogue engine does not run here, so launch directly.
    lda #$00
    sta WALDO_ENTER_MSG
    jmp BarbaWaldoEnter8
@town_enter_dlg:
    lda #$02
    sta $074C               ; Dialog Type = Talking
    sta $DE                 ; Freeze player/actors
    lda #$00
    sta $0524               ; Dialog routine counter = 0
    sta $0525               ; Dialog routine delay = 0
    sta $0400               ; Clear slash/action frame
    lda #$03
    sta $80                 ; Stand pose
    lda $29
    and #$F0
    sta $29
    ldx #$05
@find_slot:
    lda $B6,x
    bne @next_slot
    lda $A1,x
    cmp #$0D
    beq @next_slot
    cmp #$0F
    bne @set_slot
@next_slot:
    dex
    bpl @find_slot
    ldx #$05
@set_slot:
    stx $048B
    jmp @done

@wait_enter_msg:
    lda $074C
    bne @done
    lda WALDO_ENTER_MSG
    cmp #$02                ; 2 = "OUT OF ORDER!" info box (do not launch)
    beq @info_closed
    lda #$00
    sta WALDO_ENTER_MSG
    jmp BarbaWaldoEnter8
@info_closed:
    lda #$00
    sta WALDO_ENTER_MSG
    lda #$01
    sta PORTAL_DEBOUNCE
    bne @done

@clear_deb:
    jsr PollUpKey8
    bne @done
    lda #$00
    sta PORTAL_DEBOUNCE
@done:
    jsr ArcadeStageDlg8
    lda #$06
    jmp $FFCC
@clear_enter_flag:
    lda #$00
    sta WALDO_ENTER_MSG
    beq @done

.segment "BANK6"
; Return effective head gear in A: 0=None, 1=Waldo Hat, 2=Hockey Mask, 3=Mega Helmet.
GetEffectiveHead6:
    lda BARBA_GEAR
    bmi @explicit
    lda WALDO_HAT
    cmp #WALDO_HAT_MAGIC
    bne @none
    lda #$01
    rts
@none:
    lda #$00
    rts
@explicit:
    and #$03
    rts

; Swap MMC3 R2 ($1000-$13FF) to Waldo-hat (155) or restore vanilla R2 via Bank 8.
UpdateWaldoHatChr6:
    jsr GetEffectiveHead6
    cmp #$01
    beq @hop
    lda DOWNSTAB_HAT_WANT
    beq @skip
@hop:
    lda #>(UpdateWaldoHatChr8 - 1)
    pha
    lda #<(UpdateWaldoHatChr8 - 1)
    pha
    lda #$08
    jmp $FFCC
@skip:
    rts

.segment "ITEM_ROAR"
; Draw Waldo hat ($1D + $5F) above Barba's head in side-view ($6500 OAM shadow) when equipped.
DrawWaldoHat6:
    jsr GetEffectiveHead6
    cmp #$01
    bne @done
    lda $0736
    cmp #$0B
    bne @done
    lda $076C
    cmp #$04                  ; ending cutscene uses $5E for ash in CHR 0E
    beq @done
    ldx #$02
@next_slot:
    ldy @head_slots,x
    lda $6500,y
    cmp #$F0
    bcs @skip_slot
    lda $6501,y
    cmp #$03                  ; normal head
    beq @have_head
    cmp #$1D                  ; windup / hurt
    beq @have_head
    cmp #$21                  ; attack
    beq @have_head
    cmp #$3B                  ; looking up
    beq @have_head
@skip_slot:
    dex
    bpl @next_slot
@done:
    rts
@head_slots:
    .byte $0C, $00, $4C
@have_head:
    cmp #$1D                  ; remap windup/hurt head to $03 so $1C/$1D holds the hat front
    bne :+
    lda #$03
    sta $6501,y
:
    sta $03                   ; save head tile ($03/$21/$3B)
    lda $6500,y
    sec
    sbc #$05                  ; 5px above head top (2-sprite floppy cornucopia + red puffball)
    bcc @done
    sta $00
    lda $03
    cmp #$3B                  ; looking up: head sits 2px lower in $3A/$3C
    bne @not_up_y
    lda $00
    clc
    adc #$02
    bcs @done
    sta $00
@not_up_y:
    lda $0479                 ; airborne: press down while rising, float up while falling
    beq @chk_hud
    lda $057D
    beq @chk_hud
    bmi @air_rise
    dec $00
    bne @chk_hud
@air_rise:
    inc $00
@chk_hud:
    lda $00
    cmp #$20                  ; keep below HUD split
    bcc @done
    cmp #$F0
    bcs @done
    lda #$04                  ; base X offset for front half ($1D) of 2-sprite hat
    ldx $03
    cpx #$3B                  ; looking up: lean 1px back
    beq @lean_back
    ldx $0479                 ; rising jump: press back 1px
    beq @chk_frame_x
    ldx $057D
    bmi @lean_back
@chk_frame_x:
    ldx DRAW_FRAME
    cpx #$24                  ; windup: lean 1px back
    beq @lean_back
    cpx #$09                  ; walk1: front +1px back (B1)
    beq @lean_back
    cpx #$2D                  ; attack: lunge 1px forward
    bne @apply_x
    lda #$03
    .byte $2C
@lean_back:
    lda #$05
@apply_x:
    sta $03
    jmp DrawWaldoHatWrite6

.segment "BANK6_PAD"
DrawWaldoHatWrite6:
    lda #>(DrawWaldoHatWrite8Hop - 1)
    pha
    lda #<(DrawWaldoHatWrite8Hop - 1)
    pha
    lda #$08
    jmp $FFCC

.segment "PORTAL_BANK"
DrawWaldoHatWrite8Hop:
    jsr DrawWaldoHatWrite8
    lda #$06
    jmp $FFCC
DrawWaldoHatWrite8:
    lda $6502,y               ; inherit head attr (H-flip, palette, hurt flash, priority)
    sta $02
    lda $6503,y
    bit $02
    bvs @facing_right
    clc
    adc $03
    bcs @ret_done
    sta $01                   ; front_X
    clc
    adc #$07                  ; back rest = front_X + 7 (1px overlap with B1)
    bcc @both
    lda #$FF
    bne @both
@facing_right:
    sec
    sbc $03
    bcc @ret_done
    sta $01                   ; front_X
    sec
    sbc #$07
    bcs @both
    lda #$FF
@both:
    pha                       ; save back_X
    ldx #$20                  ; high-priority OAM slot ahead of shouts/villagers/smoke
    lda #$1D                  ; front half ($1C ^ $01)
    jsr @place_sprite
    pla
    cmp #$FF
    beq @ret_done
    sta $01
    lda DRAW_FRAME
    cmp #$09                  ; walk1: back +1px more (+2 total)
    beq @shift_back
    cmp #$12                  ; walk2: back +1px + droop 1px
    beq @droop
    cmp #$36                  ; crouch: back +1px + droop 1px
    bne @draw_back
@droop:
    inc $00
@shift_back:
    bit $02
    bvs @sub_back
    inc $01
    beq @ret_done             ; wrapped past 255 -> offscreen
    bne @draw_back
@sub_back:
    lda $01
    beq @ret_done             ; would wrap below 0 -> offscreen
    dec $01
@draw_back:
    lda #$5F                  ; back half + puffball ($5E ^ $01)
@place_sprite:
    sta $03
@find_free:
    lda $6500,x
    cmp #$F0
    bcs @write_oam
    inx
    inx
    inx
    inx
    bne @find_free
@ret_done:
    rts
@write_oam:
    lda $00
    sta $6500,x
    lda $03
    sta $6501,x
    lda $02
    sta $6502,x
    lda $01
    sta $6503,x
    inx
    inx
    inx
    inx
    rts

.segment "BANK6_HAZE"
; Hockey Mask roar pitch: step DMC rate down 2 notches when Hockey Mask is equipped.
RoarSetRate6:
    jsr GetEffectiveHead6
    cmp #$02
    bne @normal
    lda #(ROAR_RATE - 2)
    .byte $2C
@normal:
    lda #ROAR_RATE
    sta $4010
    rts

.segment "BANK4_GEAR"
; Draw Mega Helmet crest ($47), Red Necktie ($49/$57), and Championship Belt ($59)
; in Bank 4 (called from DrawBossMeter4) while $0736 == $0B.
DrawExtraGear4:
    lda $0736
    cmp #$0B
    bne @done
    lda BARBA_GEAR
    and #$23
    beq @done
    ldx #$02
@next_slot:
    ldy @head_slots,x
    lda $6500,y
    cmp #$F0
    bcs @skip_slot
    lda $6501,y
    cmp #$03
    beq @have_head
    cmp #$1D
    beq @have_head
    cmp #$21
    beq @have_head
    cmp #$3B
    beq @have_head
@skip_slot:
    dex
    bpl @next_slot
@done:
    rts
@head_slots:
    .byte $0C, $00, $4C
@have_head:
    sty $04
    sta $05
    lda BARBA_GEAR
    and #$03
    cmp #$03
    bne @chk_tie
    ; Mega Helmet blue crest ($47, Palette 1)
    lda $6500,y
    sec
    sbc #$05
    bcc @chk_tie
    ldx $05
    cpx #$3B
    bne :+
    clc
    adc #$05
    bcs @chk_tie
:
    cmp #$20
    bcc @chk_tie
    cmp #$F0
    bcs @chk_tie
    sta $00
    lda $6502,y
    and #$FC
    ora #$01
    sta $02
    lda $6503,y
    bit $02
    bvs @helm_r
    clc
    adc #$04
    bcs @chk_tie
    bcc @helm_x
@helm_r:
    sec
    sbc #$04
    bcc @chk_tie
@helm_x:
    sta $01
    ldx #$20
    lda #$79
    jsr PlaceGearSprite4
@chk_tie:
    jmp DrawTie4

.segment "PALACE_ROAR"
DrawTie4:
    jmp DrawBelt4           ; Red Necktie archived for 2.0
    and #$10
    beq @chk_belt
    ldy $04
    lda #$0C
    ldx $0479
    beq :+
    lda #$09
:
    jsr GearCheckY4
    bcs @chk_belt
    cpx #$00
    beq @tie_attr_ok
    lda $12
    and #$04
    beq @tie_attr_ok
    lda $02
    eor #$40
    sta $02
    dec $00
@tie_attr_ok:
    lda $6503,y
    bit $02
    bvs @tie_r
    clc
    adc #$0A
    bcs @chk_belt
    bcc @tie_x
@tie_r:
    sec
    sbc #$0A
    bcc @chk_belt
@tie_x:
    sta $01
    ldx #$20
    lda #$7B
    jsr PlaceGearSprite4
@chk_belt:
DrawBelt4:
    lda BARBA_GEAR
    and #$20
    beq @done2
    ldy $04
    lda #$14
    cpy #$0C
    beq @crouch_y
    ldx DRAW_FRAME
    cpx #$36
    bne @add_y
@crouch_y:
    lda #$0C
@add_y:
    jsr GearCheckY4
    bcs @done2
    lda $12
    and #$1C
    bne @belt_pal_ok
    lda $02
    and #$FC
    ora #$03
    sta $02
@belt_pal_ok:
    lda $6503,y
    bit $02
    bvs @belt_r
    clc
    adc #$02
    bcs @done2
    bcc @belt_x
@belt_r:
    sec
    sbc #$02
    bcc @done2
@belt_x:
    sta $01
    ldx #$20
    lda #$7D                  ; Championship Belt ($7C non-town, $52 town)
    jmp PlaceGearSprite4
@done2:
    rts

.segment "PALACE_ROAR"
GearCheckY4:
    clc
    adc $6500,y
    bcs @bad
    cmp #$20
    bcc @bad
    cmp #$F0
    bcs @bad
    sta $00
    lda $6502,y
    sta $02
    clc
    rts
@bad:
    sec
    rts

PlaceGearSprite4:
    ldy $0707
    beq :+
    cpy #$03
    bcs :+
    sec
    sbc #$28                  ; town bank 182 uses $52/$53 for Red Necktie
:
    sta $03
@find:
    lda $6500,x
    cmp #$F0
    bcs @put
    inx
    inx
    inx
    inx
    bne @find
    rts
@put:
    lda $00
    sta $6500,x
    lda $03
    sta $6501,x
    lda $02
    sta $6502,x
    lda $01
    sta $6503,x
    rts

.segment "BANK6"
.export BarbaWaldoRestore6

BarbaWaldoRestore6:
    sei
    lda #>(BarbaWaldoRestore8 - 1)
    pha
    lda #<(BarbaWaldoRestore8 - 1)
    pha
    lda #$08
    jmp $FFCC

.segment "PORTAL_BANK"
BarbaWaldoEnter8:
    sei
    lda #$00
    sta $4015
    sta $4011
    sta $E000
    lda #$40
    sta $4017

    jsr BarbaMelt8

    lda #$00
    sta $2000
    sta $2001

BarbaWaldoSaveAndLaunch8:
    ldx PORTAL_GAME
    lda PortalTblGameId,x
    sta ACTIVE_GAME_ID
    lda #$00
    sta RA_LAST_WIN_GAME
    jsr SetSlotDiscovered8
    txa
    tay
    lda #$A1
    sta $A001
    tsx
    stx $7020
    tya
    pha

    ; Save 2KB internal RAM ($0000-$07FF -> $6000-$67FF)
    ldx #$00
@save_zp:
    lda $00,x
    sta $6000,x
    inx
    bne @save_zp
    stx $00
    stx $02
    lda #$01
    sta $01
    lda #$61
    sta $03
    ldx #$07
    ldy #$00
@save_page:
    lda ($00),y
    sta ($02),y
    iny
    bne @save_page
    inc $01
    inc $03
    dex
    bne @save_page

    ; Save PPU nametables ($2000-$23FF -> $6800-$6BFF, $2400-$27FF -> $6C00-$6FFF)
    lda #$00
    jsr $FF9D
    bit $2002
    lda #$20
    ldx #$68
    jsr @save_nt_1k
    lda #$24
    ldx #$6C
    jsr @save_nt_1k

    ; Save PPU palettes ($3F00-$3F1F -> $7000-$701F)
    bit $2002
    lda #$3F
    sta $2006
    lda #$00
    sta $2006
    ldx #$00
@save_pal:
    lda $2007
    sta $7000,x
    inx
    cpx #$20
    bne @save_pal

    ; Clear PPU nametables ($2000-$27FF) so Waldo starts with a clean screen
    bit $2002
    lda #$20
    sta $2006
    lda #$00
    sta $2006
    ldx #$08
    ldy #$00
@clear_nt:
    sta $2007
    iny
    bne @clear_nt
    dex
    bne @clear_nt

    ; Clear portal state ($7FFF) in target WRAM bank happens in PortalTramp8
    jmp PortalTramp8

@save_nt_1k:
    sta $2006
    lda #$00
    sta $2006
    sta $00
    stx $01
    bit $2007               ; prime PPUDATA read buffer
    ldx #$04
    ldy #$00
@nt_read:
    lda $2007
    sta ($00),y
    iny
    bne @nt_read
    inc $01
    dex
    bne @nt_read
    rts

.segment "PORTAL_BANK"
.export PortalCount, PortalTblTown, PortalTblRoom, PortalTblPage, PortalTblXlo, PortalTblXhi
.export PortalTblGameId, HyruleTblWorld, HyruleTblSub, HyruleTblRoom, HyruleTblPage, HyruleTblXlo, HyruleTblXhi
MAX_PORTAL_SLOTS = 16
PortalCount:     .byte $02
PortalTblTown:   .res MAX_PORTAL_SLOTS, $00
PortalTblRoom:   .res MAX_PORTAL_SLOTS, $00
PortalTblPage:   .res MAX_PORTAL_SLOTS, $00
PortalTblXlo:    .res MAX_PORTAL_SLOTS, $00
PortalTblXhi:    .res MAX_PORTAL_SLOTS, $00
PortalTblGameId: .byte $01, $02, $03, $04, $05, $06, $07, $08, $09, $0A, $01, $01, $01, $01, $01, $01
HyruleTblWorld:  .res MAX_PORTAL_SLOTS, $01
HyruleTblSub:    .res MAX_PORTAL_SLOTS, $00
HyruleTblRoom:   .res MAX_PORTAL_SLOTS, $1C
HyruleTblPage:   .res MAX_PORTAL_SLOTS, $00
HyruleTblXlo:    .res MAX_PORTAL_SLOTS, $00
HyruleTblXhi:    .res MAX_PORTAL_SLOTS, $00

; Set persistent discovery bit for slot X (preserves X). Must be in WRAM Bank 0.
SetSlotDiscovered8:
    ldy PortalTblGameId,x
    beq @done
    dey
    cpy #$08
    bcs @hi
    lda SignBitMask,y
    ora RA_DISCOVERY_LO
    sta RA_DISCOVERY_LO
    rts
@hi:
    tya
    sec
    sbc #$08
    tay
    lda SignBitMask,y
    ora RA_DISCOVERY_HI
    sta RA_DISCOVERY_HI
@done:
    rts

; Check persistent discovery bit for slot X. Returns A != 0 (Z=0) if discovered (preserves X).
IsSlotDiscovered8:
    ldy PortalTblGameId,x
    beq @no
    dey
    cpy #$08
    bcs @hi
    lda SignBitMask,y
    and RA_DISCOVERY_LO
    rts
@hi:
    tya
    sec
    sbc #$08
    tay
    lda SignBitMask,y
    and RA_DISCOVERY_HI
    rts
@no:
    lda #$00
    rts

; Check whether slot X's reward is unlocked. Returns A != 0 (Z=0) if cleared (preserves X).
IsSlotCleared8:
    ldy PortalTblGameId,x
    beq @no
    cpy #$01
    bne @non_waldo
    lda WALDO_HAT
    cmp #WALDO_HAT_MAGIC
    beq @yes
@no:
    lda #$00
    rts
@yes:
    lda #$01
    rts
@non_waldo:
    lda RewardTblOff - 2,y
    tay
    lda SUBGAME_REWARDS,y
    rts
RewardTblOff:
    .byte $01, $02, $03, $04, $05, $07, $08, $09, $0A

; Automatically mark slot X discovered when Barba visits its Hyrule spot.
DiscoverHyruleSpot8:
    lda $0707
    cmp #$01
    bne @not_arcade
    lda $056B
    bne @not_arcade
    lda $0561
    cmp #$1C
    bne @not_arcade
    rts
@not_arcade:
    ldx PortalCount
    beq @done
    dex
@loop:
    lda PortalTblGameId,x
    cmp #$01
    beq @next               ; waldo is always discovered
    lda $0707
    cmp HyruleTblWorld,x
    bne @next
    ora #$00
    beq @world0_sub
    lda $056B
    jmp @cmp_sub
@world0_sub:
    lda $0706
@cmp_sub:
    cmp HyruleTblSub,x
    bne @next
    lda $0561
    cmp HyruleTblRoom,x
    bne @next
    cmp #$23                ; Old Kasuto R$23: require page 2 so other doors don't prematurely mark
    bne @mark
    lda $3B
    cmp HyruleTblPage,x
    bne @next
@mark:
    jsr SetSlotDiscovered8
@next:
    dex
    bpl @loop
@done:
    rts

CopyDlgBuf8:
    sta $00
    sty $01
    ldy #$00
@loop:
    lda ($00),y
    sta ARCADE_DLG_BUF,y
    cmp #$FF
    beq @done
    iny
    cpy #$3F
    bcc @loop
    lda #$FF
    sta ARCADE_DLG_BUF,y
@done:
    rts

CheckPortalDoor8:
    lda #$00
    sta WALDO_ENTER_MSG
    ldx PortalCount
    bne @have_slots
    rts
@have_slots:
    dex
    lda $0707
    cmp #$01
    bne @hyrule_loop
    lda $056B
    bne @hyrule_loop
    lda $0561
    cmp #$1C
    bne @hyrule_loop
    ; Inside Rauru's Barba's Arcade (R$1C): check Arcade booths
@arcade_chk:
    lda PortalTblTown,x
    bne @arcade_next
    lda PortalTblRoom,x
    cmp #$1C
    bne @arcade_next
    lda $3B
    cmp PortalTblPage,x
    bne @arcade_next
    lda $4D
    cmp PortalTblXlo,x
    bcc @arcade_next
    cmp PortalTblXhi,x
    bcs @arcade_next
    jsr IsSlotDiscovered8
    bne @arcade_open
    lda #<OutOfOrderText
    ldy #>OutOfOrderText
    jsr CopyDlgBuf8
    lda #$02                ; 2 = info-only ("OUT OF ORDER!")
    sta WALDO_ENTER_MSG
    rts
@arcade_open:
    stx PORTAL_GAME
    lda PortalTblNameLo,x
    ldy PortalTblNameHi,x
    jsr CopyDlgBuf8
    lda #$01
    sta WALDO_ENTER_MSG
    rts
@arcade_next:
    dex
    bpl @arcade_chk
    rts

@hyrule_loop:
    lda $0707
    cmp HyruleTblWorld,x
    bne @hyrule_next
    ora #$00
    beq @h_w0
    lda $056B
    jmp @h_cmp_sub
@h_w0:
    lda $0706
@h_cmp_sub:
    cmp HyruleTblSub,x
    bne @hyrule_next
    lda $0561
    cmp HyruleTblRoom,x
    bne @hyrule_next
    lda $3B
    cmp HyruleTblPage,x
    bne @hyrule_next
    lda $4D
    cmp HyruleTblXlo,x
    bcc @hyrule_next
    cmp HyruleTblXhi,x
    bcs @hyrule_next
    jsr SetSlotDiscovered8
    stx PORTAL_GAME
    lda PortalTblNameLo,x
    ldy PortalTblNameHi,x
    jsr CopyDlgBuf8
    lda #$01
    sta WALDO_ENTER_MSG
    rts
@hyrule_next:
    dex
    bpl @hyrule_loop
    rts

; Raw Up read, repeated until two reads agree: a DMC fetch during the $4016
; reads can delete a bit and report Down as Up (2026-11-30: a pause-menu Down
; opened the Wheel booth). Returns A = 0/1 with Z set from it; clobbers X.
PollUpKey8:
    jsr PollUpRaw8
    pha
    jsr PollUpRaw8
    tsx
    eor $0101,x
    tax                     ; X = 0 when both reads agree
    pla
    cpx #$00
    bne PollUpKey8
    and #$01
    rts
PollUpRaw8:
    lda #$01
    sta $4016
    lsr a
    sta $4016
    ldx #$04
@up_skip:
    bit $4016
    dex
    bne @up_skip
    lda $4016
    and #$01
    rts

.segment "PORTAL_BANK"
.export PortalTblWram, PortalTbl5FF0, PortalTbl5FF1, PortalTbl5FF2, PortalTblR6
.export PortalTblBootLo, PortalTblBootHi, PortalTblNameLo, PortalTblNameHi
.export PortalTblSignLo, PortalTblSignHi
.export ArcadeName00, ArcadeName01, ArcadeName02, ArcadeName03
.export ArcadeName04, ArcadeName05, ArcadeName07
.export ArcadeName08, ArcadeName09, ArcadeName10
.export ArcadeSign00, ArcadeSign01, ArcadeSign02, ArcadeSign03
.export ArcadeSign04, ArcadeSign05, ArcadeSign07
.export ArcadeSign08, ArcadeSign09, ArcadeSign10
PortalTblWram:   .res MAX_PORTAL_SLOTS, $A3
PortalTbl5FF0:   .res MAX_PORTAL_SLOTS, $00
PortalTbl5FF1:   .res MAX_PORTAL_SLOTS, $00
PortalTbl5FF2:   .res MAX_PORTAL_SLOTS, $00
PortalTblR6:     .res MAX_PORTAL_SLOTS, $00
PortalTblBootLo: .res MAX_PORTAL_SLOTS, $00
PortalTblBootHi: .res MAX_PORTAL_SLOTS, $00
PortalTblNameLo: .byte <ArcadeName00, <ArcadeName01, <ArcadeName02, <ArcadeName03
                 .byte <ArcadeName04, <ArcadeName05, <ArcadeNameDefault, <ArcadeName07
                 .byte <ArcadeName08, <ArcadeName09, <ArcadeName10, <ArcadeNameDefault
                 .byte <ArcadeNameDefault, <ArcadeNameDefault, <ArcadeNameDefault, <ArcadeNameDefault
PortalTblNameHi: .byte >ArcadeName00, >ArcadeName01, >ArcadeName02, >ArcadeName03
                 .byte >ArcadeName04, >ArcadeName05, >ArcadeNameDefault, >ArcadeName07
                 .byte >ArcadeName08, >ArcadeName09, >ArcadeName10, >ArcadeNameDefault
                 .byte >ArcadeNameDefault, >ArcadeNameDefault, >ArcadeNameDefault, >ArcadeNameDefault
PortalTblSignLo: .byte <ArcadeSign00, <ArcadeSign01, <ArcadeSign02, <ArcadeSign03
                 .byte <ArcadeSign04, <ArcadeSign05, <ArcadeSignDefault, <ArcadeSign07
                 .byte <ArcadeSign08, <ArcadeSign09, <ArcadeSign10, <ArcadeSignDefault
                 .byte <ArcadeSignDefault, <ArcadeSignDefault, <ArcadeSignDefault, <ArcadeSignDefault
PortalTblSignHi: .byte >ArcadeSign00, >ArcadeSign01, >ArcadeSign02, >ArcadeSign03
                 .byte >ArcadeSign04, >ArcadeSign05, >ArcadeSignDefault, >ArcadeSign07
                 .byte >ArcadeSign08, >ArcadeSign09, >ArcadeSign10, >ArcadeSignDefault
                 .byte >ArcadeSignDefault, >ArcadeSignDefault, >ArcadeSignDefault, >ArcadeSignDefault

ArcadeSign00:
    ArcadeSignLine "THERE'S "
    ArcadeSignLine " BARBA! "
ArcadeSign01:
    ArcadeSignLine "FRIDAY  "
    ArcadeSignLine " 13TH   "
ArcadeSign02:
    ArcadeSignLine "BARBA'S "
    ArcadeSignLine "  BEEF  "
ArcadeSign03:
    ArcadeSignLine " BARBA  "
    ArcadeSignLine "  KONG  "
ArcadeSign04:
    ArcadeSignLine " SUPER  "
    ArcadeSignLine " BARBA  "
ArcadeSign05:
    ArcadeSignLine "BARBA'S "
    ArcadeSignLine "  HUNT  "
ArcadeSign07:
    ArcadeSignLine " BARBA  "
    ArcadeSignLine " MAN 2  "
ArcadeSign08:
    ArcadeSignLine "WHEEL OF"
    ArcadeSignLine " BARBA  "
ArcadeSign09:
    ArcadeSignLine "LEGEND  "
    ArcadeSignLine " BARBA  "
ArcadeSign10:
    ArcadeSignLine " PUNCH  "
    ArcadeSignLine " OUT!!  "
ArcadeSignDefault:
    ArcadeSignLine "ARCADE  "
    ArcadeSignLine " BOOTH  "

ArcadeSignOutOfOrder:
    ArcadeSignLine " OUT OF "
    ArcadeSignLine " ORDER! "

ClearSignRow1Tbl:
    ArcadeSignLine "THERE'S "  ; 1: waldo
    ArcadeSignLine "FRI 13  "  ; 2: f13
    ArcadeSignLine "BARBA'S "  ; 3: feud
    ArcadeSignLine "B. KONG "  ; 4: dk
    ArcadeSignLine "S.BARBA "  ; 5: smb
    ArcadeSignLine "B. HUNT "  ; 6: duck
    ArcadeSignLine "B.MAN 2 "  ; 7: mm2
    ArcadeSignLine " WHEEL  "  ; 8: wheel
    ArcadeSignLine "LEGEND  "  ; 9: zelda
    ArcadeSignLine "PUNCH!  "  ; 10: mtpo
ClearSignRow1Lo:
    .repeat 10, idx
    .byte <(ClearSignRow1Tbl + idx*8)
    .endrep
ClearSignRow1Hi:
    .repeat 10, idx
    .byte >(ClearSignRow1Tbl + idx*8)
    .endrep
ClearSignRow2Town:
    ArcadeSignLine " CLEAR! "
ClearSignRow2Ow:
    ArcadeSignLine " CLEAR  "

; Frame BG palette (0..2) per game_id (1..10):
;   0 = Brown/White/Tan, 1 = Green/White/Yellow-Green, 2 = Red/White/Blue (brick wall is 3)
SignPalByGameId:
    .byte 2, 1, 2, 1, 2, 1, 2, 1, 2, 1
DoorPalByGameId:
    .byte 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
RugPalByGameId:
    .byte 1, 2, 1, 2, 1, 2, 1, 2, 1, 2
; Full-byte fill for attribute quadrants belonging to the sign (pal * $55)
SignAttrFull:
    .byte $00, $55, $AA
; Left-half sign, right-half brick (pal 3 = %11): bits 0-1 & 4-5 = pal, bits 2-3 & 6-7 = 3
SignAttrLeftSign:
    .byte $CC, $DD, $EE
; Left-half brick (pal 3 = %11), right-half sign: bits 0-1 & 4-5 = 3, bits 2-3 & 6-7 = pal
SignAttrRightSign:
    .byte $33, $77, $BB

SignBitMask:
    .byte $01, $02, $04, $08, $10, $20, $40, $80

.include "arcade_booths_gen.inc"
ArcadeMul8Tbl:
    .byte 0, 8, 16, 24, 32, 40, 48, 56, 64, 72
ArcadeMul12Tbl:
    .byte 0, 12, 24, 36, 48, 60, 72, 84, 96, 108

.export ArcadeTownChr8
ArcadeFoulWaterBanks8:
    .byte 146, 148, 150, 152
ArcadeAttrRowOff7:
    .byte 0, 7, 14, 21, 28, 35
ArcadeTownChr8:
    lda $056B
    beq :+
    jmp @chk_saria
:
    lda $0561
    cmp #$1C
    beq :+
    jmp @restore_vanilla
:
@arcade_chr:
    ldx #$00
    stx $64D5
    stx $8000
    lda #128                ; Barba's Arcade R0 (128/129)
    sta $8001
    inx
    stx $64D5
    stx $8000
    lda #130                ; Barba's Arcade R1 (130/131)
    sta $8001
    sta LAVA_CHR_BANK
    lda $0726
    beq :+
    jmp @arcade_ret
:
    ; 3-stage split:
    ;   Row 0 (sl 0..7):   cam_x (VBlank)
    ;   Stage 0 (sl 7):    Row 1 (sl 8..15) scrolls with cam_x + ARCADE_AD_PX
    ;   Stage 1 (sl 16):   Row 2..room (sl 17..206) scrolls with cam_x
    ;   Stage 2 (sl 206):  Rug R0 bank swap (186/187)
    lda $64D7               ; IRQ_COUNT
    cmp #$01
    beq :+
    jmp @arcade_scroll
:
    lda #$06
    sta $64D8               ; IRQ_LINES[0] = 6 (fires sl 6, runs on pure-black sl 7)
    lda $FD
    clc
    adc ARCADE_AD_PX_LO
    sta $64DC               ; IRQ_X[0] = (cam_x + ARCADE_AD_PX) & $FF
    lda $0746
    and #$01
    adc ARCADE_AD_PX_HI
    and #$01
    sta $64E0               ; IRQ_CTRL[0]
    lda #$09                ; 16 - 6 - 1
    sta $64D9               ; IRQ_LINES[1] = 9 (fires sl 15, runs on pure-black sl 16)
    lda $FD
    sta $64DD               ; IRQ_X[1] = cam_x
    lda $0746
    and #$01
    sta $64E1               ; IRQ_CTRL[1]
    lda $FE
    sta $64E5               ; IRQ_MASK[1] = $FE
    lda #189                ; 206 - 16 - 1
    sta $64DA               ; IRQ_LINES[2] = 189 (sl 206)
    lda $FD
    sta $64DE               ; IRQ_X[2] = cam_x
    lda $0746
    and #$01
    sta $64E2               ; IRQ_CTRL[2]
    lda #$03
    sta $64E6               ; IRQ_MASK[2] = $03 -> ArcadeRugR0Irq7
    lda #$03
    sta $64D7               ; IRQ_COUNT = 3
    ; Re-arm MMC3 for Stage 0 (IrqSetup6 already armed 31 earlier in VBlank)
    sta $E000
    lda #$06
    sta $C000
    sta $C001
    sta $E001
    ; Read the six live Arcade attribute rows behind the spell box into
    ; SPELL_ATTR_BUF on the quiet NMIs while the pause menu opens ($0524=1..3,
    ; then 4 before row 0 is drawn). One row per NMI keeps every $2006/$2007
    ; access inside VBlank; SpellMenuDraw2 holds row 0 until all six are read.
    ; Later NMIs also flush a menu tile row, which pushed a per-row read into
    ; scanlines 0-2 and tore the marquee (audit 2026-12-02).
    ; SpellMenuAttrSave2 keeps these rows instead of recomputing them.
    lda $0524
    bne @menu_open
    sta SPELL_ATTR_NEXT     ; unpaused: the next pause starts at row 0
    jmp @arcade_scroll
@menu_open:
    cmp #$05
    bcs @skip_attr_cap
    cmp #$04
    bne @want_rows
    lda $0525
    bne @skip_attr_cap      ; drawing has begun
@want_rows:
    lda SPELL_MENU_ACTIVE
    beq @skip_attr_cap      ; level-up pane and other menus: leave the PPU alone
    lda SPELL_ATTR_NEXT
    cmp #SPELL_ATTR_ROWS
    bcc @capture
@skip_attr_cap:
    jmp @arcade_scroll
@capture:
    lda $01
    pha
    lda $02
    pha
    lda $03
    pha
    lda $04
    pha
    lda $05
    pha
    lda $FF
    and #$FB                ; PPU +1 increment
    sta $2000
    lda $072C
    clc
    adc #$28                ; SPELL_BOX_XOFF = $28
    pha
    lda $072A
    adc #$00
    and #$01
    asl
    asl
    adc #$23
    sta $01                 ; start_attr_nt ($23 or $27)
    pla
    lsr
    lsr
    lsr
    lsr
    lsr
    sta $02                 ; start_attr_col (0..7)
    lda #$08
    sec
    sbc $02
    cmp #$07
    bcc :+
    lda #$07
:
    sta $04                 ; bytes before the nametable wrap (1..7)
    lda #$01
    sta $05                 ; rows left this NMI
@cap_row:
    ldy SPELL_ATTR_NEXT
    ldx ArcadeAttrRowOff7,y ; SPELL_ATTR_BUF index (0, 7, ..., 35)
    tya
    asl
    asl
    asl
    adc #$C8
    sta $03                 ; attr_lo_base ($C8, $D0, ..., $F0)
    bit $2002
    lda $01
    sta $2006
    lda $03
    adc $02
    sta $2006
    lda $2007               ; dummy read to prime PPU buffer
    ldy $04
@cap_first:
    lda $2007
    sta SPELL_ATTR_BUF,x
    inx
    dey
    bne @cap_first
    lda #$07
    sec
    sbc $04
    beq @cap_next
    tay                     ; wrapped to the opposite nametable at column 0
    lda $01
    eor #$04
    sta $2006
    lda $03
    sta $2006
    lda $2007               ; dummy read
@cap_wrap:
    lda $2007
    sta SPELL_ATTR_BUF,x
    inx
    dey
    bne @cap_wrap
@cap_next:
    inc SPELL_ATTR_NEXT
    lda SPELL_ATTR_NEXT
    cmp #SPELL_ATTR_ROWS
    bcs @cap_done
    dec $05
    bne @cap_row
@cap_done:
    pla
    sta $05
    pla
    sta $04
    pla
    sta $03
    pla
    sta $02
    pla
    sta $01
@arcade_scroll:
    ; Top border Row 0 (scanlines 0..7) scrolls with cam_x (background)
    lda $0746
    and #$01
    sta $00
    lda $FF
    and #$FC
    ora $00
    sta $FF
    sta $2000
    bit $2002
    lda $FD
    sta $2005
    lda #$00
    sta $2005
@arcade_ret:
    lda #$06
    jmp $FFCC
@chk_saria:
    cmp #$02
    bne @restore_vanilla
    lda $0561
    sec
    sbc #$06
    cmp #$03
    bcs @restore_vanilla
    lda $12
    lsr
    lsr
    lsr
    and #$03
    tax
    lda ArcadeFoulWaterBanks8,x
    bne @write_r1
@restore_vanilla:
    lda $056B
    bne :+
    lda $0561
    cmp #$1C
    bne :+
    ldx #$00
    stx $64D5
    stx $8000
    lda #28                 ; vanilla Town R0
    sta $8001
:   lda $076E
    and #$FE
    asl
    asl
    ora #$06                ; vanilla Town R1 ($1E = 30)
@write_r1:
    ldx #$01
    stx $64D5
    stx $8000
    sta $8001
    sta LAVA_CHR_BANK
    lda #$06
    jmp $FFCC

UpdateWaldoHatChr8:
    lda BARBA_GEAR
    bmi @explicit
    lda WALDO_HAT
    cmp #WALDO_HAT_MAGIC
    bne @restore_hat
    lda #$01
    bne @have_head
@explicit:
    and #$03
@have_head:
    cmp #$01
    bne @restore_hat
@need_swap:
    ldy $0736
    cpy #$0B
    bne @restore_hat
    lda $076C
    cmp #$04
    beq @restore_hat
    lda #155
    lsr DOWNSTAB_HAT_WANT
    bcc :+
    lda #DOWNSTAB_HAT_BANK
:   ldx #$02
    stx $64D5
    stx $8000
    sta $8001
    lda #$02                ; bit 1 = R2 overridden
    sta DOWNSTAB_HAT_WANT
    bne @hat_done
@restore_hat:
    lda DOWNSTAB_HAT_WANT
    and #$02
    beq @hat_done
    lda #$00
    sta DOWNSTAB_HAT_WANT
    lda $0736
    cmp #$0B
    bne @hat_done
    lda $076E
    and #$FE
    asl
    asl
    ldx #$02
    stx $64D5
    stx $8000
    sta $8001
@hat_done:
    lda #$06
    jmp $FFCC

; Scratch ZP used locally during UpdateArcadeSigns8:
; $00/$01 = row1 ptr, $02 = buf_idx, $03 = col_idx (0..9), $04 = nt_base_hi ($22/$26),
; $05 = attr_hi ($23/$27), $06 = sign_pal, $07 = door_pal, $08/$09 = row2 ptr,
; $0A = sign_col (even), $0B = page, $0C = rug_pal, $0D = mode (0=arcade, 1=hyrule),
; $0E = slot_x, $0F = tmp
UpdateArcadeSigns8:
    lda $074C
    ora $0301
    ora $0524
    beq :+
    rts
:   lda PortalCount
    bne :+
    rts
:   lda $0707
    cmp ARCADE_SIGN_WORLD
    bne @room_changed
    lda $0561
    cmp ARCADE_SIGN_ROOM
    beq @chk_ad_step
@room_changed:
    lda #$00
    sta ARCADE_AD_STEP
    beq @do_work
@chk_ad_step:
    lda ARCADE_AD_STEP
    cmp #$FD
    bcc :+
    rts
:   lda ARCADE_SIGN_PEND
    bne @do_work
    lda $072C
    cmp ARCADE_SIGN_CAM_LO
    bne @do_work
    lda $072A
    cmp ARCADE_SIGN_CAM_HI
    bne @do_work
    rts
@do_work:
    ldx #$0F
@save_zp:
    lda $00,x
    pha
    dex
    bpl @save_zp
    lda $0707
    cmp ARCADE_SIGN_WORLD
    bne @reset_room
    lda $0561
    cmp ARCADE_SIGN_ROOM
    beq @same_room
@reset_room:
    lda $0707
    sta ARCADE_SIGN_WORLD
    lda $0561
    sta ARCADE_SIGN_ROOM
    lda #$01
    sta ARCADE_SIGN_PEND
    lda #$00
    sta ARCADE_AD_STEP
    lda #ARCADE_AD_SPEED
    sta ARCADE_AD_TIMER
    lda $051A
    eor $12
    and #$0F
    tax
    lda ArcadeAdStartLo,x
    sta ARCADE_AD_PTR_LO
    lda ArcadeAdStartHi,x
    sta ARCADE_AD_PTR_HI
    lda #$00
    ldx #$0F
@clr_slots:
    sta ARCADE_SIGN_COL_LO,x
    sta ARCADE_SIGN_COL_HI,x
    dex
    bpl @clr_slots
@same_room:
    ldx PortalCount
    dex
    lda #$00
    sta $02                 ; buf_idx = 0
    lda $0707
    cmp #$01
    bne @hyrule_mode
    lda $056B
    bne @hyrule_mode
    lda $0561
    cmp #$1C
    bne @hyrule_mode
    lda #$00
    beq @start_loop
@hyrule_mode:
    lda #$01
@start_loop:
    sta $0D
    beq :+
    jmp @loop
:   lda ARCADE_SIGN_COL_HI + 15
    bne @loop_start
    lda #$01
    sta ARCADE_SIGN_COL_HI + 15
    ldy $02
    lda #$3F
    sta $0302,y
    iny
    lda #$01
    sta $0302,y
    iny
    lda #$0F
    sta $0302,y
    iny
    txa
    pha
    ldx #$00
@pal_cp:
    lda ArcadePalBytes,x
    sta $0302,y
    iny
    inx
    cpx #$0F
    bne @pal_cp
    sty $02
    pla
    tax
@loop_start:
    lda $072A
    beq @loop
    lda #$00
    sta ARCADE_SIGN_COL_HI + 12
@loop:
    lda $0D
    bne @chk_hyrule
    lda PortalTblTown,x
    bne @next_hop
    lda PortalTblRoom,x
    cmp #$1C
    bne @next_hop
    lda PortalTblPage,x
    sta $0B
    lda PortalTblXlo,x
    sta $0C
    jmp @have_coords
@chk_hyrule:
    lda $0707
    cmp HyruleTblWorld,x
    bne @next_hop
    ora #$00
    beq @h_w0
    lda $056B
    jmp @h_cmp_sub
@h_w0:
    lda $0706
@h_cmp_sub:
    cmp HyruleTblSub,x
    bne @next_hop
    lda $0561
    cmp HyruleTblRoom,x
    bne @next_hop
    lda HyruleTblPage,x
    sta $0B
    lda HyruleTblXlo,x
    sta $0C
    jmp @have_coords
@next_hop:
    jmp @next
@early_done:
    jmp @done
@have_coords:
    stx $0E                 ; save slot_x
    lda $0C
    clc
    adc #$08
    and #$F0
    lsr a
    lsr a
    lsr a
    sec
    sbc #$04
    sta $0A                 ; $0A = sign_col (even, signed, 10 tiles wide centered on door)
    ; Bounding-box cull: skip the 10-column loop when all 10 columns are far
    ; offscreen or already drawn & strictly inside [cam_x, cam_x + 255].
    lda $0B
    bit $0A
    bpl :+
    sec
    sbc #$01
:   sta $04                 ; $04 = col0_hi
    lda $0A
    asl a
    asl a
    asl a
    sec
    sbc $072C
    sta $0F                 ; $0F = dx0_lo
    lda $04
    sbc $072A               ; A = dx0_hi (signed)
    sta $04
    bmi @chk_bbox_left
    cmp #$02
    bcs @bbox_clear
    cmp #$01
    bne @chk_bbox_inside
    lda $0F
    cmp #$14
    bcs @bbox_clear
    bcc @bbox_need_cols     ; 256 <= dx0 < 276
@chk_bbox_inside:
    lda $0F
    cmp #$B8
    bcs @bbox_need_cols
    lda ARCADE_SIGN_COL_LO,x
    cmp #$FF
    bne @bbox_need_cols
    lda ARCADE_SIGN_COL_HI,x
    cmp #$03
    bne @bbox_need_cols
    jmp @next
@chk_bbox_left:
    lda $0F
    clc
    adc #$48                ; dx9 = dx0 + 72 ($48)
    tay
    lda $04
    adc #$00
    bpl @bbox_need_cols     ; dx9_hi >= 0 -> col9 is on screen or to the right
    cmp #$FF
    bcc @bbox_clear
    cpy #$E8
    bcs @bbox_need_cols
@bbox_clear:
    lda #$00
    sta ARCADE_SIGN_COL_LO,x
    sta ARCADE_SIGN_COL_HI,x
    jmp @next
@bbox_need_cols:
    ; $04/$05 (nametable high bytes) are set per column in @col_loop.

    ; Palette indices for this portal
    ldy PortalTblGameId,x
    dey
    lda SignPalByGameId,y
    sta $06                 ; sign_pal (0..2)
    lda DoorPalByGameId,y
    sta $07                 ; door_pal (0..2)
    lda RugPalByGameId,y
    sta $0C                 ; rug_pal (0..2)

    ; Pick 2-row marquee text pointers based on discovery state (always keep game name after clearing)
    lda $0D
    bne @normal_sign        ; Hyrule spot itself is always discovered on entry
    jsr IsSlotDiscovered8
    bne @normal_sign
    lda #<ArcadeSignOutOfOrder
    sta $00
    lda #>ArcadeSignOutOfOrder
    sta $01
    lda #<(ArcadeSignOutOfOrder + 8)
    sta $08
    lda #>(ArcadeSignOutOfOrder + 8)
    sta $09
    bne @cols_start
@normal_sign:
    lda PortalTblSignLo,x
    sta $00
    lda PortalTblSignHi,x
    sta $01
    clc
    lda $00
    adc #$08
    sta $08
    lda $01
    adc #$00
    sta $09

@cols_start:
    lda #$00
    sta $03                 ; col_idx = 0..9
@col_loop:
    ; Column page: a door near a page's left edge has sign_col < 0 (e.g. the
    ; Feud booth at page 1 x=$08 -> -2), so its first columns belong to the
    ; previous page; a door near the right edge can spill into the next page.
    lda $0A
    clc
    adc $03
    tay                     ; Y = sign_col + col_idx (signed, -4..35)
    ldx $0B                 ; X = column page
    cmp #$20
    bcc @col_page_ok        ; 0..31: this page
    dex
    cmp #$E0
    bcs @col_page_ok        ; negative: previous page
    inx                     ; 32..: next page
    inx
@col_page_ok:
    txa
    and #$01
    asl a
    asl a
    ora #$22
    sta $04                 ; $22 or $26 (rows 16..19) for this column
    ora #$01
    sta $05                 ; $23 or $27 (rows 24..27 + attr)
    ; Compute dx = col_x - cam_x
    tya
    asl a
    asl a
    asl a
    sec
    sbc $072C
    sta $0F                 ; $0F = dx_lo
    txa
    sbc $072A               ; A = dx_hi (signed)
    beq @in_draw_win        ; 0 <= dx <= 255: visible on screen
    cmp #$01
    beq @chk_dx_right
    cmp #$FF
    beq @chk_dx_left
    jmp @clear_col          ; far offscreen (<= -257 or >= 512)
@chk_dx_right:
    lda $0F
    cmp #$0C
    bcc @in_draw_win        ; 256 <= dx <= 267: offscreen right seam (flushes before entering screen)
    cmp #$14
    bcs @clear_col_hop      ; dx >= 276: far offscreen right
    jmp @col_next           ; 268..275: hysteresis
@chk_dx_left:
    lda $0F
    cmp #$F0
    bcs @in_draw_win        ; -16 <= dx <= -1: offscreen left seam (flushes before entering screen)
    cmp #$E8
    bcc @clear_col_hop      ; dx < -24: far offscreen left
    jmp @col_next           ; -24..-17: hysteresis
@clear_col_hop:
    jmp @clear_col

@in_draw_win:
    ; Skip if this column is already marked drawn
    ldx $0E
    ldy $03
    cpy #$08
    bcs @chk_col_hi
    lda SignBitMask,y
    and ARCADE_SIGN_COL_LO,x
    beq @need_draw
    jmp @col_next
@chk_col_hi:
    lda SignBitMask - 8,y
    and ARCADE_SIGN_COL_HI,x
    beq @need_draw
    jmp @col_next

@need_draw:
    ; Flush and stop if buffer 0 is getting full (max 96 payload bytes, 1 col <= 33 bytes)
    lda $02
    cmp #$3A
    bcc @do_draw
    jmp @cap_done

@do_draw:
    ; 1. Queue 4-tile vertical sign column (rows 16..19)
    ldy $02
    lda $04                 ; $22 or $26
    sta $0302,y
    iny
    lda $0A
    clc
    adc $03
    and #$1F
    sta $0F                 ; $0F = nt_col (0..31, wrapped into the column's page)
    sta $0302,y
    iny
    lda #$84                ; vertical (+32), 4 tiles
    sta $0302,y
    iny
    sty $02
    ldx $0E
    ldy PortalTblGameId,x
    dey
    lda ArcadeMul8Tbl,y
    sta ARCADE_SIGN_COL_HI + 14 ; save game_idx*8 for this slot's sign
    lda ArcadeMul12Tbl,y
    sta ARCADE_SIGN_COL_HI + 13 ; save game_idx*12 for this slot's door/rug
    ldx $03
    beq @col_border_l
    cpx #$09
    beq @col_border_r
    lda $0D
    bne @hyrule_rail_top
    ldy ARCADE_SIGN_COL_HI + 14
    lda ArcadeMarqueeTbl + 4,y ; HTop
    bne @emit_rail_top
@hyrule_rail_top:
    lda #$CB                ; top rail
@emit_rail_top:
    ldy $02
    sta $0302,y
    iny
    sty $02
    txa
    sec
    sbc #$01
    tay
    lda ($00),y
    pha
    lda ($08),y
    ldy $02
    tax                     ; X = row 2 char
    pla                     ; A = row 1 char
    sta $0302,y
    iny
    txa
    sta $0302,y
    iny
    sty $02
    lda $0D
    bne @hyrule_rail_bot
    ldy ARCADE_SIGN_COL_HI + 14
    lda ArcadeMarqueeTbl + 5,y ; HBot
    bne @emit_rail_bot
@hyrule_rail_bot:
    lda #$CB                ; bottom rail
@emit_rail_bot:
    ldy $02
    sta $0302,y
    iny
    jmp @sign_tiles_done
@col_border_l:
    lda $0D
    bne @hyrule_border
    ldy ARCADE_SIGN_COL_HI + 14
    ldx $02
    lda ArcadeMarqueeTbl + 0,y ; TL
    sta $0302,x
    inx
    lda ArcadeMarqueeTbl + 6,y ; VLeft
    sta $0302,x
    inx
    sta $0302,x
    inx
    lda ArcadeMarqueeTbl + 2,y ; BL
    sta $0302,x
    inx
    txa
    tay
    jmp @sign_tiles_done
@col_border_r:
    lda $0D
    bne @hyrule_border
    ldy ARCADE_SIGN_COL_HI + 14
    ldx $02
    lda ArcadeMarqueeTbl + 1,y ; TR
    sta $0302,x
    inx
    lda ArcadeMarqueeTbl + 7,y ; VRight
    sta $0302,x
    inx
    sta $0302,x
    inx
    lda ArcadeMarqueeTbl + 3,y ; BR
    sta $0302,x
    inx
    txa
    tay
    jmp @sign_tiles_done
@hyrule_border:
    ldy $02
    lda #$CA                ; corner
    sta $0302,y
    iny
    lda #$CC                ; vertical bar
    sta $0302,y
    iny
    sta $0302,y
    iny
    lda #$CA                ; corner
    sta $0302,y
    iny
@sign_tiles_done:
    sty $02

    ; 2. Queue sign attribute byte (attr row 4) if first drawn column in its 32px block
    lda $0A
    and #$02
    beq @sattr_even
    lda $03
    clc
    adc #10
    tax
    bne @sattr_chk
@sattr_even:
    ldx $03
@sattr_chk:
    ldy $0E                 ; Y = slot_x
    lda SignAttrGroupLoMask,x
    and ARCADE_SIGN_COL_LO,y
    bne @sattr_done
    lda SignAttrGroupHiMask,x
    and ARCADE_SIGN_COL_HI,y
    bne @sattr_done
    ; Compute attr value from SignAttrType,x and sign_pal ($06)
    lda SignAttrType,x
    ldy $06
    cmp #$01
    beq @sattr_left
    cmp #$02
    beq @sattr_right
    lda SignAttrFull,y
    jmp @sattr_emit
@sattr_left:
    lda SignAttrLeftSign,y
    jmp @sattr_emit
@sattr_right:
    lda SignAttrRightSign,y
@sattr_emit:
    pha
    ldy $02
    lda $05                 ; $23 or $27
    sta $0302,y
    iny
    lda $0F                 ; nt_col
    lsr a
    lsr a
    clc
    adc #$E0
    sta $0302,y
    iny
    lda #$01
    sta $0302,y
    iny
    pla
    sta $0302,y
    iny
    sty $02
@sattr_done:

    ; 2b. Door 6-tile vertical column (rows 20..25, col_idx 4..5 in Barba's Arcade)
    lda $0D
    bne @door_done
    lda $03
    cmp #$04
    beq @do_door
    cmp #$05
    bne @door_done
@do_door:
    ldy $02
    lda $04                 ; $22 or $26; row 20 is $2280/$2680
    sta $0302,y
    iny
    lda $0F                 ; nt_col
    ora #$80
    sta $0302,y
    iny
    lda #$86                ; vertical (+32), 6 tiles
    sta $0302,y
    iny
    ldx ARCADE_SIGN_COL_HI + 13 ; game_idx * 12
    lda $03
    cmp #$04
    beq @door_col_ready
    txa
    clc
    adc #$06
    tax
@door_col_ready:
    lda #$06
    sta ARCADE_SIGN_COL_HI + 12 ; loop counter 6
@door_loop:
    lda ArcadeDoorTbl,x
    sta $0302,y
    iny
    inx
    dec ARCADE_SIGN_COL_HI + 12
    bne @door_loop
    sty $02
@door_done:

    ; 3. Rug 2-tile vertical column + door/rug attr (only for col_idx 2..7)
    lda $03
    cmp #$02
    bcc @mark_drawn_hop
    cmp #$08
    bcc @do_rug
@mark_drawn_hop:
    jmp @mark_drawn
@do_rug:

    ldy $02
    lda $05                 ; $23 or $27 (row 26 = $2340/$2740 + nt_col)
    sta $0302,y
    iny
    lda $0F                 ; nt_col
    clc
    adc #$40
    sta $0302,y
    iny
    lda #$82                ; vertical (+32), 2 tiles
    sta $0302,y
    iny
    lda $0D
    bne @hyrule_rug
    lda $03
    sec
    sbc #$02                ; 0..5
    asl a                   ; 0, 2, 4, 6, 8, 10
    clc
    adc ARCADE_SIGN_COL_HI + 13 ; + game_idx * 12
    tax
    lda ArcadeRugTbl,x
    sta $0302,y
    iny
    lda ArcadeRugTbl + 1,x
    sta $0302,y
    iny
    bne @rug_tiles_done
@hyrule_rug:
    lda #$A5
    sta $0302,y
    iny
    lda #$A6
    sta $0302,y
    iny
@rug_tiles_done:
    sty $02

    ; Rug & door attr rows 5 & 6
    lda $03
    sec
    sbc #$02                ; 0..5
    tax
    lda $0A
    and #$02                ; bit 1 of sign_col (0=even, 2=odd)
    beq @rattr_even
    txa
    clc
    adc #$06                ; 6..11
    tax
@rattr_even:
    ldy $0E                 ; Y = slot_x
    lda RugAttrGroupLoMask,x
    and ARCADE_SIGN_COL_LO,y
    bne @mark_drawn_hop

    lda RugAttrKind,x
    beq @rattr_k0
    cmp #$01
    beq @rattr_k1
    cmp #$02
    beq @rattr_k2
    ; Kind 3 (odd sign_col, c=6..7): row5=$FF, row6=(rug_pal<<4)|$CF
    lda #$FF
    pha
    lda $0C
    asl a
    asl a
    asl a
    asl a
    ora #$CF
    jmp @rattr_emit
@rattr_k0:
    ; Kind 0 (even sign_col, c=2..3): row5=$FF, row6=(rug_pal<<6)|$3F
    lda #$FF
    pha
    lda $0C
    asl a
    asl a
    asl a
    asl a
    asl a
    asl a
    ora #$3F
    jmp @rattr_emit
@rattr_k1:
    ; Kind 1 (even sign_col, c=4..7): row5=LeftSign[door_pal], row6=door_pal|$0C|(rug_pal<<4)|(rug_pal<<6)
    ldy $07
    lda SignAttrLeftSign,y
    pha
    lda $0C
    asl a
    asl a
    ora $0C
    asl a
    asl a
    asl a
    asl a
    ora #$0C
    ora $07
    jmp @rattr_emit
@rattr_k2:
    ; Kind 2 (odd sign_col, c=2..5): row5=RightSign[door_pal], row6=$03|(door_pal<<2)|(rug_pal<<4)|(rug_pal<<6)
    ldy $07
    lda SignAttrRightSign,y
    pha
    lda $0C
    asl a
    asl a
    ora $0C
    asl a
    asl a
    ora $07
    asl a
    asl a
    ora #$03
@rattr_emit:
    ; Stack has row5_val; A has row6_val
    ldy $02
    tax                     ; X = row6_val
    lda $05
    sta $0302,y
    iny
    lda $0F                 ; nt_col
    lsr a
    lsr a
    clc
    adc #$E8                ; attr row 5 lo
    sta $0302,y
    iny
    lda #$01
    sta $0302,y
    iny
    pla                     ; row5_val
    sta $0302,y
    iny
    lda $05
    sta $0302,y
    iny
    lda $0F
    lsr a
    lsr a
    clc
    adc #$F0                ; attr row 6 lo
    sta $0302,y
    iny
    lda #$01
    sta $0302,y
    iny
    txa                     ; row6_val
    sta $0302,y
    iny
    sty $02

@mark_drawn:
    ldx $0E
    ldy $03
    cpy #$08
    bcs @mark_hi
    lda SignBitMask,y
    ora ARCADE_SIGN_COL_LO,x
    sta ARCADE_SIGN_COL_LO,x
    jmp @col_next
@mark_hi:
    lda SignBitMask - 8,y
    ora ARCADE_SIGN_COL_HI,x
    sta ARCADE_SIGN_COL_HI,x
    jmp @col_next

@clear_col:
    ldx $0E
    ldy $03
    cpy #$08
    bcs @clr_col_hi
    lda SignBitMask,y
    eor #$FF
    and ARCADE_SIGN_COL_LO,x
    sta ARCADE_SIGN_COL_LO,x
    jmp @col_next
@clr_col_hi:
    lda SignBitMask - 8,y
    eor #$FF
    and ARCADE_SIGN_COL_HI,x
    sta ARCADE_SIGN_COL_HI,x

@col_next:
    inc $03
    lda $03
    cmp #$0A
    bcs @slot_done
    jmp @col_loop
@slot_done:
    ldx $0E
@next:
    dex
    bmi @all_done
    jmp @loop

@all_done:
    lda $0D
    bne @all_clear
    lda $072A
    bne @all_clear
    lda ARCADE_SIGN_COL_HI + 12
    bne @all_clear
    lda $02
    cmp #$18
    bcs @cap_done           ; retry left-door black fill on next frame if buffer busy
    lda #$01
    sta ARCADE_SIGN_COL_HI + 12
    ldy $02
    ldx #$00                ; cols 0..1 ($2260/$2261, 7 rows), cols 2..3 ($2282/$2283, 6 rows)
@ldoor_col:
    lda #$22
    sta $0302,y
    iny
    cpx #$02
    bcs @ldoor_c23
    txa
    ora #$60
    sta $0302,y
    iny
    lda #$87                ; vertical (+32), 7 rows (19..25)
    bne @ldoor_fill
@ldoor_c23:
    txa
    ora #$80                ; $82, $83 (row 20, cols 2..3)
    sta $0302,y
    iny
    lda #$86                ; vertical (+32), 6 rows (20..25)
@ldoor_fill:
    sta $0302,y
    iny
    and #$07
    sta $0F                 ; count = 7 or 6
    lda #$F4                ; solid black tile
@ldoor_px:
    sta $0302,y
    iny
    dec $0F
    bne @ldoor_px
    inx
    cpx #$04
    bcc @ldoor_col
    sty $02
@all_clear:
    lda #$00
    sta ARCADE_SIGN_PEND
    lda $072C
    sta ARCADE_SIGN_CAM_LO
    lda $072A
    sta ARCADE_SIGN_CAM_HI
    jmp @flush_done
@cap_done:
    lda #$01
    sta ARCADE_SIGN_PEND
@flush_done:
    ldy $02
    beq @done
    lda #$FF
    sta $0302,y
    sty $0301
@done:
    ldx #$00
@rest_sign_zp:
    pla
    sta $00,x
    inx
    cpx #$10
    bne @rest_sign_zp
    rts

; Replace the top HUD inside Barba's Arcade ($0707=1, $056B=0, $0561=$1C) with a 3-row
; bulb-chase marquee (row 0 = top border, row 1 = single-line scrolling text, row 2 = bottom border,
; row 3 = cleared solid black) across both nametables ($2000/$2400).
; Row 0 and Row 2 scroll with cam_x (background); only Row 1 scrolls with cam_x + ARCADE_AD_PX.
UpdateArcadeAd8:
    lda $0707
    cmp #$01
    beq :+
    rts
:
    lda $056B
    beq :+
    rts
:
    lda $0561
    cmp #$1C
    beq :+
    rts
:
    lda #$00
    sta $074F               ; suppress vanilla HUD meter/level/XP redraws in Barba's Arcade
    lda $0524
    beq @unpaused_jump
    lda $074C
    cmp #$02
    bne @in_pause
    rts
@unpaused_jump:
    jmp @unpaused
@in_pause:
    lda #$FF
    sta ARCADE_SIGN_ROOM    ; force booth signs/doors/rugs redraw after unpause
@ret_p:
    rts
@unpaused:
@chk_live_tick:
    lda ARCADE_AD_STEP
    cmp #$06
    bcc @chk_busy
    ; Advance ticker 1 px every 2 frames while unpaused (even if $0301 is busy)
    inc ARCADE_AD_TIMER
    lda ARCADE_AD_TIMER
    and #$01
    bne @chk_busy
    inc ARCADE_AD_PX_LO
    bne @chk_busy
    lda ARCADE_AD_PX_HI
    eor #$01
    sta ARCADE_AD_PX_HI
@chk_busy:
    lda $074C
    ora $0301
    ora $0726
    beq @dispatch
@ret:
    rts
@dispatch:
    lda ARCADE_AD_STEP
    beq @step0_nt0_top
    cmp #$01
    bne :+
    jmp @step1_nt1_top
:
    cmp #$02
    bne :+
    jmp @step2_nt0_bot
:
    cmp #$03
    bne :+
    jmp @step3_nt1_bot
:
    cmp #$04
    bne :+
    jmp @step4_row1_a
:
    cmp #$05
    bne :+
    jmp @step5_row1_b
:
    jmp @step6_live

; Helper: write 32x A to $0302+X (hi=Y, lo=$00/$20/$40/$60 in $02), returns X += 35.
@fill32_pkt:
    pha
    tya
    sta $0302,x
    lda $02
    sta $0303,x
    lda #32
    sta $0304,x
    pla
    ldy #$00
:
    sta $0305,x
    inx
    iny
    cpy #32
    bne :-
    inx
    inx
    inx
    rts

@step0_nt0_top:
    ; NT0 Row 0 ($2000): 32x HTop + NT0 Attr 0 ($23C0): 8x $AA
    ldx #$00
    ldy #$20
    stx $02
    lda ArcadeMarqueeTbl + 4 ; HTop
    jsr @fill32_pkt
    lda #$23
    sta $0302,x
    lda #$C0
    sta $0303,x
    lda #$08
    sta $0304,x
    ldy #$00
    lda #$AA
:
    sta $0305,x
    inx
    iny
    cpy #$08
    bne :-
    lda #$FF
    sta $0305,x
    lda #46
    sta $0301
    lda #$01
    sta ARCADE_AD_STEP
    rts

@step1_nt1_top:
    ; NT1 Row 0 ($2400): 32x HTop + NT1 Attr 0 ($27C0): 8x $AA
    ldx #$00
    ldy #$24
    stx $02
    lda ArcadeMarqueeTbl + 4 ; HTop
    jsr @fill32_pkt
    lda #$27
    sta $0302,x
    lda #$C0
    sta $0303,x
    lda #$08
    sta $0304,x
    ldy #$00
    lda #$AA
:
    sta $0305,x
    inx
    iny
    cpy #$08
    bne :-
    lda #$FF
    sta $0305,x
    lda #46
    sta $0301
    lda #$02
    sta ARCADE_AD_STEP
    rts

@step2_nt0_bot:
    ; NT0 Row 2 ($2040): 32x HBot + NT0 Row 3 ($2060): 32x $F4
    ldx #$00
    ldy #$20
    lda #$40
    sta $02
    lda ArcadeMarqueeTbl + 5 ; HBot
    jsr @fill32_pkt
    ldy #$20
    lda #$60
    sta $02
    lda #$F4
    jsr @fill32_pkt
    lda #$FF
    sta $0302,x
    lda #70
    sta $0301
    lda #$03
    sta ARCADE_AD_STEP
    rts

@step3_nt1_bot:
    ; NT1 Row 2 ($2440): 32x HBot + NT1 Row 3 ($2460): 32x $F4
    ldx #$00
    ldy #$24
    lda #$40
    sta $02
    lda ArcadeMarqueeTbl + 5 ; HBot
    jsr @fill32_pkt
    ldy #$24
    lda #$60
    sta $02
    lda #$F4
    jsr @fill32_pkt
    lda #$FF
    sta $0302,x
    lda #70
    sta $0301
    lda #$04
    sta ARCADE_AD_STEP
    rts

; Compute vis_col = ((top_nt << 5) | (top_x >> 3)) & 63 in A.
@calc_vis_col:
    lda $FD
    clc
    adc ARCADE_AD_PX_LO
    pha
    lda $0746
    and #$01
    adc ARCADE_AD_PX_HI
    and #$01
    asl a
    asl a
    asl a
    asl a
    asl a
    sta $02
    pla
    lsr a
    lsr a
    lsr a
    ora $02
    rts

; Append 1-byte Row 1 packet at $0302,y for column $03 (0..63), char A. Advances Y by 4.
@emit_col_pkt:
    pha
    lda $03
    and #$20
    beq :+
    lda #$24
    bne :++
:
    lda #$20
:
    sta $0302,y
    lda $03
    and #$1F
    ora #$20
    sta $0303,y
    lda #$01
    sta $0304,y
    pla
    sta $0305,y
    iny
    iny
    iny
    iny
    rts

; Advance ($00) by +1 with wrap at ArcadeAdScrollEnd -> ArcadeAdScrollStr.
@ptr_inc:
    inc $00
    bne :+
    inc $01
:
    lda $00
    cmp #<ArcadeAdScrollEnd
    bne :+
    lda $01
    cmp #>ArcadeAdScrollEnd
    bne :+
    lda #<ArcadeAdScrollStr
    sta $00
    lda #>ArcadeAdScrollStr
    sta $01
:
    rts

; Decrement ($00) by -1 with wrap at ArcadeAdScrollStr -> ArcadeAdScrollEnd - 1.
@ptr_dec:
    lda $00
    cmp #<ArcadeAdScrollStr
    bne :+
    lda $01
    cmp #>ArcadeAdScrollStr
    bne :+
    lda #<ArcadeAdScrollEnd
    sta $00
    lda #>ArcadeAdScrollEnd
    sta $01
:
    lda $00
    bne :+
    dec $01
:
    dec $00
    rts

@step4_row1_a:
    ; Init Row 1 cols (vis_col - 1) .. (vis_col + 16) [18 cols = 72 bytes <= 96]
    jsr @calc_vis_col
    sta ARCADE_AD_COL
    lda $00
    pha
    lda $01
    pha
    lda ARCADE_AD_PTR_LO
    sta $00
    lda ARCADE_AD_PTR_HI
    sta $01
    jsr @ptr_dec            ; start at ARCADE_AD_PTR - 1
    lda ARCADE_AD_COL
    sec
    sbc #$01
    and #$3F
    sta $03
    ldy #$00
    ldx #$00
@s4_loop:
    lda ($00,x)
    jsr @emit_col_pkt
    jsr @ptr_inc
    inc $03
    lda $03
    and #$3F
    sta $03
    cpy #(18 * 4)
    bne @s4_loop
    lda #$FF
    sta $0302,y
    iny
    sty $0301
    pla
    sta $01
    pla
    sta $00
    lda #$05
    sta ARCADE_AD_STEP
    rts

@step5_row1_b:
    ; Init Row 1 cols (ARCADE_AD_COL + 17) .. (ARCADE_AD_COL + 33) [17 cols = 68 bytes <= 96]
    lda $00
    pha
    lda $01
    pha
    lda ARCADE_AD_PTR_LO
    sta $00
    lda ARCADE_AD_PTR_HI
    sta $01
    ldx #17
:
    jsr @ptr_inc
    dex
    bne :-
    lda ARCADE_AD_COL
    clc
    adc #17
    and #$3F
    sta $03
    ldy #$00
    ldx #$00
@s5_loop:
    lda ($00,x)
    jsr @emit_col_pkt
    jsr @ptr_inc
    inc $03
    lda $03
    and #$3F
    sta $03
    cpy #(17 * 4)
    bne @s5_loop
    lda #$FF
    sta $0302,y
    iny
    sty $0301
    pla
    sta $01
    pla
    sta $00
    lda #$06
    sta ARCADE_AD_STEP
    rts

@step6_live:
    jsr @calc_vis_col
    sec
    sbc ARCADE_AD_COL
    and #$3F
    bne :+
    rts
:
    cmp #$20
    bcc @scroll_right
    ; Scrolled left (walking left faster than ticker): count = 64 - delta, cap at 8
    eor #$3F
    clc
    adc #$01
    cmp #$09
    bcc :+
    lda #$08
:
    sta $04
    lda $00
    pha
    lda $01
    pha
    lda ARCADE_AD_PTR_LO
    sta $00
    lda ARCADE_AD_PTR_HI
    sta $01
    ldy #$00
@sl_loop:
    jsr @ptr_dec
    lda ARCADE_AD_COL
    sec
    sbc #$01
    and #$3F
    sta ARCADE_AD_COL
    sec
    sbc #$01
    and #$3F
    sta $03
    ; Save $00/$01, step -1 to read (ARCADE_AD_PTR - 1), then restore
    lda $00
    pha
    lda $01
    pha
    jsr @ptr_dec
    ldx #$00
    lda ($00,x)
    jsr @emit_col_pkt
    pla
    sta $01
    pla
    sta $00
    dec $04
    bne @sl_loop
    beq @live_commit
@scroll_right:
    ; Scrolled right (walking right or ticker): cap at 8
    cmp #$09
    bcc :+
    lda #$08
:
    sta $04
    lda $00
    pha
    lda $01
    pha
    lda ARCADE_AD_PTR_LO
    sta $00
    lda ARCADE_AD_PTR_HI
    sta $01
    ldy #$00
@sr_loop:
    jsr @ptr_inc
    lda ARCADE_AD_COL
    clc
    adc #$01
    and #$3F
    sta ARCADE_AD_COL
    clc
    adc #33
    and #$3F
    sta $03
    ; Save $00/$01, advance +33 to read (ARCADE_AD_PTR + 33), then restore
    lda $00
    pha
    lda $01
    pha
    ldx #33
:
    jsr @ptr_inc
    dex
    bne :-
    ldx #$00
    lda ($00,x)
    jsr @emit_col_pkt
    pla
    sta $01
    pla
    sta $00
    dec $04
    bne @sr_loop
@live_commit:
    lda $00
    sta ARCADE_AD_PTR_LO
    lda $01
    sta ARCADE_AD_PTR_HI
    lda #$FF
    sta $0302,y
    iny
    sty $0301
    pla
    sta $01
    pla
    sta $00
    rts

ArcadeAdStartLo:
    .byte <AdMsg00, <AdMsg01, <AdMsg02, <AdMsg03, <AdMsg04, <AdMsg05, <AdMsg06, <AdMsg07
    .byte <AdMsg08, <AdMsg09, <AdMsg10, <AdMsg11, <AdMsg12, <AdMsg13, <AdMsg14, <AdMsg15
ArcadeAdStartHi:
    .byte >AdMsg00, >AdMsg01, >AdMsg02, >AdMsg03, >AdMsg04, >AdMsg05, >AdMsg06, >AdMsg07
    .byte >AdMsg08, >AdMsg09, >AdMsg10, >AdMsg11, >AdMsg12, >AdMsg13, >AdMsg14, >AdMsg15

ArcadeAdScrollStr:
AdMsg00: ArcadeScrollText "WELCOME TO BARBA'S ARCADE!   NO SHOES, NO SHIRT, NO PROBLEM!   "
AdMsg01: ArcadeScrollText "TODAY'S SPECIAL... BURNT CARPET AND LUKEWARM SODA!   "
AdMsg02: ArcadeScrollText "ATTENTION PATRONS!   PLEASE DO NOT FEED THE DRAGON!   "
AdMsg03: ArcadeScrollText "LOST AND FOUND... ONE GREEN HAT, SLIGHTLY SINGED!   "
AdMsg04: ArcadeScrollText "HIGH SCORE... BARBA, 9999999!   SECOND PLACE... ALSO BARBA!   "
AdMsg05: ArcadeScrollText "QUARTER MACHINE IS OUT OF ORDER!   RUBIES AND TEARS ACCEPTED!   "
AdMsg06: ArcadeScrollText "CARPET CLEANING IN PROGRESS... JUST KIDDING, IT'S ASH!   "
AdMsg07: ArcadeScrollText "FREE REFILLS ON LAVA!   ASK YOUR LOCAL LIZALFOS FOR DETAILS!   "
AdMsg08: ArcadeScrollText "REMINDER... SETTING CABINETS ON FIRE VOIDS YOUR MEMBERSHIP!   "
AdMsg09: ArcadeScrollText "NOW HIRING!   NIGHT SHIFT CARPET SWEEPER, MUST BE FIREPROOF!   "
AdMsg10: ArcadeScrollText "ERROR?   WE DON'T KNOW HIM!   THIS IS A CLASSY ESTABLISHMENT!   "
AdMsg11: ArcadeScrollText "PALACE 6 SAFETY INSPECTOR GAVE US ZERO STARS!   NEW RECORD!   "
AdMsg12: ArcadeScrollText "UNATTENDED LINKS WILL BE GIVEN ESPRESSO AND A BOOMERANG!   "
AdMsg13: ArcadeScrollText "THANK YOU FOR NOT LICKING THE CRT SCREENS!   "
AdMsg14: ArcadeScrollText "BIRTHDAY PARTIES!   BRING YOUR CAKE, BARBA BRINGS THE OVEN!   "
AdMsg15: ArcadeScrollText "BREAKING NEWS... GANNON STILL HASN'T PAID HIS TAB FROM 1987!   "
         ArcadeScrollText "HAVE YOU TRIED OUR GARLIC POPCORN?   NEITHER HAVE WE!   "
         ArcadeScrollText "NOT RESPONSIBLE FOR SUDDENLY MISSING EYEBROWS!   "
         ArcadeScrollText "HYRULE BOWLING LEAGUE... NO FIREBALLS IN LANE 4!   "
         ArcadeScrollText "ALL TOKENS ARE NON REFUNDABLE AND PROBABLY MELTED!   "
         ArcadeScrollText "WEATHER FORECAST... 100 PERCENT CHANCE OF ROARING!   "
         ArcadeScrollText "QUIET PLEASE!   BABY WYRMLINGS NAPPING BEHIND CABINET 3!   "
         ArcadeScrollText "KEEP YOUR SCALES POLISHED AND YOUR QUARTERS SHINY!   "
         ArcadeScrollText "CONGRATULATIONS!   YOU READ THE WHOLE MARQUEE!   OR DID YOU?   "
ArcadeAdScrollEnd:

; Town/palace burn filter in PORTAL_BANK (Bank 8), freeing BANK6 space.
; Dispatches to BarbaTownBurn6_Do (Bank 6) with metatile ID on stack, or returns via $FFC5.
BarbaTownBurn8:
    lda $0707
    cmp #$01
    bne @burn_ok
    lda $056B
    bne @burn_ok
    lda $0561
    cmp #$1C
    beq @skip               ; Barba's Arcade tiles are fireproof
@burn_ok:
    lda $0480
    clc
    adc #$03
    sta $39
    lda $047E
    clc
    adc #$04
    adc $072C
    sta $5D
    lda $072A
    adc #$00
    sta $4B
    ldx #$10
    ldy #$1C
    jsr $EAE8
    ldy $0707
    bne @town_filter
    ; North Palace: only sleeping Zelda ($4E head, $4F body) burns.
    cmp #$4E
    beq @do_burn
    cmp #$4F
    beq @do_burn
@skip:
    jmp $FFC5
@town_filter:
    ldy $02
    cpy #$C0
    bcs @skip
    cmp #$40
    beq @check_ground_below
    cmp #$91
    beq @skip
    cmp #$89
    bcc @check_cloud
    cmp #$8D
    bcc @skip
@check_cloud:
    cmp #$C4
    bcc @do_burn
    cmp #$C7
    bcc @skip
@do_burn:
    pha                     ; metatile ID for BarbaTownBurn6_Do
    lda #>(BarbaTownBurn6_Do-1)
    pha
    lda #<(BarbaTownBurn6_Do-1)
    pha
    lda #$06
    jmp $FFCC
@check_ground_below:
    lda $39
    clc
    adc #$10
    sta $39
    ldx #$10
    ldy #$1C
    jsr $EAE8
    ldy $02
    cpy #$C0
    bcs @skip
    cmp #$50
    bcc @skip
    cmp #$60
    bcs @skip
    bcc @do_burn

SignAttrGroupLoMask:
    .byte $0F, $0F, $0F, $0F, $F0, $F0, $F0, $F0, $00, $00 ; even sign_col (0..9)
    .byte $03, $03, $3C, $3C, $3C, $3C, $C0, $C0, $C0, $C0 ; odd sign_col (0..9)
SignAttrGroupHiMask:
    .byte $00, $00, $00, $00, $00, $00, $00, $00, $03, $03 ; even sign_col (0..9)
    .byte $00, $00, $00, $00, $00, $00, $03, $03, $03, $03 ; odd sign_col (0..9)
SignAttrType:
    .byte $00, $00, $00, $00, $00, $00, $00, $00, $01, $01 ; even: 0=Full, 1=LeftSign
    .byte $02, $02, $00, $00, $00, $00, $00, $00, $00, $00 ; odd:  2=RightSign, 0=Full
RugAttrGroupLoMask:
    .byte $0C, $0C, $F0, $F0, $F0, $F0 ; even sign_col (c=2..7)
    .byte $3C, $3C, $3C, $3C, $C0, $C0 ; odd sign_col (c=2..7)
RugAttrKind:
    .byte $00, $00, $01, $01, $01, $01 ; even: 0=left($FF), 1=right(LeftSign)
    .byte $02, $02, $02, $02, $03, $03 ; odd:  2=left(RightSign), 3=right($FF)

ArcadeName00:
    WaldoLine "THERE'S BARBA!", $FD
    WaldoLine "INSERT COIN!", $FF
ArcadeName01:
    WaldoLine "FRIDAY THE ", $FD
    WaldoLine "   13TH", $FD
    WaldoLine "CAMP BARBA", $FD
    WaldoLine "INSERT COIN!", $FF
ArcadeName02:
    WaldoLine "BARBA'S BEEF", $FD
    WaldoLine "INSERT COIN!", $FF
ArcadeName03:
    WaldoLine "BARBA KONG", $FD
    WaldoLine "INSERT COIN!", $FF
ArcadeName04:
    WaldoLine "SUPER BARBA", $FD
    WaldoLine "   BROS.", $FD
    WaldoLine "INSERT COIN!", $FF
ArcadeName05:
    WaldoLine "BARBA'S HUNT", $FD
    WaldoLine "INSERT COIN!", $FF
ArcadeName07:
    WaldoLine "MEGA BARBA 2", $FD
    WaldoLine "INSERT COIN!", $FF
ArcadeName08:
    WaldoLine "WHEEL OF", $FD
    WaldoLine "   BARBA", $FD
    WaldoLine "INSERT COIN!", $FF
ArcadeName09:
    WaldoLine "LEGEND OF", $FD
    WaldoLine "   BARBA", $FD
    WaldoLine "INSERT COIN!", $FF
ArcadeName10:
    WaldoLine "BARBA'S", $FD
    WaldoLine "PUNCH OUT!!", $FD
    WaldoLine "INSERT COIN!", $FF
ArcadeNameDefault:
    WaldoLine "SOMETHING'S", $FD
    WaldoLine "NOT RIGHT...", $FF

OutOfOrderText:
    WaldoLine "OUT OF ORDER!", $FF

WinReturnText01:
    WaldoLine "THERE'S BARBA!", $FD
    WaldoLine "CLEARED! GOT", $FD
    WaldoLine "DECOY SPELL", $FD
    WaldoLine "AND A HAT!", $FF
WinReturnText02:
    WaldoLine "FRIDAY 13TH", $FD
    WaldoLine "CLEARED! GOT", $FD
    WaldoLine "AXE SPELL AND", $FD
    WaldoLine "MASK!", $FF
WinReturnText03:
    WaldoLine "BARBA'S BEEF", $FD
    WaldoLine "CLEARED! GOT", $FD
    WaldoLine "DOUBLE SPELL!", $FF
WinReturnText04:
    WaldoLine "BARBA KONG", $FD
    WaldoLine "CLEARED! GOT", $FD
    WaldoLine "BARREL SPELL!", $FF
WinReturnText05:
    WaldoLine "SUPER BARBA", $FD
    WaldoLine "CLEARED! GOT", $FD
    WaldoLine "STAR SPELL!", $FF
WinReturnText06:
    WaldoLine "BARBA'S HUNT", $FD
    WaldoLine "CLEARED! GOT", $FD
    WaldoLine "LOCK SPELL!", $FF
WinReturnText07:
    WaldoLine "MEGA BARBA 2", $FD
    WaldoLine "CLEARED! GOT", $FD
    WaldoLine "BLADE AND", $FD
    WaldoLine "HELM!", $FF
WinReturnText08:
    WaldoLine "WHEEL OF BARBA", $FD
    WaldoLine "CLEARED! GOT", $FD
    WaldoLine "LUCKY SPELL!", $FF
WinReturnText09:
    WaldoLine "LEGEND OF", $FD
    WaldoLine "BARBA", $FD
    WaldoLine "CLEARED! GOT", $FD
    WaldoLine "CLOCK SPELL!", $FF
WinReturnText10:
    WaldoLine "BARBA'S", $FD
    WaldoLine "PUNCH OUT!!", $FD
    WaldoLine "CLEARED! GOT", $FD
    WaldoLine "HEAVY AND BELT", $FF

WinReturnTextLo:
    .byte <WinReturnText01, <WinReturnText02, <WinReturnText03, <WinReturnText04, <WinReturnText05
    .byte <WinReturnText06, <WinReturnText07, <WinReturnText08, <WinReturnText09, <WinReturnText10
WinReturnTextHi:
    .byte >WinReturnText01, >WinReturnText02, >WinReturnText03, >WinReturnText04, >WinReturnText05
    .byte >WinReturnText06, >WinReturnText07, >WinReturnText08, >WinReturnText09, >WinReturnText10

PortalTramp8:
    pla
    tax                     ; X = portal slot index (0..MAX_PORTAL_SLOTS-1)
    lda PortalTblWram,x
    sta $A001
    lda #$00
    sta $7FFF
    ; Seed guest WRAM $7FF0..$7FF7 from Zelda II's RNG ($051A..$0521) + frame counter ($12).
    ldy #$07
@seed_rng:
    lda $051A,y
    eor $12
    sta $7FF0,y
    dey
    bpl @seed_rng
    lda $7FF0
    bne @seed_nz
    lda $12
    ora #$A5
    sta $7FF0
@seed_nz:
    ldy #(PortalTrampEnd - PortalTramp - 1)
@copy_tramp:
    lda PortalTramp,y
    sta $0300,y
    dey
    bpl @copy_tramp
    lda PortalTbl5FF0,x
    sta $0300 + (PortalTramp_5FF0 - PortalTramp) + 1
    lda PortalTbl5FF1,x
    sta $0300 + (PortalTramp_5FF1 - PortalTramp) + 1
    lda PortalTbl5FF2,x
    sta $0300 + (PortalTramp_5FF2 - PortalTramp) + 1
    lda PortalTblR6,x
    sta $0300 + (PortalTramp_R6 - PortalTramp) + 1
    lda PortalTblBootLo,x
    sta $0300 + (PortalTramp_Boot - PortalTramp) + 1
    lda PortalTblBootHi,x
    sta $0300 + (PortalTramp_Boot - PortalTramp) + 2
    jmp $0300

PortalTramp:
    lda #$80
    sta $A001               ; unlock $5FF0-$5FF3
PortalTramp_5FF0:
    lda #$01
    sta $5FF0
PortalTramp_5FF1:
    lda #$10
    sta $5FF1
PortalTramp_5FF2:
    lda #$20
    sta $5FF2
    lda #$06
    sta $8000
PortalTramp_R6:
    lda #$00
    sta $8001
PortalTramp_Boot:
    jmp $E000
PortalTrampEnd:

.segment "PORTAL_BANK"

BarbaWaldoRestore8:
    lda #$00
    sta $2000
    sta $2001
    sta $4015
    sta $4011
    sta $E000
    lda #$40
    sta $4017

    lda #$A1
    sta $A001               ; WRAM bank 1 = Barba snapshot

    ; Restore PPU nametables ($2000-$23FF and $2400-$27FF) with Vertical mirroring
    lda #$00
    jsr $FF9D
    bit $2002
    lda #$20
    ldx #$68
    jsr RestNt1k8
    lda #$24
    ldx #$6C
    jsr RestNt1k8

    ; Restore PPU palettes
    bit $2002
    lda #$3F
    sta $2006
    lda #$00
    sta $2006
    ldx #$00
@rest_pal:
    lda $7000,x
    sta $2007
    inx
    cpx #$20
    bne @rest_pal

    ; Restore 2KB internal RAM ($6000-$67FF -> $0000-$07FF)
    ldx #$00
    stx $00
    stx $02
    lda #$61
    sta $01
    lda #$01
    sta $03
    ldx #$07
    ldy #$00
@rest_page:
    lda ($00),y
    sta ($02),y
    iny
    bne @rest_page
    inc $01
    inc $03
    dex
    bne @rest_page
    ldx #$00
@rest_zp:
    lda $6000,x
    sta $00,x
    inx
    bne @rest_zp

    ldx $7020
    txs

    lda #$A0
    sta $A001               ; WRAM bank 0 = Barba + lock $5FF0-$5FF3

    lda #$00
    jsr $FF9D               ; Vertical mirroring ($2000/$2400)
    lda $076E
    jsr $FFB1               ; Restore CHR banks
    lda $0707
    cmp #$01
    bne :+
    lda $056B
    bne :+
    lda $0561
    cmp #$1C
    bne :+
    ldx #$00
    stx $64D5
    stx $8000
    lda #128
    sta $8001
    inx
    stx $64D5
    stx $8000
    lda #130
    sta $8001
    sta LAVA_CHR_BANK
:

    lda #$00
    sta ACTIVE_GAME_ID
    sta $0400               ; Clear slash/breath frame
    sta $0524               ; Dialog routine counter = 0
    sta $0525               ; Dialog routine delay = 0
    lda #$FF
    sta ARCADE_SIGN_ROOM
    lda #$01
    sta PORTAL_DEBOUNCE
    lda #$03
    sta $80                 ; Barba standing pose
    lda #$05
    sta $048B               ; Safe slot (non-healer/non-wiseman)
    lda $F7
    and #$F7
    sta $F7
    lda $F5
    and #$F7
    sta $F5

@wait_up_rel:
    jsr PollUpKey8
    bne @wait_up_rel

    lda RA_LAST_WIN_GAME
    beq @silent_return
    cmp #11
    bcs @silent_return
    ; Milestone win return: victory chime + flash + context-aware unlock UX
    tay
    lda #$04
    sta $EC                 ; magic/unlock chime SFX
    lda #$20
    sta $074B               ; short celebration flash
.ifdef SAMPLED_ROAR
    lda $05EE
    ora #$40
    sta $05EE
.endif
    lda $0707
    beq @world0_win_return
    lda WinReturnTextLo - 1,y
    pha
    lda WinReturnTextHi - 1,y
    tay
    pla
    jsr CopyDlgBuf8
    lda #$01
    sta WALDO_RETURN_MSG
    lda #$02
    sta $074C               ; Dialog Type = Talking
    sta $DE                 ; Lock movement while celebration box is open
    jsr BarbaWipeIn8
    jmp @resume_z2

@world0_win_return:
    lda #$00
    sta WALDO_RETURN_MSG
    sta $074C
    sta $DE
    jsr BarbaWipeIn8
    jsr ShowNonTownWinBox8
    jmp @resume_z2

@silent_return:
    lda #$00
    sta WALDO_RETURN_MSG
    sta $074C
    sta $DE
    jsr BarbaWipeIn8

@resume_z2:
    bit $2002
@vwait:
    bit $2002
    bpl @vwait
    lda #$00
    sta ARCADE_AD_STEP
    lda $FF
    sta $2000
    cli
    lda #$06
    jmp $FFCC               ; Resume NmiVblankSetup6 in bank 6; it swaps to PRG0

RestNt1k8:
    sta $2006
    lda #$00
    sta $2006
    sta $00
    stx $01
    ldx #$04
    ldy #$00
@nt_write:
    lda ($00),y
    sta $2007
    iny
    bne @nt_write
    inc $01
    dex
    bne @nt_write
    rts

; Non-town (EH $07) celebration box: draws a framed 3-line win box onto visible NT using CHR 5
; font ($D0-$F4 + $CA/$CB/$CC), waits for A/B press, then restores NT from WRAM Bank 1 snapshot.
ShowNonTownWinBox8:
    lda $00
    pha
    lda $01
    pha
    lda $02
    pha
    bit $2002
@vb0:
    bit $2002
    bpl @vb0
    lda #$00
    sta $2001
    ; Calculate NT base row = $20/$24 (from $0746 & 1) + row 8 ($0100) + col off
    lda $0746
    and #$01
    asl a
    asl a
    ora #$21                ; row 8..15 lives in $21xx / $25xx
    sta $02
    ; Draw 7 rows x 18 cols starting at ($02:$07) with 1-tile space border on all 4 sides
    ldx #$00
@row_lp:
    bit $2002
    lda $02
    sta $2006
    lda NonTownRowLo,x
    sta $2006
    ldy #$00
    lda #$CA                ; box edge
    sta $2007
    iny
@col_lp:
    cpx #$00
    beq @top_bot
    cpx #$06
    beq @top_bot
    lda #$F4                ; blank interior tile
    jmp @char_out
@top_bot:
    lda #$CB                ; horizontal border
@char_out:
    sta $2007
    iny
    cpy #17
    bcc @col_lp
    lda #$CA
    sta $2007
    inx
    cpx #$07
    bcc @row_lp
    ; Overwrite text rows 2..4 cleanly via pointer (14 chars, 1-tile padding all around)
    ldx #$00
@msg_row:
    bit $2002
    lda $02
    sta $2006
    lda NonTownTextAddrLo,x
    sta $2006
    lda NonTownLinePtrLo,x
    sta $00
    lda NonTownLinePtrHi,x
    sta $01
    ldy #$00
@msg_ch:
    lda ($00),y
    sta $2007
    iny
    cpy #14
    bcc @msg_ch
    inx
    cpx #$03
    bcc @msg_row
    ; Reset scroll & turn rendering back on with clean (0,0) box scroll
    bit $2002
    lda #$00
    sta $2006
    sta $2006
    sta $2005
    sta $2005
    lda $0746
    and #$01
    sta $00
    lda $FF
    and #$7C
    ora $00
    sta $2000
    lda $FE
    sta $2001
    ; Wait 20 frames, then wait for A/B press + release
    ldx #20
@hold_vb:
    bit $2002
    bpl @hold_vb
    dex
    bne @hold_vb
@wait_ab:
    bit $2002
    bpl @wait_ab
    jsr @poll_ab
    beq @wait_ab
@wait_rel:
    bit $2002
    bpl @wait_rel
    jsr @poll_ab
    bne @wait_rel
    ; Restore pristine NT from WRAM Bank 1 ($6800-$6FFF)
    bit $2002
@vb_rest:
    bit $2002
    bpl @vb_rest
    lda #$00
    sta $2001
    lda #$A1
    sta $A001
    bit $2002
    lda #$20
    ldx #$68
    jsr RestNt1k8
    lda #$24
    ldx #$6C
    jsr RestNt1k8
    lda #$A0
    sta $A001
    lda $076E
    jsr $FFB1
    pla
    sta $02
    pla
    sta $01
    pla
    sta $00
    rts
@poll_ab:
    lda #$01
    sta $4016
    lsr a
    sta $4016
    lda $4016               ; A
    ora $4016               ; B (Wait: $4016 reads A then B)
    and #$01
    rts

NonTownRowLo:
    .byte $07, $27, $47, $67, $87, $A7, $C7
NonTownTextAddrLo:
    .byte $49, $69, $89
NonTownLinePtrLo:
    .byte <NonTownWinL1, <NonTownWinL2, <NonTownWinL3
NonTownLinePtrHi:
    .byte >NonTownWinL1, >NonTownWinL2, >NonTownWinL3
NonTownWinL1:
    .byte $EC,$EE,$E9,$DE,$EB,$F4,$DB,$DA,$EB,$DB,$DA,$F4,$F4,$F4  ; "SUPER BARBA   "
NonTownWinL2:
    .byte $DC,$E5,$DE,$DA,$EB,$DE,$DD,$F4,$F4,$F4,$E0,$E8,$ED,$F4  ; "CLEARED   GOT "
NonTownWinL3:
    .byte $ED,$E1,$DE,$F4,$EC,$ED,$DA,$EB,$F4,$EC,$E9,$DE,$E5,$E5  ; "THE STAR SPELL"

; Bottom-up wavy horizontal melt + wipe away (30 frames, 0.5s).
; Preserves $0000-$07FF and PPU VRAM so BarbaWaldoSaveAndLaunch8 can snapshot cleanly afterward.
BarbaMelt8:
    lda #$00
    sta MELT_DIR
    sta MELT_FRAME
    jmp BarbaMeltFrameLoop

; Top-down wavy horizontal wipe-in (30 frames, 0.5s) on return to Barba.
; Populates PPU OAM from $6500 before revealing the restored scene.
BarbaWipeIn8:
    lda #$01
    sta MELT_DIR
    lda #29
    sta MELT_FRAME
    bit $2002
@oam_vb:
    bit $2002
    bpl @oam_vb
    lda #$00
    sta $2003
    lda #$65
    sta $4014
BarbaMeltFrameLoop:
    lda #30
    sec
    sbc MELT_FRAME
    sta MELT_WIPE

    bit $2002
@vb_wait:
    bit $2002
    bpl @vb_wait

    lda $FF
    and #$7C
    sta $2000
    bit $2002
    lda #$00
    sta $2006
    sta $2006
    sta $2005
    sta $2005
    lda $FE
    sta $2001

    ldx #21
@pre_sl:
    ldy #21
@pre_in:
    dey
    bne @pre_in
    nop
    dex
    bne @pre_sl

    lda #$00
    sta MELT_BAND
@band_loop:
    lda MELT_BAND
    cmp MELT_WIPE
    bcc @band_vis
    lda #$00
    sta $2001
    lda #$3F
    sta $2006
    lda #$07
    sta $2006
    jmp @next_frame

@band_vis:
    clc
    adc MELT_FRAME
    and #$0F
    tax
    lda @melt_wave,x
    ldx MELT_FRAME
    cpx #8
    bcc @scale_half
    cpx #16
    bcc @scale_done
    cpx #24
    bcc @scale_2x
    asl a
@scale_2x:
    asl a
    jmp @scale_done
@scale_half:
    cmp #$80
    ror a
@scale_done:
    tax                     ; X = signed shear
    lda $FF
    and #$7C
    sta MELT_NT
    lda MELT_BAND
    cmp #$04
    bcc @hud_band
    lda $0746
    and #$01
    ora MELT_NT
    sta MELT_NT
    lda $FD
    jmp @add_shear
@hud_band:
    lda #$00
@add_shear:
    sta MELT_BASE
    txa                     ; A = signed shear
    bmi @neg_shear
    clc
    adc MELT_BASE
    bcc @write_scroll
    tax
    lda MELT_NT
    eor #$01
    sta MELT_NT
    txa
    jmp @write_scroll
@neg_shear:
    clc
    adc MELT_BASE
    bcs @write_scroll
    tax
    lda MELT_NT
    eor #$01
    sta MELT_NT
    txa
@write_scroll:
    ldx MELT_NT
    stx $2000
    sta $2005
    lda #$00
    sta $2005

    ldy #158
@band_wait:
    dey
    bne @band_wait

    inc MELT_BAND
    lda MELT_BAND
    cmp #30
    bcs @next_frame
    jmp @band_loop

@next_frame:
    lda MELT_DIR
    bne @rev_next
    inc MELT_FRAME
    lda MELT_FRAME
    cmp #30
    bcs @melt_done
    jmp BarbaMeltFrameLoop
@rev_next:
    dec MELT_FRAME
    bmi @melt_done
    jmp BarbaMeltFrameLoop
@melt_done:
    rts

@melt_wave:
    .byte $00, $02, $04, $05, $06, $05, $04, $02
    .byte $00, $FE, $FC, $FB, $FA, $FB, $FC, $FE

.segment "BANK3_SIGN"
.export WaldoDialogCheck
WaldoDialogCheck:
    lda WALDO_RETURN_MSG
    beq @check_enter
    lda #$00
    sta WALDO_RETURN_MSG
    lda #<ARCADE_DLG_BUF
    ldy #>ARCADE_DLG_BUF
    jmp TownSetNpcDialog
@check_enter:
    lda WALDO_ENTER_MSG
    beq @check_arcade
    lda #<ARCADE_DLG_BUF
    ldy #>ARCADE_DLG_BUF
    jmp TownSetNpcDialog
@check_arcade:
    lda $0707
    cmp #$01
    bne @native
    lda $0561
    cmp #$1C
    bne @native
    lda #<ARCADE_DLG_BUF
    ldy #>ARCADE_DLG_BUF
    jmp TownSetNpcDialog
@native:
    lda #$00
    sta $05
    sta $048C
    jmp $B487

.segment "PORTAL_BANK"
BarbaArcadeEnemies:
    .byte BarbaArcadeEnemiesEnd - BarbaArcadeEnemies
    .byte $75, $1E            ; Page 0, X=$50, Red Young Lad - Walking
    .byte $77, $40 | $1C      ; Page 1, X=$70, Blue Lady - Walking
    .byte $75, $80 | $19      ; Page 2, X=$50, Blue Lumberjack - Walking
    .byte $79, $80 | $1B      ; Page 2, X=$90, Red Old Woman - Walking
BarbaArcadeEnemiesEnd:

ArcadeNpcTick8:
    lda $0707
    cmp #$01
    bne @done
    lda $056B
    bne @done
    lda $0561
    cmp #$1C
    beq @in_arcade
    ; Outside room $1C in Rauru: stage BarbaArcadeEnemies in $73E0
    ; so room $1C enemy pointer ($85D9 -> $73E0) is ready before room entry.
    ldy #BarbaArcadeEnemiesEnd - BarbaArcadeEnemies - 1
@copy_enemies:
    lda BarbaArcadeEnemies,y
    sta $73E0,y
    dey
    bpl @copy_enemies
    rts
@in_arcade:
    lda $074C
    bne @done
    ldx #$05
@slot_loop:
    lda $B6,x
    cmp #$01
    bne @next_slot
    lda $AF,x
    ora $05C3,x
    bne @next_slot
    lda $A1,x
    cmp #$19
    bcc @next_slot
    cmp #$21
    bcs @next_slot
    ; Ensure non-zero X velocity.
    lda $71,x
    bne @check_bounds
    lda #$0C
    sta $71,x
    lda #$01
    sta $60,x
@check_bounds:
    ; Pace between X=$30 and X=$C8 on the patron's page.
    lda $4E,x
    cmp #$30
    bcs @check_right
    lda $71,x
    bpl @check_talk
    eor #$FF
    clc
    adc #$01
    sta $71,x
    lda #$01
    sta $60,x
    bne @check_talk
@check_right:
    cmp #$C8
    bcc @check_talk
    lda $71,x
    bmi @check_talk
    eor #$FF
    clc
    adc #$01
    sta $71,x
    lda #$02
    sta $60,x
@check_talk:
@next_slot:
    dex
    bpl @slot_loop
@done:
    rts

ArcadeStageDlg8:
    lda $0707
    cmp #$01
    bne @dlg_done
    lda $056B
    bne @dlg_done
    lda $0561
    cmp #$1C
    bne @dlg_done
    lda $074C
    ora WALDO_ENTER_MSG
    bne @dlg_done
    ldx #$05
@dlg_slot_loop:
    lda $B6,x
    cmp #$01
    bne @dlg_next_slot
    lda $AF,x
    ora $05C3,x
    bne @dlg_next_slot
    lda $A1,x
    cmp #$19
    bcc @dlg_next_slot
    cmp #$21
    bcs @dlg_next_slot
    lda $4E,x
    sec
    sbc $4D
    sta $00
    lda $3C,x
    sbc $3B
    sta $01
    lda $00
    clc
    adc #$20
    sta $00
    lda $01
    adc #$00
    bne @dlg_next_slot
    lda $00
    cmp #$40
    bcc @stage_dlg
@dlg_next_slot:
    dex
    bpl @dlg_slot_loop
@dlg_done:
    rts

@stage_dlg:
    lda $A1,x
    cmp #$1E
    bne @not_p0
    lda #<ArcadeDlg0
    ldy #>ArcadeDlg0
    jmp @copy_dlg
@not_p0:
    cmp #$1C
    bne @not_p1
    lda #<ArcadeDlg1
    ldy #>ArcadeDlg1
    jmp @copy_dlg
@not_p1:
    cmp #$19
    bne @not_p2
    lda #<ArcadeDlg2
    ldy #>ArcadeDlg2
    jmp @copy_dlg
@not_p2:
    cmp #$1B
    bne @dlg_done
    lda #<ArcadeDlg3
    ldy #>ArcadeDlg3
@copy_dlg:
    jmp CopyDlgBuf8

ArcadeDlg0:
    WaldoLine "I LOVE THIS", $FD
    WaldoLine "ARCADE! BEST", $FD
    WaldoLine "SPOT IN RAURU!", $FF
ArcadeDlg1:
    WaldoLine "ONE MORE GAME", $FD
    WaldoLine "AND I'LL BEAT", $FD
    WaldoLine "BARBA'S SCORE!", $FF
ArcadeDlg2:
    WaldoLine "SO MANY GREAT", $FD
    WaldoLine "CABINETS HERE!", $FD
    WaldoLine "I'M HOOKED!", $FF
ArcadeDlg3:
    WaldoLine "I SPENT ALL", $FD
    WaldoLine "MY RUPEES", $FD
    WaldoLine "PLAYING HERE!", $FF

.segment "BANK3_PAD"
.export MiniArcadeArea, BaguCabinArea
MiniArcadeArea:
    .byte @end - MiniArcadeArea, $00, $18, $30
    .byte $F0, $00, $F1, $3E, $50, $8E, $86, $00, $F6, $01
@end:

BaguCabinArea:
    .byte @end - BaguCabinArea, $00, $A0, $09
    .byte $F0, $1F, $64, $29, $80, $99, $83, $01, $84, $00
@end:

.segment "TOWN"
.export BarbaArcadeArea
; 4-page interior hall (Rauru room $1C) housing 5 spaced arcade booths across pages 0..3.
BarbaArcadeArea:
    .byte @end - BarbaArcadeArea, $60, $18, $30
    ; Page 0: left exit to Rauru ($F0 $00), ceiling ($F1 $3E -> x=1), brick wall ($52 $8C -> x=3, col 6), booth 0 ($83 -> x=6, col 12)
    .byte $F0, $00, $F1, $3E, $52, $8C, $83, $00
    ; Page 1: jump page 1 ($E1 $00), ceiling ($F0 $3F), wall ($50 $8F), booths 1..2 ($10, $C0)
    .byte $E1, $00, $F0, $3F, $50, $8F, $81, $00, $8B, $00
    ; Page 2: jump page 2 ($E2 $00), ceiling ($F0 $3F), wall ($50 $8F), booth 3 ($70)
    .byte $E2, $00, $F0, $3F, $50, $8F, $87, $00
    ; Page 3: jump page 3 ($E3 $00), ceiling ($F0 $3F), wall ($50 $8F), booth 4 ($20), right wall ($D0)
    .byte $E3, $00, $F0, $3F, $50, $8F, $82, $00, $FB, $03
@end:
