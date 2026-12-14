; Original Barba Edition routines. CPU addresses refer to the guarded source ROM.
.setcpu "6502"
.ifndef LINK_MODE
.export BarbaOverworld, BarbaOverworldA, BarbaDisplay, BarbaUpdate, BarbaInferno, ThunderHit
.export OwTerrainPal0
.export LavaSurface, LavaLinkPlayerUpdate
.endif
.include "macros.inc"
.include "wram_layout.inc"
.include "chr_banks.inc"
.ifdef LINK_MODE
.export LinkUpdate0, LinkPlayerUpdate, LinkGemEnd, DmcPadRetry0, NmiEnable0
.else
.export EnemyFireGateway, ShieldFireGateway, ShieldReboundGateway, LagNmiInBank6, DmcPadRetry0, NmiEnable0
.endif
.export LagNmiInBank6

ROAR_TIMER = $05F0 ; cleared by the original $0500..$05FF reset loop; no original references
.ifdef SAMPLED_ROAR
ROAR_REQUEST = $05EE ; 7 playing, 6 full pending, 5 injury tail, 4 victory drain/done, 3 raised head, 2 hurt, 1 item, 0 shaft playback or Game Over delay
ITEM_HOLD = $64D4 ; 1 holding through pickup fanfare, $80 holding through roar
ROAR_COOLDOWN = $05EF ; start timer; drives injury pitch tail, attacks never roar
.endif
LAVA_CONTACT = $05EB ; 4-frame grace timer while supported by palace lava
INFERNO_TIMER = $6470 ; multi-wave Inferno firestorm countdown
OW_FIRE_TIMER = $6471 ; overworld flame breath sprite timer
OW_FIRE_DIR = $6472 ; overworld flame facing direction ($0562)
INFERNO_AIM = $6473 ; nonzero during Inferno wave emission (dir | volley flags)
LAIR_CONTROL_LOCK = 2 ; $0728 during the entrance, then 1 until the boss key
LAIR_SHAKE_X = $64FA   ; signed display scroll offset during the Lava Link entrance roar
SCROLL_RECENTER = $6475 ; nonzero while $0728 locked or awaiting screen-X return to $70..$71

.ifndef LINK_MODE
.segment "BANK0_SPELL2"

; Replaces the overworld renderer's LDX #$0E / LDY #$00 pair.
; Two even-numbered 8x16 tiles use the dedicated sprite pattern bank.
BarbaOverworld:
    lda #>(BarbaOverworld2 - 1)
    pha
    lda #<(BarbaOverworld2 - 1)
    pha
    jmp Bank2Hop0
.endif

.segment "BANK0"
NmiEnable0:
    ldy $6756               ; IRQ_GEN
    lda $FF
    ora #$80
    sta $FF
    sta $2000
    cpy $6756
    bne NmiEnable0
    rts

.ifndef LINK_MODE
.segment "BANK2_SMOKE"
BarbaOverworld2:
    lda $0562
    jsr OwDirIdx2
    lda OverworldBase,x
    pha
    lda $07A9
    beq @walking
    lda $12
    bne @animate
@walking:
    lda $7D
@animate:
    and #$08
    lsr
    sta $00
    pla
    clc
    adc $00
    sta $0201
    adc #$02
    sta $0205
    ldy #$00
    sty $0202
    sty $0206
    lda OW_FIRE_TIMER
    beq OwOverworldDone2
    dec OW_FIRE_TIMER
    bne :+
    lda #$F8
    sta $02FC
OwOverworldDone2:
    ldx #$0E
    jmp $FFC5
:
    jmp OwDrawFlame2

.segment "BANK2_CAVE"
OwDrawFlame2:
    lda OW_FIRE_DIR
    jsr OwDirIdx2
    lda OwFlameY,x
    sta $02FC
    lda OwFlameX,x
    sta $02FF
    lda OW_FIRE_TIMER
    and #$04
    lsr
    ora #$60
    sta $02FD
    sty $02FE           ; overworld Sprite Palette 0 ($16/$27/$30 fiery red/orange/white)
    jmp OwOverworldDone2
OwDirIdx2:
    ldx #$FF
:
    inx
    lsr
    bne :-
    rts
OverworldBase:
    .byte 0, 8, 16, 24
OwFlameX:
    .byte $94, $74, $84, $84
OwFlameY:
    .byte $6D, $6D, $7D, $5D

.segment "BANK0"

; Replaces LDA $87E3,X in bank 0's overworld attribute builders.
; West Hyrule ($0706=0) renders terrain $0A (Saria's foul river) with
; green palette 0 instead of East Hyrule's lava palette 1.
OwTerrainPal0:
    lda $87E3,x
    cpx #$0A
    bne @done
    ldx $0706
    bne @done
    txa                 ; A = 0 (green palette 0)
@done:
    rts

; Overworld B-button handler at $8518 (entered after $8512 verifies $F5 & $40 != 0):
; - B button: Dragon fire on Forest ($06), Town ($00), Palace ($02), or when no Flute ($0789==0);
;             otherwise plays Flute ($851D) on Spider/open ground when Flute is owned.
BarbaOverworldA:
BarbaOverworldB:
    jmp BarbaOverworldB_OW
BurnFireFx0:
    lda #$18
    sta OW_FIRE_TIMER
    lda $0562
    sta OW_FIRE_DIR
    lda $ED
    ora #$40            ; Barba fireball/roar SFX
    sta $ED
    rts
.segment "BANK0_TAIL"
BarbaBurnTile0:
    lda #>(BarbaBurnTile12 - 1)
    pha
    lda #<(BarbaBurnTile12 - 1)
    pha
    lda #$0C
    jmp $FFCC
.segment "BANK0"
BurnAfterE024_0:
    lda $75             ; facing map Y (set by $84BF overworld2)
    sta $01
    lda $76             ; facing map X
    jsr $8A0D           ; resolve ($0E),y, $00, $03, $04 for facing tile ($76, $75)
    beq @kasuto_done    ; $DFD2 just revealed Hidden Kasuto ($00) -- keep Town
    jmp BarbaBurnTile0
@kasuto_done:
    rts

.segment "BANK0_OW"
BarbaOverworldB_OW:
    lda $0563
    beq @fire_react     ; Town ($00)
    cmp #$06            ; Forest
    beq @fire_burn
    cmp #$02            ; Palace
    beq @fire_react
    cmp #$0B            ; Mountain
    bne @not_mtn
    lda $07A0           ; NG+ active?
    bne @fire_burn
@not_mtn:
    lda $0789           ; Have Flute?
    beq @fire_fx_only
    jmp $851D           ; play Flute
@fire_fx_only:
    jmp BurnFireFx0
@fire_react:
    lda #$04            ; magic/rumble reaction SFX
    sta $EC
    jmp BurnFireFx0
@fire_burn:
    jsr BurnFireFx0
    jsr $E024           ; queue PPU macro ($6C plains) & set $00/$01/$7D=0
    jsr $DFD2           ; vanilla check (reveals Hidden Kasuto if Region 2, $3E, $33)
    jmp BurnAfterE024_0

.segment "BANK0_OW"
.else
.segment "BANK0_OW"
.endif
.export ContinueSaveMacro0
ContinueSaveMacro0:
.include "continue-save-macro.inc"

.segment "BANK0"
.ifdef LINK_MODE
LinkPlayerUpdate:
.ifdef SOULS_BOSS_METER
    lda VANQ_STATE
    bne @lock
.endif
    jmp $903A
@lock:
    lda #$00
    sta $14
    rts

DmcPadRetry0:
    lda $F5
    sta $00
    jsr $D367
    lda $F5
    cmp $00
    bne DmcPadRetry0
    rts

LinkUpdate0:
    jsr $9847           ; vanilla Check_for_Fire_Spell + full-HP sword beam
Phase1FxHop0:
    lda $12
    and #$01
    bne @fx_skip
    lda #>(Phase1FxTick10 - 1)
    pha
    lda #<(Phase1FxTick10 - 1)
    pha
    lda #$0A
    jmp $FFCC
@fx_skip:
    rts

LinkGemEnd:
    txa
    pha
    lda #>(@after_split - 1)
    pha
    lda #<(@after_split - 1)
    pha
    lda #>(RecordPalaceSplit12 - 1)
    pha
    lda #<(RecordPalaceSplit12 - 1)
    pha
    lda #$0C
    jmp $FFCC
@after_split:
    pla
    tax
    ldy #$00
    jmp $9B4C

PalaceContinueCheck0:
    lda #>(PalaceContinueCheck12 - 1)
    pha
    lda #<(PalaceContinueCheck12 - 1)
    pha
    lda #$0C
    jmp $FFCC
PalaceContinueDone0:
    rts

.else
BarbaInferno:
.ifdef SAMPLED_ROAR
    lda ROAR_REQUEST
    ora #$40
    sta ROAR_REQUEST
.endif
    lda #$31
    sta INFERNO_TIMER
    lda #$30
    sta ROAR_TIMER
    jmp $91E6 ; original Thunder effect, including Thunderbird interaction

; $D4F3: suspend player physics while the entrance runs or the Vanquished banner
; is active. The rest of the frame still updates bosses, camera shake and rendering.
LavaLinkPlayerUpdate:
.ifdef SOULS_BOSS_METER
    lda VANQ_STATE
    bne @lock
.endif
    lda $0728
    cmp #LAIR_CONTROL_LOCK
    bne @native
    jsr LavaLinkRoom
    bne @native
@lock:
    lda #0
    sta $14             ; no player delta for the side-view scroll update
    rts
@native:
    jmp $903A

; Other bosses also use nonzero values in the native scroll lock.
LavaLinkRoom:
    lda SD_ACTIVE
    cmp #$02
    bne :+
    lda BR_STAGE
    cmp #$06
    rts
:   lda $056B
    cmp #6
    bne @done
    lda $0561
    cmp #$3A
@done:
    rts

DmcPadRetry0:
    lda $F5
    sta $00
    jsr $D367
    lda $F5
    cmp $00
    bne DmcPadRetry0
    rts

; Hooked at $922A (JSR $E726 inside Thunder_Spell $91E6).
; Thunderbird ($22, the only enemy where $9228 sets Y = 1) needs its bank-5
; boss-death state ($6E3F = $FF, $B6,x = 1, $0504,x = $FF, $040E,x = $7F from $A3E1)
; when killed by Thunder, instead of generic death ($B6,x = 2) before $A359 runs.
ThunderHit:
    cpy #$01
    bne @normal
    bit $6E3F
    bmi @done
    jsr $E726
    lda #$01
    cmp $B6,x
    beq @done
    sta $B6,x
    lda #$FF
    sta $6E3F
    sta $0504,x
    lsr
    sta $040E,x
@done:
    rts
@normal:
    jmp $E726

; Update mouth-anchored breath and diagonal full-life volleys (breath.inc).
; The short roar borrows only noise,
; leaving both pulse melodies and triangle intact. Last frame mutes the noise
; override; the game's audio driver resumes control on the following frame.
BarbaUpdate:
    jsr BarbaProjectiles
    jsr BarbaShouts
    jsr Phase1FxHop0
    lda LAVA_CONTACT
    beq @roar
    dec LAVA_CONTACT
    lda $0479
    beq @roar
    lda $057D
    bpl @roar
    cmp #$FB
    bcc @roar
    lda #$FA
    sta $057D
    lsr LAVA_CONTACT
@roar:
.ifdef SAMPLED_ROAR
    lda #$00
    sta ROAR_TIMER
    rts

Phase1FxHop0:
    lda $12
    and #$01
    bne @fx_skip
    lda #>(Phase1FxTick10 - 1)
    pha
    lda #<(Phase1FxTick10 - 1)
    pha
    lda #$0A
    jmp $FFCC
@fx_skip:
    rts

PalaceContinueCheck0:
    lda #>(PalaceContinueCheck12 - 1)
    pha
    lda #<(PalaceContinueCheck12 - 1)
    pha
    lda #$0C
    jmp $FFCC
PalaceContinueDone0:
    rts

; Fixed-bank player injury hook preserves the native recoil argument.
BarbaHurtRoar:
    lda ROAR_REQUEST
    ora #$04
    sta ROAR_REQUEST
    lda #$01
    sta $00
    rts

.else
    lda ROAR_TIMER
    beq @done
    dec ROAR_TIMER
    lda ROAR_TIMER
    lsr
    lsr
    tax
    lda RoarVolume,x
    sta $400C
    lda RoarPitch,x
    sta $400E
    lda #$08
    sta $400F
@done:
    rts
RoarVolume:
    .byte $30,$32,$34,$35,$36,$38,$39,$3A,$3C,$3D,$3F,$3B
RoarPitch:
    .byte $0F,$0F,$0E,$0F,$0D,$0F,$0E,$0C,$0F,$0D,$0B,$0E
.endif

.include "breath.inc"
.include "extra_fire.inc"
.include "shield_rebound.inc"
.include "tall_player.inc"
.endif
.include "stomp.inc"
.ifndef LINK_MODE
.include "blocks.inc"
.include "shouts.inc"
.endif
.include "town.inc"
.ifndef LINK_MODE
.include "sign.inc"
.include "ow_burn.inc"
.endif
.include "gooma_fix.inc"
.include "town_smoke.inc"
.ifndef LINK_MODE
.include "title_lava.inc"
.endif
.include "ow_foliage.inc"
.ifndef LINK_MODE
.include "scales.inc"
.endif
.include "splat.inc"
.include "farcall.inc"
.include "room_guard.inc"
.ifndef LINK_MODE
.include "ra_telemetry.inc"
.endif
.include "scanline_irq.inc"
.include "cave_light.inc"
.ifndef LINK_MODE
.include "death_display.inc"
.include "ending_fire.inc"
.include "palace_roar.inc"
.endif
.include "boss_meter.inc"
.ifdef SOULS_BOSS_METER
.include "souls_boss_bar.inc"
.include "vanquished.inc"
.endif
.include "ow_sparkle.inc"
.include "arcade_spells.inc"
.ifdef SAMPLED_ROAR
.include "sampled_roar.inc"
.endif

.export PauseGate2
.segment "BANK2_SMOKE"
; Called from $9D96: returns to $9DA7 (open pause) or caller RTS (blocked).
PauseGate2:
.ifdef SAMPLED_ROAR
    lda ITEM_HOLD
    bne @blocked
.endif
.ifdef SOULS_BOSS_METER
    lda VANQ_STATE
    bne @blocked
.endif
    lda $F7
    eor $0744
    and $F7
    and #$10
    beq @blocked
    lda #>($9DA7 - 1)
    pha
    lda #<($9DA7 - 1)
    pha
@blocked:
    jmp $FFC5

.ifndef LINK_MODE
.segment "LAVA"
; Side-view encounters ($0707=0) and palaces ($0707>=3) use this surface path.
; Town groups ($0707=1,2) retain the original death state. Below-collision lets
; normal landing/jump code snap to the surface, preventing a fall below the level.
LavaSurface:
    jsr FarCall0
    .word LavaSurfaceBody
    bcc LavaRts
    jmp $E12B
LavaRts:
    rts

ShieldReboundGateway:
    jsr FarCall0
    .word ShieldReboundImpact
    bcc LavaRts
    pla
    pla
    jmp $E6F3

SwapToBank6:
    lda #$06
    jmp $FFCC

.segment "GATEWAY"
; Run native slot 0/1 collision in Bank 7 (0 bank switches); only swap to Bank 0
; for ExtraCollision when the enemy is active/hittable and EXTRA_LIVE != 0.
EnemyFireGateway:
    lda $B6,x
    cmp #$01
    bne @done
    lda $040E,x
    bne @done
    jsr $E496
    lda EXTRA_LIVE
    beq @done
    jsr $FFC5
    jsr BarbaEnemyFireOnly
    jmp $FFC9
@done:
    rts
ShieldFireGatewaySlow:
    jsr $FFC5
    jsr BarbaShieldFire
    jmp $FFC9
.else
.segment "LAVA"
SwapToBank6:
    lda #$06
    jmp $FFCC
.endif

.segment "LAG_RET"
LagNmiReturn:
    pla
    sta $64D5
    sta $8000
    rts

.ifndef LINK_MODE
.segment "TERRAIN"
; All four corner tiles are collected before swapping. The area's native
; predicate only changes A/Y, allowing one bank round-trip for the whole head.
TerrainBatch:
    jsr $FFC9
    ldx #$03
@corner:
    lda $04,x
    jsr $850C
    bcs NativeReturn0
    dex
    bpl @corner
NativeReturn0:
    php
    jsr $FFC5
    plp
    rts
ShieldFireGateway:
    lda EXTRA_LIVE
    beq @native
    jsr ShieldFireGatewaySlow
@native:
    jmp $E5BA
.endif

.segment "PALACE_SHAKE"
; Lag-frame NMI: run audio in bank 6, then restore the interrupted PRG bank
; (saved on stack from CUR_PRG_BANK) and the interrupted MMC3 bank-select
; register ($64D5 -> $8000).
LagNmiInBank6:
.ifdef SOULS_BOSS_METER
    jsr LagSoulsBg6
.else
    jsr SplatSoundDriver6
.endif
    pla
    tax                 ; interrupted CUR_PRG_BANK
    pla
    tay                 ; interrupted $64D5
    lda #>($C070-1)
    pha
    lda #<($C070-1)
    pha
    tya
    pha
    lda #>(LagNmiReturn-1)
    pha
    lda #<(LagNmiReturn-1)
    pha
    txa
    jmp $FFCC

.export SaveQuitTrampoline7, SaveQuitScreen12
.ifdef LINK_MODE
.segment "BANK7_EXT"
.else
.segment "BANK7_LIVES"
.endif
SaveQuitTrampoline7:
    lda #$0C
    jsr $FFCC
    jsr SaveQuitScreen12
    jmp $FFC5
StatBoss7:
    lda #$0D
    jsr $FFCC
    jmp SdBossDrop13

.segment "BANK12"
SaveQuitScreen12:
    jsr $D15C
    jsr $D385
    .word SaveFlash12
    .word $CF21
    .word $CF05
SaveFlashMacro12:
    .byte $23, $D3, $01, $00, $FF
SaveFlash12:
    lda $07B0
    beq @flash_done
    dec $07B0
    pha
    ldx #$04
@copy:
    lda SaveFlashMacro12,x
    sta $0302,x
    dex
    bpl @copy
    pla
    and #$04
    beq @ret
    lda #$FF
    sta $0305
@ret:
    rts
@flash_done:
    inc $0738
    rts

.export StatDeath7, StatBoss7, StatDarkBarba7, MaskPrep7, MaskDone7
.segment "BANK7_EXT"
; Input: A = IRQ_MASK[X] (even; $02 = restore $FE), X = current IRQ_STAGE.
; Arms MMC3 for stage X+1 BEFORE dot 260 (~dot 216-228) so multi-stage
; emphasis splits have zero 1-scanline drift, then jumps to $C199 ($C197 in
; vanilla boss-meter builds) for HBlank-aligned STA $2001.
MaskPrep7:
    pha                 ; (3)
    inx                 ; (2)
    cpx $64D7           ; (4) IRQ_COUNT
    bcs @no_next        ; (2 nt / 3 tk)
    lda $64D8,x         ; (4) IRQ_LINES[X+1]
    sta $C000           ; (4) latch
    sta $C001           ; (4) reload (completes ~dot 216, safely < 260)
    sta $E001           ; (4) enable (~dot 228)
    dex                 ; (2) restore X (0..2 -> N=0)
    bpl @fin            ; (3) always taken
@no_next:
    dex                 ; (2)
    lda #$07            ; (2) 16-cycle delay matching @has_next
:   lsr                 ; (2*3)
    bne :-              ; (3*2+2)
@fin:
    pla                 ; (4)
    cmp #$02            ; (2) $02 sentinel -> restore $FE ($1E)
    bne @emit           ; (3 / 2)
    lda $FE             ; (3)
@emit:
.ifdef SOULS_BOSS_METER
    jmp $C199           ; STA $2001 in HBlank (dot ~275-305)
.else
    jmp $C197
.endif

MaskDone7:
    inc $64D6           ; IRQ_STAGE++ (next stage already armed by MaskPrep7)
.ifdef SOULS_BOSS_METER
    jmp $C1AB
.else
    jmp $C1AD
.endif
StatDeath7:
    inc STAT_DEATHS
    bne :+
    inc STAT_DEATHS+1
:   dec $0700
    rts
StatDarkBarba7:
    inc STAT_BOSSES
    bne :+
    inc STAT_BOSSES+1
:   lda SD_ACTIVE
    lsr
    beq :+
    lda #$0E
    jsr $FFCC
    jmp BrVictory14
:   jmp $9BBA

.export SideViewPalHook7, UnblankBarbaPal7, FileSelectPalHook7
SideViewPalHook7:
    inc $073D
    lda #$00
    .byte $2C
UnblankBarbaPal7:
    lda #$01
    .byte $2C
FileSelectPalHook7:
    lda #$02
    pha
    lda #$0C
    jsr $FFCC
    jmp PalDispatch12

.ifndef LINK_MODE
.include "dark_barba.inc"
.include "geldarm.inc"
.else
.ifdef SOULS_BOSS_METER
.segment "BANK5"
.export DarkBarbaPreTriforce5
DarkBarbaPreTriforce5:
    lda #>(DarkBarbaPreTriforce2 - 1)
    pha
    lda #<(DarkBarbaPreTriforce2 - 1)
    pha
    lda #$02
    jmp $FFCC

.segment "BANK2_SMOKE"
DarkBarbaPreTriforce2:
    lda OPT_FLAGS
    and #$08
    beq @native
    lda VANQ_STATE
    bmi @release
    bne @hold
    lda $0512
    cmp #$02
    bne @native
    lda #$01
    sta VANQ_STATE
    lda #$00
    sta VANQ_TIMER
    lda #$07
    sta VANQ_BOSS
@hold:
    lda #$05
    jmp $FFCC
@release:
    lda #$00
    sta VANQ_STATE
    lda #>($9B74 - 1)
    pha
    lda #<($9B74 - 1)
    pha
    lda #$05
    jmp $FFCC
@native:
    lda #>($9B98 - 1)
    pha
    lda #<($9B98 - 1)
    pha
    lda #$05
    jmp $FFCC
.endif
.endif
.include "options_menu.inc"
.include "secret_bar.inc"

.segment "BANK0"
.export SpellMenuDrawHop0, SpellMenuInputHop0
SpellMenuDrawHop0:
    lda SPELL_MENU_ACTIVE
    cmp #$04
    beq @opt_draw
    ldx #$04
    jmp CallBank2Spell0
@opt_draw:
    lda #>(OptDraw9 - 1)
    pha
    lda #<(OptDraw9 - 1)
    pha
    lda #OPT_CARD_BANK
    jmp $FFCC

SpellMenuInputHop0:
    lda SPELL_MENU_ACTIVE
    cmp #$04
    beq @opt_in
    cmp #$02
    bne @normal
    lda SPELL_GEAR_SEL
    bne @normal
    lda $0744
    eor #$FF
    and $F7
    and #$40                ; B edge in 2-col Spells menu -> open Options
    beq @normal
    lda #>(OptOpen9 - 1)
    pha
    lda #<(OptOpen9 - 1)
    pha
    bne @opt_bank
@opt_in:
    lda #>(@done - 1)
    pha
    lda #<(@done - 1)
    pha
    lda #>(OptInput9 - 1)
    pha
    lda #<(OptInput9 - 1)
    pha
@opt_bank:
    lda #OPT_CARD_BANK
    jmp $FFCC
@normal:
    ldx #$05
    jsr CallBank2Spell0
@done:
    lda $F7
    sta $0744
    rts

.ifdef WALDO_PORTAL
.include "waldo_portal.inc"
.include "player_card.inc"
.endif

.ifndef LINK_MODE
.include "encounter_trail.inc"
.endif
.include "particles.inc"
.include "palette_arbiter.inc"
.include "modal_restore.inc"
.include "save_ext.inc"
.include "superdungeon.inc"
.include "boss_rush.inc"
