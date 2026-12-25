; MMC3 Scanline IRQ engine & OAM shadow (Bank 6).
; Replaces Sprite-0 busy-wait + LateSplit with deterministic scanline IRQs:
;   1. Zero-jitter HUD split at scanline 30 (frees OAM slot 0 + ~1,600+ cycles).
;   2. Cloud parallax in overworld side-view encounters and palace entrances.
;   3. Surface shimmer over encounter water, palace lava, and title lava (R0 CHR swaps).
;   4. Bottom cinematic letterbox bar on Title roar, Dark Barba entrance, and Ending.

.export NmiVblankSetup6, CopyOamShadow6, CopySceneOam6, CopyAndFinishScene6, TitleEndNmi6, NmiRng6, RestoreNmiPrg6, NmiEndRestore6
.ifdef SOULS_BOSS_METER
.export LagSoulsBg6
.endif

; IRQ_STAGE..CLOUD_TILE ($64D6..$64FD) are defined in src/wram_layout.inc.

.segment "BANK6"

NmiVblankSetup6:
    ldy #$00
    ldx $0725
    beq @clear_buf
    iny
    dex
    beq @dec_macro
    iny
    lda #$00
    dex
    beq @dec_macro
    sta OW_FOL_SKIP
    bne @done_macro
@dec_macro:
    dec $0725
@clear_buf:
    ldx VblankMacroTbl6,y
    lda $0302,x
    sta OW_FOL_SKIP
    lda #$00
    sta $0301,x
    lda #$FF
    sta $0302,x
    lda $0725
@done_macro:
    sta $0725
.ifdef SOULS_BOSS_METER
    jsr RestoreSoulsBg6 ; restore $3F00 if boss bar darkened it
.endif
    lda CAVE_PAL_PEND
    and #$0F
    beq :+
    jsr CaveApplyPalHop6
:
    jsr IrqSetup6       ; arm MMC3 IRQ during VBlank (before sound driver!)
.ifdef WALDO_PORTAL
    jsr UpdateWaldoHatChr6
.endif
.ifndef LINK_MODE
    jsr DecoyChrApply6
    jsr RaTelemetryCheck6
.else
    jsr UpdateSceneryChr6
.endif
    jsr SetupEncounterScenery6
    tsx
    lda $0104,x         ; clear I flag in saved NMI status byte so IRQs stay
    and #$FB            ; enabled after NMI returns to the main loop (RTI)
    sta $0104,x
    cli                 ; enable scanline IRQs before sound driver so early splits (sl 6) never tear
    jsr DrunkSoundDriver6 ; native sound driver (Bank 6) + splat SFX + drunk pitch bend
.ifdef WALDO_PORTAL
    jsr BarbaWaldoPortal6
.endif
    lda OW_FOL_RUN
    beq :+
    jsr OwFoliageHop6
:
    jmp RestoreNmiPrg6

; IRQ_GEN, DECOY_R4_CUR, DECOY_R4_WANT ($6756..$6758) are defined in src/wram_layout.inc.

; Re-enable NMI ($FF/$2000 bit 7) in Bank 0 (NmiEnable0) so a nested NMI can
; never fire while Bank 6 or SwapPRG is active and RTI into Bank 0.
NmiEndRestore6:
    bit $2002
    bpl :+
    jsr VblankOverrun6
:
    lda $0736
    cmp #$01
    bne @prg0
    lda $076C
    bne @prg0
    lda $FF
    ora #$80
    sta $FF
    sta $2000
    lda #$05
    jmp $FFCC
@prg0:
    lda #>(NmiEnable0 - 1)
    pha
    lda #<(NmiEnable0 - 1)
    pha
    jmp $FFC5
RestoreNmiPrg6:
    lda $0736
    cmp #$01
    bne @prg0
    lda $076C
    bne @prg0
    lda #$05
    jmp $FFCC
@prg0:
    jmp $FFC5

.segment "BANK6_OAM"
VblankMacroTbl6:
    .byte $00, $61, $A2

.segment "BANK6"

; NMI RNG update in Bank 6, then copy OAM shadow and jump to SwapToPRG0 ($C1A3).
NmiRng6:
    inc $12
    lda $0726
    bne @no_hud_tmr
    lda $0736
    cmp #$0B
    beq @do_sr_tick
    cmp #$05
    bne @no_hud_tmr
@do_sr_tick:
    inc SPEEDRUN_FRAMES
    lda SPEEDRUN_FRAMES
    cmp #60
    bcs @hud_tmr_hop
    lda $0736
    cmp #$0B
    bne @no_hud_tmr
    lda OPT_FLAGS
    and #$02
    beq @chk_hud_erase
    lda HUD_TMR_DRAWN
    beq @chk_buf
    lda SPEEDRUN_FRAMES+1
    cmp HUD_TMR_LAST_SEC
    beq @no_hud_tmr
    bne @chk_buf
@chk_hud_erase:
    lda HUD_TMR_DRAWN
    beq @no_hud_tmr
@chk_buf:
    lda $0301
    ora $0725
    bne @no_hud_tmr
@hud_tmr_hop:
    jsr HudTimerHop6
@no_hud_tmr:
    lda SD_ACTIVE
    beq @no_sd_hud
    lda SD_HUD_DRAWN
    bne @no_sd_hud
    jsr SdHudHop6
@no_sd_hud:
    lda $051A
    eor $051B
    lsr
    lsr
    .repeat 9, i
    ror $051A + i
    .endrep
    bit $2002
    bpl :+
    jsr VblankOverrun6
:
    jsr CopyAndFinishScene6
    ; If game logic finished inside the next VBlank ($2002 bit 7 set), reading
    ; $2002 clears the VBlank flag so $C1B1's STA $2000 does not fire a
    ; truncated mid-VBlank NMI that overruns into active rendering and corrupts
    ; vertical scroll. Reset the HUD scroll and re-arm the MMC3 IRQ so the
    ; repeated frame stays split and jitter-free.
    bit $2002
    bpl @exit_nmi
    jsr VblankOverrun6
@exit_nmi:
.ifdef SOULS_BOSS_METER
    jmp $C1A5
.else
    jmp $C1A3
.endif

; Hop to BANK13 to draw "FL-X" at PPU $2055..$2058 once per room.
SdHudHop6:
    lda #>(SdHudDraw13 - 1)
    pha
    lda #<(SdHudDraw13 - 1)
    pha
    lda #$0D
    jmp $FFCC
.segment "LAUGH_DELAY"
VblankOverrun6:
    lda IRQ_COUNT
    beq @done
    lda #$00
    sta IRQ_STAGE
    jsr ArmStage0_6
    lda $0736
    cmp #$0B
    bne @done
.ifdef SOULS_BOSS_METER
    jmp RestoreSoulsOverrun6
.else
    jmp VblankHudReset6
.endif
@done:
    rts
.segment "BANK6"
; Copy $0200-$02FF -> $6500-$65FF, rebasing the 8x16 sprite tiles.
; Hide native blank cells ($F5) so they cannot fetch from $0000 between
; $1000 sprite fetches and give the MMC3 a second A12 clock on one scanline.
; Unrolled 8x for low per-frame NMI overhead (~8 iterations instead of 32).
CopyOamShadow6:
.ifdef SOULS_BOSS_METER
    lda $0736
    cmp #$0B
    bne CopyNormalOamShadow6
    lda SOULS_PHASE
    beq CopyNormalOamShadow6
    ldy SOULS_BOSS_IDX
    cpy #$07
    bcs CopyNormalOamShadow6
    lda BossFastMode6,y
    beq CopyNormalOamShadow6
    sta $02
    jmp CopyBossOamShadow6
BossFastMode6:
    .byte $01, $CF, $01, $DD, $01, $00, $01
.endif
CopyNormalOamShadow6:
    ldx #$00
@loop:
    .repeat 8, i
    lda $0200 + i*4,x
    sta $6500 + i*4,x
    cmp #$F0
    bcs :++
    lda $0201 + i*4,x
    cmp #$F5
    bne :+
    lda #$F8
    sta $6500 + i*4,x
    bne :++
:
    eor #$01
    sta $6501 + i*4,x
    lda $0202 + i*4,x
    sta $6502 + i*4,x
    lda $0203 + i*4,x
    sta $6503 + i*4,x
:
    .endrep
    txa
    clc
    adc #$20
    tax
    beq :+
    jmp @loop
:
.ifndef LINK_MODE
; Barba's third head column is native OAM $C4, behind every enemy and the
; trail, so it lost lines near tall enemies. In side-view play (except when a
; villager shout swaps $C4/$00 itself), move that column ahead of enemies into
; the first free slot among $00, $20, $24.
HeadColumnFirst6:
    lda $0736
    cmp #$0B
    bne HeadDone6
    bit $0100                   ; title has its own sprite table
    bvc HeadDone6
    lda SHOUT_WORD              ; villager shouts ($6465 >= 0) swap $C4/$00 themselves
    beq @promote
    lda $6465
    bpl HeadDone6
@promote:
    lda $65C4
    cmp #$F0
    bcs HeadDone6
    ldy #$00
    lda $6500
    cmp #$F0
    bcs @move_to_y
    ldy #$20
    lda $6520
    cmp #$F0
    bcs @move_to_y
    ldy #$24
    lda $6524
    cmp #$F0
    bcc HeadDone6
@move_to_y:
    jmp HeadMoveToY6
HeadDone6:
    lda #$FC
    sta HALO_OAM_START
    sta OAM_CURSOR
    jmp PrioritizeRoomOam6
.else
    lda #$FC
    sta HALO_OAM_START
    sta OAM_CURSOR
    rts
.endif

.ifndef LINK_MODE
; Dispatch to Bank 2 DrawSceneSprites2 (trail + downstab tail + town smoke in 1 hop),
; or fall back to Bank 3 EncounterTorsoFrom6 + DrawDownstabTailHop6 when slow.
EncounterTorsoHop6:
    lda #>(EncounterTorsoFrom6-1)
    pha
    lda #<(EncounterTorsoFrom6-1)
    pha
    lda #$03
    jmp $FFCC
.endif

ParticleTickHop6:
    lda #>(ParticleTickFrom6_10 - 1)
    pha
    lda #<(ParticleTickFrom6_10 - 1)
    pha
    lda #$0A
    jmp $FFCC

.segment "PALACE_SHAKE"
HudTimerHop6:
    lda #>(HudSpeedTimer12 - 1)
    pha
    lda #<(HudSpeedTimer12 - 1)
    pha
    lda #$0C
    jmp $FFCC
.segment "BANK6"

; OAM Lane 4: emit active Unified Particle Pool entries into the highest free $6500 slots.
ParticleEmitOam6:
    lda PTCL_ACTIVE
    beq @done_near
    lda $0736
    cmp #$0B
    beq :+
@done_near:
    rts
:
    ldx #PTCL_COUNT - 1
    ldy OAM_CURSOR
    cpy #$F8
    bcc :+
    ldy #$F4
:
    cpy #$68
    bcs :+
    jmp @done
:
@loop:
    lda PTCL_KIND,x
    bne :+
    jmp @next
:
    lda PTCL_TMR,x
    cmp #$04
    bcs @no_flicker
    lsr
    bcc @no_flicker
    jmp @next
@no_flicker:
    lda PTCL_Y,x
    lsr
    lsr
    lsr
    lsr
    sty IRQ_TMP0
    tay
    lda SMOKE_BANDS,y
    ldy IRQ_TMP0
    cmp #$05
    bcs @next
@find_slot:
    lda $6500,y
    cmp #$F0
    bcs @emit
    dey
    dey
    dey
    dey
    cpy #$68
    bcc @save_done
    bcs @find_slot
@emit:
    lda PTCL_X_LO,x
    sec
    sbc $072C
    sta IRQ_TMP1
    lda PTCL_X_HI,x
    sbc $072A
    bne @next
    lda PTCL_Y,x
    sta $6500,y
    lda PTCL_ATTR_TILE,x
    ora #$01                ; enforce odd A12=1 sprite tile
    sta $6501,y
    sty IRQ_TMP0
    ldy PTCL_KIND,x
    lda PtclKindAttr6-1,y
    ldy IRQ_TMP0
    sta $6502,y
    lda PTCL_VX,x
    beq @no_hflip
    bmi @no_hflip
    lda $6502,y
    ora #$40                ; H-flip debris when moving right
    sta $6502,y
@no_hflip:
    lda PTCL_ATTR_TILE,x
    cmp #$89
    bne @no_vflip
    lda PTCL_TMR,x
    and #$02
    beq @no_vflip
    lda $6502,y
    ora #$80                ; 2-frame tumbling V-flip
    sta $6502,y
@no_vflip:
    lda IRQ_TMP1
    sta $6503,y
    dey
    dey
    dey
    dey
    cpy #$68
    bcc @save_done
@next:
    dex
    bmi @save_done
    jmp @loop
@save_done:
    sty OAM_CURSOR
@done:
    rts

ChkPalaceR1_6:
    lda ROOM_HAS_LAVA
    bne @go_surface
    lda FX_FALSE_NEAR
    beq @go_base
    lda $12
    cmp #48                 ; 48-frame (~0.8s) slow ripple once every 256 frames (~4.3s)
    bcs @go_base
    lsr
    lsr
    lsr
    lsr                     ; 16 frames (~0.27s) per step: 0, 1, 2
    clc
    adc #$01                ; -> variant 1, 2, 3
    jmp SceneryCyclePhaseX6
@go_surface:
    jmp SceneryCycleSurface6
@go_base:
    jmp SceneryChrBase6

PtclKindAttr6:
    .byte $01, $01, $01, $03, $01, $01, $03, $02
PtclCloudBit6:
    .byte $01, $02, $04, $08, $10, $20, $40, $80

; #15 Foul water OAM priority: in Saria street rooms ($0707=1, $056B=2, $0561=$06..$08),
; when Barba sinks below street level ($29 >= $A2), set behind-BG priority ($20) on
; Barba's lower shadow OAM sprites (Y >= $B2).
FoulWaterPriority6:
    lda $0707
    cmp #$01
    bne @done
    lda $056B
    cmp #$02
    bne @done
    lda $0561
    sec
    sbc #$06
    cmp #$03
    bcs @done
    lda $29
    cmp #$A2
    bcc @done
    ldx #$00
@loop:
    lda $6500,x
    cmp #$F0
    bcs @next
    cmp #$B2
    bcc @next
    lda $6502,x
    ora #$20
    sta $6502,x
@next:
    inx
    inx
    inx
    inx
    cpx #$60
    bcc @loop
@done:
    rts

CopyAndFinishScene6:
    jsr CopySceneOam6
    bit $2002
    bpl :+
    jsr VblankOverrun6
:
    lda $0524                 ; skip trail/scene edits while pause/level-up pane owns $0204+
    beq @finish
    lda $074C
    cmp #$02                  ; town dialogue ($074C = 2) keeps Barba on screen
.ifdef WALDO_PORTAL
    bne @tail8
.else
    bne @skip
.endif
@finish:
    jsr FinishSceneOam6
.ifndef LINK_MODE
    jsr FoulWaterPriority6
.endif
    lda PTCL_ACTIVE
    beq :+
    jsr ParticleTickHop6
:
    jsr ParticleEmitOam6
.ifdef LINK_MODE
@skip:
    rts
.else
.ifdef WALDO_PORTAL
    lda $0707
    cmp #$01
    bne @not_arc_oam
    lda $056B
    bne @not_arc_oam
    lda $0561
    cmp #$1C
    beq @tail8
    cmp #$2A
    beq @tail8
@not_arc_oam:
    lda DRAW_FRAME
    cmp #$51                  ; downstab: SceneTail8 adds the Waldo hat
    beq @tail8
.endif
    lda ARCADE_ACTIVE_LO
    and #$20
    beq @skip
.ifdef WALDO_PORTAL
@tail8:
    lda #>(SceneTail8-1)
    pha
    lda #<(SceneTail8-1)
    pha
.else
    lda #>(DrawLockReticle8-1)
    pha
    lda #<(DrawLockReticle8-1)
    pha
.endif
    lda #$08
    jmp $FFCC
@skip:
    rts
.endif

.ifndef LINK_MODE
.segment "BANK6_OAM"
HeadMoveToY6:
    lda $65C4
    sta $6500,y
    lda $65C5
    sta $6501,y
    lda $65C6
    sta $6502,y
    lda $65C7
    sta $6503,y
    lda #$F8
    sta $65C4
    jmp HeadDone6
PrioritizeRoomOam6:
    lda $0707
    beq :+
    jmp ShoutOamPriority6
:
    rts
.endif

.segment "PALACE_SHAKE"
FinishSceneOam6:
    jsr DrawPalaceClouds6
.ifndef LINK_MODE
    bit $0100                 ; title has its own Barba sprite table
    bvc @done_scene
    lda $0736
    cmp #$0B
    bne @slow_scene
    lda $0726
    bne @slow_scene
    lda $074C
    cmp #$03
    bcs @slow_scene
    lda $0561
    cmp #$36                  ; Dark Barba uses Bank 4 trail in GP room $36
    beq @slow_scene
    jsr @scene_hop2
@done_scene:
    jmp FinishBossOam6
@scene_hop2:
    lda #>(DrawSceneSprites2-1)
    pha
    lda #<(DrawSceneSprites2-1)
    pha
    lda #$02
    jmp $FFCC
@slow_scene:
    jsr EncounterTorsoHop6
    jsr DrawDownstabTailHop6
    jmp FinishBossOam6
.else
    lda $0736
    cmp #$0B
    bne @done_scene
    lda $0726
    bne @done_scene
    lda $074C
    cmp #$03
    bcs @done_scene
    jsr TownSmokeHop6
@done_scene:
    jmp FinishBossOam6
.endif

.segment "BANK6_EXTRA"
.ifndef LINK_MODE
DrawDownstabTailHop6:
    lda $0736
    cmp #$05
    beq @hop
    lda DRAW_FRAME
    cmp #$51
    beq @hop
    jmp TownSmokeHop6           ; no downstab: outdoor towns still get smoke
@hop:
    lda #>(DrawDownstabTailFrom6_2-1)
    pha
    lda #<(DrawDownstabTailFrom6_2-1)
    pha
    lda #$02
    jmp $FFCC
.endif

.segment "BANK6_HAZE"
; Town smoke without the downstab tail: hop straight to Bank 2, which
; returns here through $FFCC. Only towns ($0707 = 1, 2) pay for the hop.
TownSmokeHop6:
    lda $0707
    beq @done
    cmp #$03
    bcs @done
    lda SMOKE_COUNT
    beq @done
    lda #>(DrawTownSmoke2-1)
    pha
    lda #<(DrawTownSmoke2-1)
    pha
    lda #$02
    jmp $FFCC
@done:
    rts

.segment "BANK6_OAM"

.segment "BANK6"
TitleEndNmi6:
.ifndef LINK_MODE
    jsr RaTelemetryInit6
    jsr CopyNormalOamShadow6
    lda $6560
    cmp #$9F
    bne @irq
    ; Mirror the near tail tip's Y ($6544: $9F rest, $9D wag) onto the far tip ($6568).
    ; The table sentinel leaves $68 free, immediately before the stars.
    lda $6544
    sta $6568
    lda #TRAIL_TIP_FAR
    sta $6569
    lda #$02
    sta $656A
    lda #$A4
    sta $656B
@irq:
    jsr ShakeLavaOam6
    jsr IrqSetup6
    bit $2002
    tsx
    lda $0103,x         ; clear I flag in saved NMI status byte for title letterbox
    and #$FB
    sta $0103,x
    cli
    lda #>(TitleLavaParticles2 - 1)
    pha
    lda #<(TitleLavaParticles2 - 1)
    pha
    lda #$0B
    jmp $FFCC           ; update title lava particles, then restore Bank 5
.else
    jsr CopyNormalOamShadow6
    bit $2002
    lda #$05
    jmp $FFCC
.endif

.segment "PALACE_SHAKE"
CopySceneOam6:
    jsr CopyOamShadow6
.ifndef LINK_MODE
    jsr ShakeLavaOam6
    lda $0736
    cmp #$0F
    bne :+
    jmp DrawExtendedFall6
:
    lda $076C
    cmp #$04                  ; ending routine changes game mode between phases
    bne @done
    lda $6528
    cmp #$C0
    bne @done
    lda $6529
    cmp #TRAIL_BEND_CENTER
    bne @done
    ; Ending: use the elbow's Y and curtain priority. Both the fireball
    ; and Zelda keep their original OAM entries.
    ldx #$00
    ldy #$00
@ending:
    lda $6528
    sta $6548,x
    lda EndingTrailTiles,y
    sta $6549,x
    lda $652A
    sta $654A,x
    lda EndingTrailX,y
    sta $654B,x
    iny
    inx
    inx
    inx
    inx
    cpx #$10
    bne @ending
@done:
    rts

.segment "LAIR_HUD_SHAKE"
EndingTrailTiles:
    .byte TRAIL_TORSO_LEFT, TRAIL_TORSO_RIGHT, TRAIL_TIP, TRAIL_TIP_FAR
.segment "BANK6_OAM"
EndingTrailX:
    .byte $58, $50, $48, $40
.segment "BANK6_EXTRA"

DrawExtendedFall6:
    ; Finish Barba before the shadow starts at $3C so he wins overlaps.
    ldx #$30
    ldy #$08                  ; Barba's native fall sprites
    jsr @actor
    ldx #$64
    ldy #$3C                  ; shadow's native fall sprites
@actor:
    lda $6520,y               ; second torso chunk
    cmp #$F0
    bcs @done
    sec
    sbc #$10
    bcc @done
    sta $6500,x
    sta $6504,x
    lda $6521,y
    sta $6501,x
    eor #$0E
    sta $6505,x
    lda $6522,y
    sta $6502,x
    sta $6506,x
    lda $6523,y
    sta $6503,x
    clc
    adc #$08
    sta $6507,x
    lda $6500,x
    sec
    sbc #$10
    bcc @done
    sta $6508,x
    lda #FALL_TAIL_TILE
    sta $6509,x
    lda $6502,x
    eor #$C0                  ; mirror the upward tip across the torso center
    sta $650A,x
    lda $6503,x
    clc
    adc #$04
    sta $650B,x
@done:
    rts
.else
    rts
.endif

.segment "BANK6"

; Program IRQ_LINES/X/CTRL/MASK for the current frame and arm MMC3 if active.
IrqSetup6:
    sta $E000           ; ensure any stale IRQ is disabled/acked
    lda #$00
    sta IRQ_STAGE
    sta IRQ_COUNT

    ; Title screen ($0100 bit 6 = 0): letterbox during roar
    bit $0100
    bvc @check_title

    ; Ending ($0736 == $08, $076C == $03, $0726 == 0): letterbox
    lda $0736
    cmp #$08
    bne @check_sideview
    lda $076C
    cmp #$03
    bne @disarm
    lda $0726
    bne @disarm
@arm_letterbox_only:
    lda #215
    sta IRQ_LINES
    lda $FD
    sta IRQ_X
    lda #$00
    sta IRQ_CTRL
    sta IRQ_MASK        ; $2001 = $00 (black bar scanlines 216..239)
    lda #$01
    sta IRQ_COUNT
    jmp ArmStage0_6

@check_title:
.ifdef LINK_MODE
    rts
.else
    lda $0726
    bne @disarm
    lda ROAR_TIMER
    bne @arm_letterbox_only
.ifdef SAMPLED_ROAR
    lda ROAR_REQUEST
    bmi @arm_letterbox_only
.endif
.endif
@disarm:
    rts

@check_sideview:
    cmp #$0B
    bne @disarm
    lda $0726
    bne @disarm
    lda $074C
    cmp #$02
    bcc @setup_hud
    ; Town dialogue still needs the room scroll below the HUD. The MMC3 split
    ; replaces the native scroll write in the town dialogue routine ($B08F).
    lda $0707
    sbc #$01            ; carry set by CMP above
    cmp #$02
    bcs @disarm         ; only West and East Hyrule towns ($01/$02)

@setup_hud:
    ; Side-view split 0: HUD boundary at scanline 31.
    ldy #$00
    lda #31
    sta IRQ_LINES,y
    sta IRQ_TMP0        ; last programmed scanline = 31
    lda $FE
    sta IRQ_MASK,y

    lda $0707
    beq @encounter_setup
    jsr CheckSpriteCloudRoom6
    sta IS_CLOUD_ROOM
    lda $0707
    cmp #$03
    bcs @palace_setup

@single_hud_split:
    ; Towns ($0707 = 1, 2): single HUD split + idle cloud drift in outdoor rooms.
    lda IS_CLOUD_ROOM
    bne :+
    jsr AdvanceCloudDrift6
:
    jsr FullCamx6
.ifndef LINK_MODE
    jsr ShakeLavaCamera6
.endif
.ifdef SOULS_BOSS_METER
    jmp CheckSoulsBossIrq6
.else
    jmp FinishSetup6
.endif

; Encounter sky moves at half camera speed plus a slow idle wind drift.
; Skip the sky split while the pause/level-up pane ($0524) owns the nametable.
@encounter_setup:
    lda $0524
    bne @encounter_ground
    lda OW_PARALLAX_LINE
    beq @encounter_ground
    jsr AdvanceCloudDrift6
    jsr ComputeHalfCamx6
    sta IRQ_X,y
    lda IRQ_TMP2
    sta IRQ_CTRL,y
    iny
    lda OW_PARALLAX_LINE
    jsr SetDeltaLine6
    lda $FE
    sta IRQ_MASK,y
@encounter_ground:
    jsr CaveEmph6
    jsr FullCamx6
.ifndef LINK_MODE
    jsr ShakeLavaCamera6
.endif
    jmp FinishSetup6

; Palaces ($0707 >= 3):
;   31+:   full camX (preserves palace walls, curtains, doors, and bricks; lava animates via R1 CHR)
@palace_setup:
    lda IS_CLOUD_ROOM
    bne :+
    jsr AdvanceCloudDrift6
:
    jsr UpdateLavaRoomFlag6
    jsr CaveEmph6
    jsr FullCamx6
.ifndef LINK_MODE
    jsr ShakeLavaCamera6
.endif
.ifdef SOULS_BOSS_METER
    jmp CheckSoulsBossIrq6
.else
    jmp FinishSetup6
.endif

FullCamx6:
    lda $FD
    sta IRQ_X,y
    lda $0746
    and #$01
    sta IRQ_CTRL,y
    iny
    rts

CheckDarkBarbaLetterbox6:
.ifndef LINK_MODE
    lda $0707
    cmp #$05
    bne @done
    ldx #$03
    jsr HopBank9_6
@done:
.endif
.ifdef SOULS_BOSS_METER
    jmp CheckSoulsBossIrq6
.else
    jmp FinishSetup6
.endif

FinishSetup6:
    sty IRQ_COUNT
    jsr DrunkIrqHop6
ArmStage0_6:
    lda IRQ_LINES
    sta $C000
    sta $C001
    sta $E001
    rts

; Input: A = target scanline. Updates IRQ_LINES,y = target - IRQ_TMP0 - 1, IRQ_TMP0 = target.
SetDeltaLine6:
    tax
    sec
    sbc IRQ_TMP0
    sbc #$01
    sta IRQ_LINES,y
    stx IRQ_TMP0
    rts

; Advance slow idle cloud drift (1/16 px per frame = ~3.75 px/s).
; Decreasing the sky scroll moves eastern clouds to the right.
AdvanceCloudDrift6:
    lda CLOUD_DRIFT_SUB
    clc
    adc #16
    sta CLOUD_DRIFT_SUB
    bcc @drift_done
    lda $0706
    cmp #$02            ; East Hyrule
    beq @drift_right
    cmp #$01            ; shared Death Mountain / Maze Island region
    bne @drift_left
    lda $0707
    bne @drift_right    ; Palace 4 on Maze Island
@drift_left:
    inc CLOUD_DRIFT_X
    bne @drift_done
    lda $D1
    beq @drift_done
@wrap:
    lda CLOUD_DRIFT_NT
    eor #$01
    sta CLOUD_DRIFT_NT
@drift_done:
    rts
@drift_right:
    dec CLOUD_DRIFT_X
    lda CLOUD_DRIFT_X
    cmp #$FF
    beq @wrap
    rts

DrunkSoundDriver6:
    jsr SplatSoundDriver6
    lda DRUNK_TIMER
    ora DRUNK_WAS_ON
    beq DrunkHopDone6
    ldx #$01
HopBank9_6:
    lda #>(DrunkDispatch9 - 1)
    pha
    lda #<(DrunkDispatch9 - 1)
    pha
    lda #$09
    jmp $FFCC
DrunkHopDone6:
    rts

; Compute (camX/2 + CLOUD_DRIFT) into IRQ_TMP1 (low) and IRQ_TMP2 (nt bit 0). Returns A = IRQ_TMP1.
ComputeHalfCamx6:
    lda $072A
    lsr
    sta IRQ_TMP2
    lda $FD
    ror
    clc
    adc CLOUD_DRIFT_X
    sta IRQ_TMP1
    lda IRQ_TMP2
    adc CLOUD_DRIFT_NT
    and #$01
    sta IRQ_TMP2
    lda IRQ_TMP1
    rts

; Mode 9 step 0: the metatile map is ready and the nametables haven't been drawn.
; Check only the area's populated pages ($D1 is the last page index).
SetupEncounterScenery6:
    lda $0736
    cmp #$09
    bne @exit
    lda $073D
    bne @exit
    jsr SaveExtCheck6
    ldx #$02
    jmp HopBank9_6
@exit:
    rts

.segment "BANK6"
CheckSpriteCloudRoom6:
    ldx SD_ACTIVE
    beq @vanilla
    lda SD_ROOM_FLAGS
    and #$01
    eor #$01
    rts
@vanilla:
    jmp IsSpriteCloudRoom6

.segment "BANK6_CLOUD"
; A = world ($0707). Returns A=0 (Z set) iff the room uses behind-BG sprite clouds:
; outdoor town rooms ($0707=1,2; $0561 < $19 or $3C) and outdoor palace rooms.
; Preserve X and Y.
IsSpriteCloudRoom6:
    cmp #$00
    beq @no_cloud
    cmp #$03
    bcc @town
    cmp #$04
    bcc @palaces_125
    beq @palaces_346
    lda $0561
    beq @yes_cloud              ; Great Palace entrance ($00)
    cmp #$3F
    beq @yes_cloud              ; Great Palace exit/rooftop ($3F)
    cmp #$37
    bcc @no_cloud
    cmp #$3D
    bcc @yes_cloud              ; Great Palace outdoor bridge ($37-$3C)
@no_cloud:
    lda #$01
    rts
@town:
    lda $0561
    cmp #$19
    bcc @yes_cloud
.ifndef WALDO_PORTAL
    eor #$3C
    rts
.else
    bcs @no_cloud               ; room $3C is Darunia's indoor Barba Snake Mini-Arcade
.endif
@palaces_125:
    lda $0561
    beq @yes_cloud              ; Palace 1
    cmp #$0E                    ; Palace 2
    beq @yes_cloud
    eor #$23                    ; Palace 5
    rts
@palaces_346:
    lda $0561
    beq @yes_cloud              ; Palace 3
    cmp #$06                    ; Palace 3 outdoor courtyard
    beq @yes_cloud
    cmp #$0F                    ; Palace 4
    beq @yes_cloud
    eor #$24                    ; Palace 6
    rts
@yes_cloud:
    lda #$00
    rts
VblankHudReset6:
    lda $0726
    bne @done
    bit $2002
    lda $FF
    and #$FC
    sta $FF
    sta $2000
    lda #$00
    sta $2005
    sta $2005
@done:
    rts
.segment "BANK12"
SetupEncounterScenery3:
    lda #$00
    sta PAL_DIRTY
    sta PAL_LAYER_FLAGS
    sta MODAL_DEPTH
    sta MODAL_DIRTY_BOT
    sta MODAL_FLAGS
    sta PTCL_ACTIVE
    sta FX_CLOUD_POOF
    sta FX_PREV_AIR
    sta FX_AIR_FRAMES
    ldx #PTCL_COUNT - 1
@clr_ptcl:
    sta PTCL_KIND,x
    dex
    bpl @clr_ptcl
    sta OW_PARALLAX_LINE
    sta OW_HAS_GRASS
    sta OW_FOL_ACTIVE
    sta CLOUD_DRIFT_SUB
    sta CLOUD_DRIFT_X
    sta CLOUD_DRIFT_NT
    sta HUD_TMR_DRAWN
    sta SD_HUD_DRAWN
    sta CAVE_GLOW_ON
    sta CAVE_PAL_PEND
    sta CAVE_LIGHT_DISP
    lda SD_ACTIVE
    beq @no_sd_dark
    lda SD_DARK_ROOM
    beq @no_sd_dark
    lda $0785
    bne @no_sd_dark
    lda #$01
    sta CAVE_PAL_PEND
@no_sd_dark:
    lda #$FF
    sta MODAL_DIRTY_TOP
    sta HUD_TMR_LAST_SEC
    sta LAST_LAVA_RM
    lda $0707
    beq @check_ow
    lda IS_CLOUD_ROOM
    beq :+
    lda #$06
    jmp $FFCC
:
    jmp StripAndSmoke3
@check_ow:
    lda #$01
    sta IS_CLOUD_ROOM
    lda $0561
    bne @scan_map
    lda $0706           ; room 0 is North Castle only in West Hyrule
    bne @scan_map
    lda #$06
    jmp $FFCC
@scan_map:
    jmp ScanOwScenery3

; Mode 9 step 0 overworld scenery scan (moved out of Bank 2 to free space).
ScanOwScenery3:
    lda #$00
    sta IRQ_TMP1        ; start offset of the row being tested
@count_sky_rows:
    ldx #$00            ; require sky/cloud tiles
    lda IRQ_TMP1
    jsr CheckSceneryRow3
    bcs @sky_ready
    tya
    sta IRQ_TMP1
    cpy #$A0
    bcc @count_sky_rows
@sky_ready:
    lda IRQ_TMP1
    beq @prune_start
    clc
    adc #31
    sta OW_PARALLAX_LINE
@prune_start:
    lda $00
    pha
    lda $01
    pha
    ldx #$03
@page_loop:
    lda OwPageLo3,x
    sta $00
    lda OwPageHi3,x
    sta $01
    lda IRQ_TMP1
    beq @prune_page
    ; Ground scrolling streams columns from all four pages into two PPU
    ; nametables. Repeat the sky on matching page parity, including the
    ; padding pages, so those writes preserve the independently scrolling sky.
    ldy #$00
    lda #$40
@clear_sky:
    sta ($00),y
    iny
    cpy IRQ_TMP1
    bcc @clear_sky
    ; Stagger the two clouds across rows when at least two are clear.
    ldy #$02
    txa
    lsr
    bcc :+
    iny
:
    lda #$C2
    sta ($00),y
    iny
    lda #$C4
    sta ($00),y
    ldy #$0A
    lda IRQ_TMP1
    cmp #$20
    bcc :+
    ldy #$1A
:
    txa
    lsr
    bcs :+
    iny
:
    lda #$C2
    sta ($00),y
    iny
    lda #$C4
    sta ($00),y
    ; Remove clouds outside the safe band.
@prune_page:
    cpx $D1
    bcc :+
    bne @next_page
:
    ldy IRQ_TMP1
@prune_y:
    lda ($00),y
    jsr PruneEncounterTile3
    sta ($00),y
    iny
    cpy #$D0
    bcc @prune_y
@next_page:
    dex
    bpl @page_loop
    pla
    sta $01
    pla
    sta $00

@check_grass_art:
    lda $076E
    and #$FE
    cmp #$02
    beq @find_grass
    cmp #$04
    bne @no_grass
@find_grass:
    lda IRQ_TMP1
    ldx #$01
    jsr CheckSceneryRow3
    bcs @next_grass_row
    txa
    bmi @grass_found
@next_grass_row:
    lda IRQ_TMP1
    clc
    adc #$10
    sta IRQ_TMP1
    cmp #$C0
    bcc @find_grass
@no_grass:
    ldy #$4F            ; rows 0..4 on page 0: forest canopy ($8C/$8D) rustles too
@find_canopy:
    lda $6000,y
    cmp #$8C
    beq @grass_found
    cmp #$8D
    beq @grass_found
    dey
    bpl @find_canopy
    lda #$06
    jmp $FFCC
@grass_found:
    lda #$01
    sta OW_HAS_GRASS
    lda #$06
    jmp $FFCC

.segment "BANK12"
OwPageLo3:
    .byte $00, $D0, $A0, $70
OwPageHi3:
    .byte $60, $60, $61, $62

; Input: A = metatile ID. Returns A = $40 if stray cloud, else A unchanged.
PruneEncounterTile3:
    cmp #$C2
    bcc @done
    cmp #$C5
    bcs @done
    lda #$40
@done:
    rts

.segment "BANK12"
; A = row offset, X = 0 for sky/clouds or 1 for sky/sprigs. C clear iff the
; whole row matches. X bit 7 records a sprig, Y ends at the next row.
CheckSceneryRow3:
    tay
    clc
    adc #$10
    sta IRQ_TMP0
@column:
    .repeat 4, page
        lda $6000 + page*$D0,y
        jsr CheckSceneryTile3
        bcs @row_end
        .if page < 3
            lda $D1
            cmp #page+1
            bcc @next_column
        .endif
    .endrep
@next_column:
    iny
    cpy IRQ_TMP0
    bcc @column
    clc
@row_end:
    rts

.segment "BANK12"
CheckSceneryTile3:
    cmp #$40
    beq @match
    pha
    txa
    lsr
    pla
    bcs @sprig
    cmp #$C2
    bcc @miss
    cmp #$C5
    rts
@sprig:
    cmp #$8A            ; road/desert surface has transparent top tiles
    beq @match
    cmp #$4B            ; tree trunk can stand on a grass row
    beq @match
    cmp #$81            ; single/double weed or grass sprig background
    bcc @miss
    cmp #$84
    bcs @miss
    ldx #$81
@match:
    clc
    rts
@miss:
    sec
    rts

.segment "BANK6_HAZE"

; Detect if the current palace room contains lava metatiles ($8520 in area bank).
; Cached per (world, region, room) so it only scans 64 bytes once on room entry.
UpdateLavaRoomFlag6:
    lda $0561
    cmp LAST_LAVA_RM
    bne @rescan_lava
    jsr RoomCacheKey6
    cmp LAST_LAVA_WLD
    bne @rescan_lava
    rts
@rescan_lava:
    lda $0561
    sta LAST_LAVA_RM
    jsr RoomCacheKey6
    sta LAST_LAVA_WLD
    lda #$00
    sta ROOM_HAS_LAVA
    lda #$83            ; Bank 4/5 (Palaces 1-6 & Great Palace) lava surface metatile
    ldx #$2F            ; scan rows 10..12 ($60A0..$60CF) for W5 row-10 and W3/4 row-11 lava
@scan_row:
    cmp $60A0,x
    beq @found_lava
    cmp $6170,x
    beq @found_lava
    cmp $6240,x
    beq @found_lava
    cmp $6310,x
    beq @found_lava
    dex
    bpl @scan_row
    rts
@found_lava:
    lda #$01
    sta ROOM_HAS_LAVA
    rts

.segment "BANK6"

.segment "BANK12"
; Strip static background cloud metatiles ($C2-$C4 in palaces, $C4-$C6 in towns)
; and scan outdoor town chimneys during Mode 9 room setup.
StripAndSmoke3:
    lda $00
    pha
    lda $01
    pha
    ldx #$C2
    ldy #$C5
    lda $0707
    cmp #$03
    bcs :+
    ldx #$C4
    ldy #$C7
:
    stx IRQ_TMP0
    sty IRQ_TMP1
    ldx $D1
    cpx #$04
    bcc :+
    ldx #$03
:
@page_loop:
    lda OwPageLo3,x
    sta $00
    lda OwPageHi3,x
    sta $01
    ldy #$D0
@y_loop:
    dey
    lda ($00),y
    cmp IRQ_TMP0
    bcc :+
    cmp IRQ_TMP1
    bcs :+
    lda #$40
    sta ($00),y
:
    tya
    bne @y_loop
    dex
    bpl @page_loop
    pla
    sta $01
    pla
    sta $00
    lda $0707
    cmp #$03
    bcs @ret_bank6
    lda #>(ScanTownSmoke2 - 1)
    pha
    lda #<(ScanTownSmoke2 - 1)
    pha
    lda #$02
    jmp $FFCC
@ret_bank6:
    lda #$06
    jmp $FFCC

.segment "BANK6_CLOUD"
; Compute cache key A = ($0707 << 4) | ($0706 & $0F).
RoomCacheKey6:
    lda $0707
    asl
    asl
    asl
    asl
    ora $0706
    rts

.ifndef LINK_MODE
.segment "BANK6_EXTRA"
; Keep all of Barba at $6500-$6528, then the villager's glyphs at $652C-$6544.
; The NES resolves both overlapping sprite pixels and the scanline limit
; by OAM order. Swap complete entries to keep the displaced sprites visible.
ShoutOamPriority6:
    lda $6467               ; SHOUT_WORD
    beq @ret
    lda $6465               ; SHOUT_SLOT ($FF = player shout)
    bmi @ret
    ldx #$04
@swap_sprite:
    ldy ShoutSrc6,x
    stx IRQ_TMP0
    lda ShoutDst6,x
    tax
@swap_byte:
    lda $6500,x
    pha
    lda $6500,y
    sta $6500,x
    pla
    sta $6500,y
    inx
    iny
    txa
    and #$03                ; both offsets start on a four-byte sprite boundary
    bne @swap_byte
    ldx IRQ_TMP0
    dex
    bpl @swap_sprite
@ret:
    rts
.segment "BANK6"
ShoutSrc6:
    .byte $DC, $C4, $28, $4C, $00
.segment "BANK6_PAD"
ShoutDst6:
    .byte $44, $3C, $C4, $38, $4C

.segment "BANK6"
; Town combo banner over the clouds: the NES draws the lower OAM index on top (and
; keeps it under the 8-sprites-per-line limit), and clouds fill free shadow slots
; from $FC down. Move the banner's high slots ($94, $AC, $D8-$F4) into the lowest
; free slots from $68 up, so every cloud (and later trail/smoke) lands above them.
; Greedy in ascending slot order: keeps the letters' relative order (GODLIKE! flame
; priority alternation) and leaves the banner on the lowest slots of the pool.
ComboOamFirst6:
    ldy #$68                    ; Y = free-slot cursor
    ldx #$00
@banner:
    stx $00
    lda ComboHighSlots6,x
    beq @done
    tax
    stx $01
    lda $6500,x
    cmp #$F0
    bcs @next                   ; this letter is not drawn
@find:
    cpy $01
    bcs @next                   ; nothing free below it
    lda $6500,y
    cmp #$F0
    bcs @move
    iny
    iny
    iny
    iny
    bne @find
@move:
    lda #$04
    sta $02
@copy:
    lda $6500,x
    sta $6500,y
    inx
    iny                         ; leaves Y on the next slot
    dec $02
    bne @copy
    ldx $01
    lda #$F8
    sta $6500,x                 ; hide the old slot
@next:
    ldx $00
    inx
    bne @banner
@done:
    rts
ComboHighSlots6:
    .byte $94, $AC, $D8, $DC, $E0, $E4, $E8, $EC, $F0, $F4, $00
.endif

.segment "BANK6"
; Draw behind-background parallax clouds on outdoor town and palace rooms
; BEFORE Barba's trail, storing the updated slot cursor in CLOUD_OAM_START
; so behind-BG clouds sit at the highest OAM indices (behind the foreground tail).
DrawPalaceClouds6:
    lda $0736
    cmp #$0B
    bne @exit
    lda $0726
    bne @exit
    lda $074C
    cmp #$02
    bcs @exit
    lda $0707
    beq @exit
    lda IS_CLOUD_ROOM
    bne @exit
    ldx #$05
    ldy #$00
@cnt_en:
    lda $B6,x
    cmp #$01
    bne :+
    lda $0707
    cmp #$03
    bcs @is_foe
    lda $A1,x
    cmp #$09
    bcs :+
@is_foe:
    iny
:
    dex
    bpl @cnt_en
    cpy #$04
    bcc @active
@exit:
    rts
@active:
.ifndef LINK_MODE
    lda $646E                   ; COMBO_TIER (0 outside towns)
    beq :+
    jsr ComboOamFirst6          ; banner ahead of every cloud in OAM order
:
.endif
    ; Scratch ($00-$07 are free at the end of the NMI):
    ;   $00 OAM Y, $01 screen X of the current tile, $02 attribute,
    ;   $03-$05 left/middle/right tiles, $06 nonzero while the tile is off
    ;   screen (9th X bit), $07 saved cloud table offset.
    ldx #$23                    ; palace: behind BG + palette 3
    ldy #$C1                    ; palace: left=$C1, mid=$C3, right=$C5
    lda $0707
    cmp #$03
    bcs :+
    ldx #$21                    ; town: behind BG + palette 1
    ldy #$8D                    ; town: left=$8D, mid=$8F, right=$91 ($8C/$8E/$90)
:
    sty $03
    iny
    iny
    sty $04
    iny
    iny
    sty $05
    txa
    ldx $0706
    beq :+
    ora #$40                    ; eastern continent: H-flip and swap end puffs
    ldx $03
    ldy $05
    sty $03
    stx $05
:
    sta $02
    jsr ComputeHalfCamx6        ; IRQ_TMP1 = scrollX_lo, IRQ_TMP2 = scrollX_hi (0..1)
    ldx OAM_CURSOR              ; scan OAM shadow backward ($F4..$68) past trail
    cpx #$68
    bcs :+
    rts
:
    ldy #$00
    sty IRQ_TMP0                ; cloud index 0..7
@cloud:
    lda @clouds,y               ; Y coordinate (0 = end of table)
    bne :+
    stx OAM_CURSOR
    rts
:
    sta $00
    tya
    pha
    ldy IRQ_TMP0
    inc IRQ_TMP0
    lda PtclCloudBit6,y
    and FX_CLOUD_POOF
    bne @skip_popped
    lda PtclCloudBit6+4,y
    and FX_CLOUD_POOF
    beq @not_poofed
    lda $12
    lsr
    bcc @not_poofed            ; flicker off on odd frames while destabilizing
@skip_popped:
    pla
    tay
    jmp @next_cloud
@not_poofed:
    pla
    tay
    lda $00
    cmp #$38                    ; yield Row 1 banner band during town combos
    bcs @y_ok
    lda $646E                   ; COMBO_TIER (0 outside towns)
    beq @y_ok
    jmp @next_cloud
@y_ok:
    lda @clouds+1,y
    sec
    sbc IRQ_TMP1
    sta $01                     ; dx_lo
    lda @clouds+2,y
    sbc IRQ_TMP2
    and #$01
    sta $06                     ; dx_hi: 1 = starts left of (or past) the screen
    bne @maybe_wrap_left
    lda $01
    cmp #$E8
    bcc @fast_path              ; dx_hi == 0 and dx_lo < $E8 -> all 3 tiles on screen
@tiles:
    sty $07
    ldy #$00
@tile:
    lda $06
    bne @skip_tile
@find_slot:
    cpx #$68
    bcs :+
    stx OAM_CURSOR
    rts
:
    lda $6500,x
    cmp #$F0
    bcs @slot_ok
    txa
    sbc #$03                    ; C=0 from cmp #$F0 -> X -= 4
    tax
    cmp #$68
    bcs :-
    stx OAM_CURSOR
    rts
@slot_ok:
    lda $00
    sta $6500,x
    lda a:$0003,y
    sta $6501,x
    lda $02
    sta $6502,x
    lda $01
    sta $6503,x
    dex
    dex
    dex
    dex
@skip_tile:
    lda $01
    clc
    adc #$08
    sta $01
    bcc @same_side
    lda $06
    eor #$01
    sta $06
    bne @cloud_end              ; ran off the right edge
@same_side:
    iny
    cpy #$03
    bne @tile
@cloud_end:
    ldy $07
    jmp @next_cloud

@maybe_wrap_left:
    lda $01
    cmp #$E8                    ; 256..487 cannot wrap onto the screen in 24px
    bcs @tiles
    jmp @next_cloud

@fast_path:
    .repeat 3, i
    cpx #$68
    bcs :+
    stx OAM_CURSOR
    rts
:
    lda $6500,x
    cmp #$F0
    bcs :+
    txa
    sbc #$03                    ; C=0 from cmp #$F0 -> X -= 4
    tax
    cmp #$68
    bcs :-
    stx OAM_CURSOR
    rts
:
    lda $00
    sta $6500,x
    lda $03 + i
    sta $6501,x
    lda $02
    sta $6502,x
    lda $01
    sta $6503,x
    dex
    dex
    dex
    dex
    .if i < 2
    clc
    adc #$08
    sta $01
    .endif
    .endrep
@next_cloud:
    iny
    iny
    iny
    jmp @cloud                  ; always taken (table has 4 clouds)
@clouds:                        ; Y, X lo, X hi (three 8x16 tiles each)
    .byte 56,  24, 0            ; (X=24,  Y=57)
    .byte 39, 128, 0            ; (X=128, Y=40)
    .byte 89, 224, 0            ; (X=224, Y=90)
    .byte 72,  80, 1            ; (X=336, Y=73)
    .byte 0

.ifndef LINK_MODE
; DECOY countdown digit: DrawDecoy8 queues a one-shot R4 bank (a digit variant
; while the digit shows, the area's normal bank once it hides). Apply it in
; VBlank alongside the OAM it was chosen for, then fall into the scenery swaps
; (towns still set their own R4 there).
DecoyChrApply6:
    lda DECOY_R4_WANT
    beq @to_scenery
    ldy $0736
    cpy #$0B
    bne @clear_decoy_r4
    ldx #$04
    jsr WriteChrReg6
    lda #$00
    sta DECOY_R4_WANT
    beq @to_scenery
@clear_decoy_r4:
    lda #$00
    sta DECOY_R4_WANT
    sta DECOY_R4_CUR
@to_scenery:
    jmp UpdateSceneryChr6

RestorePauseR4_6:
    lda $0524
    beq @done
    lda DECOY_R4_CUR
    beq @done
    lda $076E
    and #$FE
    asl
    asl
    ora #$02
    ldx #$04
    jsr WriteChrReg6
    lda #$00
    sta DECOY_R4_CUR
    sta DECOY_R4_WANT
@done:
    rts
.endif

.segment "BANK6_HAZE"

; Encounter water and palace lava share surface patterns $98/$99. Swap R1
; during VBlank so bridges, shorelines and walls on the same lines stay still.
UpdateSceneryChr6:
    lda $0726
    bne @exit_chr
    lda $0736
    cmp #$05
    beq @overworld_chr
    cmp #$0B
    bne @exit_chr
    lda $074C
    cmp #$02
    bcc @chr_active
    beq @chk_arcade_dlg
@exit_chr:
    rts
@chk_arcade_dlg:
    lda $0707
.ifndef WALDO_PORTAL
    tay                         ; TownFoulWaterChr6's no-portal Saria path checks Y
.endif
    sbc #$01                    ; carry set by CMP #$02 == 02 above
    cmp #$02
    bcs @exit_chr               ; West ($01) and East ($02) Hyrule towns only
    jmp TownFoulWaterChr6
@overworld_chr:
    jmp OwFoliageHop6
@chr_active:
    jsr UpdateCastleFlameChr6
.ifndef LINK_MODE
    jsr RestorePauseR4_6
.endif
    lda $0707
    beq @encounter_surfaces
    lda IS_CLOUD_ROOM
    bne :+
    ldx #$05
    lda #228                ; palace entrance cloud sprites ($C0-$C5) in R5
    ldy $0707
    cpy #$03
    bcs @set_cloud_chr
    ldx #$04
    lda #229                ; town outdoor cloud sprites ($88-$8D) in R4 (bank 6 $80-$BF)
@set_cloud_chr:
    jsr WriteChrReg6
    cpx #$04
    bne :+
    lda #$10
    jsr UpdateGrassPhase6
:
    ldy $0707
    cpy #$03
    bcs :+
    lda $0524
    beq @town_restore_r4
    lda #26                 ; vanilla R4 (Town CHR bank 6) for intact pause key items & Little Kids
    bne @town_set_r4
@town_restore_r4:
.ifdef LINK_MODE
    lda #26                 ; vanilla R4 (Town CHR bank 6)
.else
    lda IS_CLOUD_ROOM
    beq @town_r4_ok         ; outdoor town already set R4 = 229 above
    lda #183                ; indoor town: town-only R4 (bank 6 $80-$BF + combo glyphs)
.endif
@town_set_r4:
    ldx #$04
    jsr WriteChrReg6
@town_r4_ok:
    jmp TownFoulWaterChr6
:
    lda $076E
    and #$FE
    cmp #$08
    beq SceneryChrBase6
    cmp #$10                ; Great Palace ($10): no liquid; 176..181 hold Souls R5 / Spell R4
    beq SceneryChrBase6
    cmp #$12                ; Rebonack ($12): no liquid; banks 182-183 hold town R3/R4
    beq SceneryChrBase6
    cmp #$0A
    bcc SceneryChrDone6
    cmp #$1A
    bcs SceneryChrDone6
    jmp ChkPalaceR1_6
@encounter_surfaces:
    jsr UpdateGrassChr6
    lda $076E
    and #$FE
    cmp #$02
    beq :+
    cmp #$04
    bne SceneryChrDone6
:
SceneryCycleSurface6:
    ; The variants differ only in liquid patterns $98/$99 and false bricks $9C/$9D.
    lda $12
    lsr
    lsr
    and #$03
    beq SceneryChrBase6
SceneryCyclePhaseX6:
    tax
    lda $076E
    and #$FE
    lsr
    sta IRQ_TMP0
    asl
    clc
    adc IRQ_TMP0
    asl
    clc
    adc SceneryLavaVOff6,x
    ora #$80
    bne SceneryChrWrite6
SceneryChrBase6:
    lda $076E
    and #$FE
    asl
    asl
    ora #$06
SceneryChrWrite6:
    ldx #$01
    jsr WriteChrReg6
    sta LAVA_CHR_BANK       ; expose active R1 bank for test verification
SceneryChrDone6:
    rts
SceneryLavaVOff6:
    .byte $00, $00, $02, $04
FoulWaterBanks6:
    .byte 146, 148, 150, 152

; Select a pre-bent tip tile during VBlank. The rest of R0, including the
; bottom halves of the sprigs, is identical in every phase.
; West Hyrule clouds drift right-to-left (lead left); East Hyrule drifts left-to-right (lead right).
UpdateGrassChr6:
    lda OW_HAS_GRASS
    beq DoneGrassChr6
    lda $076E
    and #$FE
    cmp #$02
    beq @west
    cmp #$04
    bne DoneGrassChr6
    lda #$08
    bne UpdateGrassPhase6
@west:
    lda #$00
UpdateGrassPhase6:
    sta IRQ_TMP0
    lda $12
    lsr
    lsr
    lsr
    lsr
    and #$07
    ora IRQ_TMP0
    tax
    lda WindBank6,x
    ldx #$00
    jmp WriteChrReg6
DoneGrassChr6:
    rts
WindBank6:
    .byte 12, 210, 212, 210, 12, 206, 208, 206
    .byte 20, 246, 248, 246, 20, 250, 252, 250
    .byte 28, 28, 172, 172, 28, 28, 170, 170

.segment "BANK6"
; Shimmer $52/$53 flame sprites in R3 during VBlank across North Palace
; ($0707=0, $0706=0, $0561=0, $076E=$02 -> bank 9) and palaces ($0707>=3,
; $076E in {$0A,$0C,$0E,$12,$14,$18} -> bank 9; $16 -> bank 89).
UpdateCastleFlameChr6:
    lda $0707
    bne @palace
    lda $0706
    ora $0561
    bne @done
    lda $076E
    and #$FE
    cmp #$02
    bne @done
    ldy #$00
    beq @apply
@palace:
    cmp #$03
    bcc @done
    lda $076E
    and #$FE
    cmp #$0A
    bcc @done
    cmp #$1A
    bcs @done
    cmp #$10
    beq @done
    ldy #$00
    cmp #$16
    bne @apply
    iny
@apply:
    lda $12
    lsr
    lsr
    and #$07
    beq @base
    clc
    adc @var_base,y
    bne @write
@base:
    lda @base_bank,y
@write:
    ldx #$03
    jmp WriteChrReg6
@done:
    rts
@base_bank:
    .byte 9, 89
@var_base:
    .byte 213, 220

.segment "PALACE_SHAKE"
OwFoliageHop6:
    lda #>(OwFoliageTick2 - 1)
    pha
    lda #<(OwFoliageTick2 - 1)
    pha
    lda #$0C
    jmp $FFCC

.segment "BANK6"
WriteChrReg6:
    stx $64D5
    stx $8000
    sta $8001
    rts

.segment "BANK6"
.segment "BANK6_PAD"
; All three Saria street rooms use the same native town graphics ($076E=$06).
; The $7F liquid metatile picks palette 1 as each nametable column is drawn.
TownFoulWaterChr6:
.ifdef LINK_MODE
    jmp SceneryChrBase6
.else
    lda #182                ; town-only R3 (bank 6 $40-$7F + ShoutTile_1/2/H/X)
    ldx #$03
    jsr WriteChrReg6
.ifdef WALDO_PORTAL
    lda #>(ArcadeTownChr8 - 1)
    pha
    lda #<(ArcadeTownChr8 - 1)
    pha
    lda #$08
    jmp $FFCC
.else
    dey                     ; Y = $0707 from UpdateSceneryChr6
    bne @not_saria
    ldx #$04
    jsr HopBank9_6
    txa
    beq @not_saria
    jmp SceneryChrWrite6
.endif
@not_saria:
    jmp SceneryChrBase6
.endif

; The trail now always sits behind villagers and enemies
; (DrawEncounterTrailSprites1), so the Saria streets need no tip swap.
.segment "BANK6_PAD"
CheckP6GemOam6:
    lda $0707
    cmp #$04
    bne @done
    lda $056B
    cmp #$06
    bne @done
    jmp CheckP6Room3A_6
@done:
    rts

.segment "BANK6_HAZE"
CheckP6Room3A_6:
    lda $0561
    cmp #$3A
    bne :+
    jmp RunBossMeter4From6
:
    rts

.segment "BANK6"
FinishBossOam6:
    ; Catch VBlank before the ~1k-cycle boss meter / Souls remap pass so
    ; overruns starting inside VBlank do not miss $2002 at NmiRng6's tail.
    bit $2002
    bpl :+
    jsr VblankOverrun6
:
    jsr CaveFireLightHop6
.ifdef WALDO_PORTAL
    jsr DrawWaldoHat6
    lda $0728
    bne RunBossMeter4From6
@chk_p6:
.else
    lda $0728
    bne RunBossMeter4From6
.endif
    jmp CheckP6GemOam6
RunBossMeter4From6:
    ; The bank-4 pass runs after the player and Dark Barba trail edits.
    ; Its mapper return consumes our caller's address on the stack.
    lda #>(DrawBossMeter4-1)
    pha
    lda #<(DrawBossMeter4-1)
    pha
    lda #$04
    jmp $FFCC
.ifdef SOULS_BOSS_METER
.segment "BANK6_HAZE"
CheckSoulsBossIrq6:
.ifdef LINK_MODE
    lda OPT_FLAGS
    and #$08
    beq @clear
.endif
    lda $0728
    beq @clear
    lda VANQ_STATE
    cmp #$02
    bcs @bank2
    lda SOULS_ACTIVE
    beq @done
    jmp SoulsFastIrq6
@bank2:
    jmp SoulsBank2Hop6
@clear:
    sta SOULS_ACTIVE
    sta SOULS_PHASE
    sta VANQ_STATE
@done:
    jmp FinishSetup6

.segment "BANK6_CLOUD"
SoulsBank2Hop6:
    lda #>(CheckBossIrq2-1)
    pha
    lda #<(CheckBossIrq2-1)
    pha
    lda #$02
    jmp $FFCC

.segment "BANK6"
SoulsFastIrq6:
    lda #$D4
    sec
    sbc IRQ_TMP0
    cpy #$02
    bcc :+
    sbc #$01
:   sta IRQ_LINES,y
    lda $FD
    sta IRQ_X,y
    lda $0746
    and #$01
    sta IRQ_CTRL,y
    lda #$0F
    sta IRQ_MASK,y
    iny
    jmp FinishSetup6
.segment "BANK6_HAZE"
CheckCapSoulsHaze6:
    lda SOULS_ACTIVE
    beq @done
    lda SOULS_BG_VALID
    bne @done
    jmp Souls3F00Write6
@done:
    rts
.segment "BANK6"
RestoreSoulsOverrun6:
    jsr RestoreSoulsBg6
    jsr VblankHudReset6
    lda $0726
    bne @done
    lda SOULS_ACTIVE
    beq @chr
    lda $FE
    sta $2001
@chr:
    jmp UpdateSceneryChr6
@done:
    rts
LagSoulsBg6:
    sta $E000
    jsr VblankOverrun6
    jmp SplatSoundDriver6
RestoreSoulsBg6:
    ldx SOULS_BG_DIRTY
    bne @restore
    jmp CheckCapSoulsHaze6
@restore:
    ldx #$00
    stx SOULS_BG_DIRTY
Souls3F00Write6:
    bit $2002
    lda #$3F
    sta $2006
    stx $2006
    ldx SOULS_BG_VALID
    bne @write_bg
    lda $2007
    sta SOULS_SAVED_BG
    inc SOULS_BG_VALID
    bne @hud
@write_bg:
    lda SOULS_SAVED_BG
    sta $2007
@hud:
    jmp VblankHudReset6

.segment "BANK6"
.macro COPY_BOSS_IDX addr
    .local @odd_v, @store_tile, @done
    lda $0200 + addr,x
    sta $6500 + addr,x
    cmp #$F0
    bcs @done
    lda $0201 + addr,x
    lsr
    bcs @odd_v
    sec
    rol
    bcc @store_tile
@odd_v:
    cmp #$7A
    bne :+
    lda #$F8
    sta $6500 + addr,x
    bne @done
:   tay
    lda ($00),y
@store_tile:
    sta $6501 + addr,x
    lda $0202 + addr,x
    sta $6502 + addr,x
    lda $0203 + addr,x
    sta $6503 + addr,x
@done:
.endmacro

; Save $00/$01/X/Y around VblankOverrun6 when caught mid-CopyBossOamShadow6.
.segment "BANK6_OAM"
CopyBossOverrun6:
    lda $00
    pha
    lda $01
    pha
    txa
    pha
    tya
    pha
    jsr VblankOverrun6
    jmp CopyBossOverrunPop6

.segment "PALACE_SHAKE"
CopyBossOverrunPop6:
    pla
    tay
    pla
    tax
    pla
    sta $01
    pla
    sta $00
    rts

.segment "BANK6"
; Combined OAM shadow copy + boss R5 tile remap for bosses 0/1/2/3/4/6 (frames 1+).
; Unrolled 4x in Bank 6 (0 bank swaps, skipping RemapBossSpr1).
CopyBossOamShadow6:
    bit $2002
    bpl :+
    jsr CopyBossOverrun6
:
    lda #<BossEvenRemap6
    ldx #>BossEvenRemap6
    cpy #$02
    bne :+
    lda #<BossRebRemap6
    ldx #>BossRebRemap6
:
    sta $00
    stx $01
    ldx #$00
@loop:
    .repeat 4, i
    COPY_BOSS_IDX i*4
    .endrep
    txa
    clc
    adc #$10
    tax
    beq :+
    cpx #$80
    bne @go_loop
    bit $2002
    bpl @go_loop
    jsr CopyBossOverrun6
@go_loop:
    jmp @loop
:
    lda $02
    cmp #$01
    beq @done_boss
    ldx #$20
@odd_fix:
    lda $6501,x
    cmp $02
    bne :+
    lda #$EF
    sta $6501,x
:   inx
    inx
    inx
    inx
    bne @odd_fix
@done_boss:
.ifdef LINK_MODE
    rts
.else
    jmp HeadColumnFirst6
.endif

BossRebRemap6:
    .byte $00,$02,$04,$06,$C1,$C3,$C5,$C7,$C9,$CB,$CD,$CF,$D1,$D3,$D5,$D7
    .byte $D9,$DB,$DD,$DF,$E1,$E3,$E5,$E7,$30,$32,$34,$36,$38,$3A,$3C,$ED
    .byte $EF,$F1,$F3,$F5,$F7,$F9,$FB,$FD,$DB,$DD,$DF,$E1,$E3,$E5,$E7,$E9
    .byte $60,$62,$64,$66,$68,$6A,$6C,$6E,$70,$72,$74,$76,$78,$7A,$7C,$7E
    .byte $80,$82,$84,$86,$88,$8A,$8C,$8E,$90,$92,$94,$96,$98,$9A,$9C,$E9
    .byte $EB,$ED,$A4,$A6,$A8,$AA,$AC,$AE,$B0,$B2,$B4,$B6,$B8,$BA,$BC,$BE
    .byte $C0,$C2,$C4,$C6,$C8,$CA,$CC,$CE,$D0,$D2,$D4,$D6,$D8,$DA,$DC,$DE
    .byte $E0,$E2,$E4,$E6,$E8,$EA,$EC,$EE,$F0,$F2,$F4,$F6,$F8,$FA,$FC,$FE

.segment "BANK6_CLOUD"
BossEvenRemap6:
    .byte $00,$02,$04,$06,$C1,$C3,$C5,$C7,$C9,$CB,$CD,$CF,$D1,$D3,$D5,$D7
    .byte $D9,$DB,$DD,$DF,$E1,$E3,$E5,$E7,$30,$32,$34,$36,$38,$3A,$3C,$ED
    .byte $EF,$F1,$F3,$F5,$F7,$F9,$FB,$FD,$50,$52,$54,$56,$58,$5A,$5C,$5E
    .byte $60,$62,$64,$66,$68,$6A,$6C,$6E,$70,$72,$74,$76,$78,$7A,$7C,$7E
    .byte $80,$82,$84,$86,$88,$8A,$8C,$8E,$90,$92,$94,$96,$98,$9A,$9C,$E9
    .byte $EB,$ED,$A4,$A6,$A8,$AA,$AC,$AE,$B0,$B2,$B4,$B6,$B8,$BA,$BC,$BE
    .byte $C0,$C2,$C4,$C6,$C8,$CA,$CC,$CE,$D0,$D2,$D4,$D6,$D8,$DA,$DC,$DE
    .byte $E0,$E2,$E4,$E6,$E8,$EA,$EC,$EE,$F0,$F2,$F4,$F6,$F8,$FA,$FC,$FE
.endif
.segment "BANK5_TITLE_PAD"
.export TitleEndHook5
TitleEndHook5:
    lda #>(TitleEndNmi6 - 1)
    pha
    lda #<(TitleEndNmi6 - 1)
    pha
    jmp SwapToBank6
