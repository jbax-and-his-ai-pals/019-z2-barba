; Versioned Post-2.0 Save Block ($6840-$689F, 96 bytes) init & checksum helpers.
; Header: $6840='B', $6841='3', $6842=VER ($01), $6843=CHK ($A5 ^ xor($6844..$689F)).

SAVE_EXT_M0   = $42     ; 'B'
SAVE_EXT_M1   = $33     ; '3'
SAVE_EXT_V1   = $01
SAVE_EXT_SEED = $A5
SAVE_EXT_PAYLOAD_LEN = SAVE_EXT_END - OPT_FLAGS ; 92 bytes ($6844..$689F)

.export SaveExtCheck6, SaveExtInit12, SaveExtChecksum12, SaveExtVerify12, PalaceContinueCheck12
.export ApplyBarbaPalRoom12, ApplyBarbaPalScales12, LoadBarbaPalCols12, RecordPalaceSplit12
.export ResolveBarbaPalIdx12, ApplyBarbaPalSideView12, QueueBarbaPal0302_12, AppendFileSelectPal12
.export PalDispatch12
.ifndef LINK_MODE
.export ApplyBarbaPalStar12
.endif
.export HudSpeedTimer12
.export BarbaPalC1, BarbaPalC2, BarbaPalC3

.segment "BANK6"

; Fast VBlank check (~18 cycles when valid): if header != "B3\x01", initialize in BANK12.
SaveExtCheck6:
    lda SAVE_EXT_MAGIC0
    cmp #SAVE_EXT_M0
    bne @init
    lda SAVE_EXT_MAGIC1
    cmp #SAVE_EXT_M1
    bne @init
    lda SAVE_EXT_VER
    cmp #SAVE_EXT_V1
    bne @init
    rts
@init:
    lda #>(SaveExtInit12 - 1)
    pha
    lda #<(SaveExtInit12 - 1)
    pha
    lda #$0C
    jmp $FFCC

.segment "BANK12"

; Zeroes $6844..$689F, writes "B3\x01" + checksum, and returns to Bank 6.
SaveExtInit12:
    ldx #SAVE_EXT_PAYLOAD_LEN - 1
    lda #$00
@clr:
    sta OPT_FLAGS,x
    dex
    bpl @clr
    lda #SAVE_EXT_M0
    sta SAVE_EXT_MAGIC0
    lda #SAVE_EXT_M1
    sta SAVE_EXT_MAGIC1
    lda #SAVE_EXT_V1
    sta SAVE_EXT_VER
.ifdef LINK_MODE
    lda #$09                ; Palace Continues ON ($01), Timer OFF ($02), Boss Bar SOULS ($08)
.else
    lda #$0D                ; Palace Continues ON ($01), Quick-Swap ON ($04), Sampled Roar ON ($08), Timer OFF
.endif
    sta OPT_FLAGS
    lda #$FF                ; All 7 curated palettes + Shuffle unlocked for now
    sta PALETTE_UNLOCK_MASK
    sta HUD_TMR_LAST_SEC
    lda #$00
    sta HUD_TMR_DRAWN
    jsr SaveExtChecksum12
    sta SAVE_EXT_CHK
    lda #$06
    jmp $FFCC

; Compute A = $A5 ^ xor($6844..$689F). Clobbers A, X.
SaveExtChecksum12:
    lda #SAVE_EXT_SEED
    ldx #SAVE_EXT_PAYLOAD_LEN - 1
@loop:
    eor OPT_FLAGS,x
    dex
    bpl @loop
    rts

; Verify magic, version, and checksum. Returns Z=1 (A=0) if valid, Z=0 (A=1) if invalid.
SaveExtVerify12:
    lda SAVE_EXT_MAGIC0
    cmp #SAVE_EXT_M0
    bne @bad
    lda SAVE_EXT_MAGIC1
    cmp #SAVE_EXT_M1
    bne @bad
    lda SAVE_EXT_VER
    cmp #SAVE_EXT_V1
    bne @bad
    jsr SaveExtChecksum12
    cmp SAVE_EXT_CHK
    bne @bad
    lda #$00
    rts
@bad:
    lda #$01
    rts

; #13 Palace-entrance continues: called via FarCall0 from $CAD0 on Game Over -> Continue.
; Great Palace ($0F) always restarts at entrance ($00). Other palaces ($0707 >= 3) restart at
; their own entrance room when OPT_FLAGS bit 0 is set; otherwise restart at North Castle.
PalaceContinueCheck12:
    jsr $CF30
    cmp #$0F
    beq @gp
    lda OPT_FLAGS
    and #$01
    bne :+
    jmp @castle
:   lda SD_ACTIVE
    beq @vanilla_cont
    cmp #$02
    beq @br_cont
    bne @sd_cont
@vanilla_cont:
    lda $0707
    cmp #$03
    bcc @castle
    ldx $056B
    dex
    cpx #$07
    bcs @castle
    lda PalaceEntranceRoom12,x
    bpl @palace_set
@br_cont:
    lda #$00
    sta BR_STAGE
    sta BR_RUN_FRAMES
    sta BR_RUN_SEC
    sta BR_RUN_MIN
    lda #$01
    sta BR_STAGE_STEP
    lda #$03
    sta $0707
    lda BR_ENTRY_REGION
    sta $0706
    sta $070A
    lda #$00
    beq @palace_set
@sd_cont:
    lda #$00
    sta SD_FLOOR
    sta SD_RUN_BOONS
    lda #$01
    sta SD_PURE_RUN
    sta SD_FLOOR_STEP
    lda #$03
    sta $0707
    lda SD_ENTRY_REGION
    sta $0706
    sta $070A
    lda #$00
    beq @palace_set
@gp:
    lda #$00
@palace_set:
    sta $0561
    jsr $C358               ; reset lives to 3, INC $0760, INC $076C
    lda #$00
    sta $0701               ; facing direction
    sta $075C               ; entry page 0
    sta $0704               ; clear elevator flag
    lda #$01
    sta $076C               ; restart in current palace room
    lda #$02
    sta $075F               ; palace music
    bne @ret0
@castle:
    lda #$00
    sta $076C               ; restart at North Castle
    lda #$01
    sta $075F               ; overworld/castle music
@ret0:
    lda #>(PalaceContinueDone0 - 1)
    pha
    lda #<(PalaceContinueDone0 - 1)
    pha
    lda #$00
    jmp $FFCC

PalaceEntranceRoom12:
    .byte $00, $0E, $00, $0F, $23, $24, $00 ; P1..P6, GP

.ifdef LINK_MODE
; Curated Link tunic palettes (0..6) + 3 Superdungeon milestone palettes (8..10):
; Classic Green, Blue Ring, Red Ring, Gold, Purple, White, Shadow, (7=Shuffle), Abyssal, Astral, VoidGold.
BarbaPalC1: .byte $18, $18, $18, $18, $18, $00, $0F, $18, $0F, $02, $0F
BarbaPalC2: .byte $36, $36, $36, $36, $36, $36, $10, $36, $36, $36, $36
BarbaPalC3: .byte $2A, $21, $16, $27, $24, $30, $00, $2A, $14, $3C, $28
.else
; Curated Barba dragon palettes (0..6) + 3 Superdungeon milestone palettes (8..10):
; Classic, Ember, Obsidian, Emerald, Gold, Frost, Royal, (7=Shuffle), Abyssal, Astral, VoidGold.
BarbaPalC1: .byte $16, $06, $0F, $0A, $07, $01, $04, $16, $0F, $02, $0F
BarbaPalC2: .byte $27, $16, $00, $1A, $27, $21, $14, $27, $04, $21, $27
BarbaPalC3: .byte $30, $28, $26, $39, $38, $31, $34, $30, $34, $3C, $38
.endif

; Resolve effective palette index X (0..6 or 8..10) from PALETTE_SEL ($6845).
; Returns X = index, A = PALETTE_SEL (0 if SAVE_EXT not initialized).
ResolveBarbaPalIdx12:
    lda SAVE_EXT_MAGIC0
    cmp #SAVE_EXT_M0
    bne @classic
    lda SAVE_EXT_MAGIC1
    cmp #SAVE_EXT_M1
    bne @classic
    lda SAVE_EXT_VER
    cmp #SAVE_EXT_V1
    bne @classic
    lda PALETTE_SEL
    and #$0F
    cmp #11
    bcs @classic
    cmp #$07
    bne @use_x
    lda PAL_CUSTOM_IDX
    and #$07
    cmp #$07
    bcc @use_x
@classic:
    lda #$00
    tax
    rts
@use_x:
    tax
    lda PALETTE_SEL
    rts

; Roll a new random palette index into PAL_CUSTOM_IDX when SHUFFLE (7) is selected.
RollBarbaShuffle12:
    lda SAVE_EXT_MAGIC0
    cmp #SAVE_EXT_M0
    bne @rts
    lda SAVE_EXT_MAGIC1
    cmp #SAVE_EXT_M1
    bne @rts
    lda SAVE_EXT_VER
    cmp #SAVE_EXT_V1
    bne @rts
    lda PALETTE_SEL
    and #$07
    cmp #$07
    bne @rts
    lda $051A
    eor $12
    eor $0561
    and #$07
    cmp #$07
    bcc :+
    lda #$00
:   sta PAL_CUSTOM_IDX
@rts:
    rts

; Resolve effective palette index X (0..6) from PALETTE_SEL ($6845), write $69D2/$69D8/$69DE.
; Returns X = index (0..6), A = BarbaPalC3,x.
LoadBarbaPalCols12:
    jsr ResolveBarbaPalIdx12
    lda BarbaPalC1,x
    sta $69D2
    lda BarbaPalC2,x
    sta $69D8
.ifdef LINK_MODE
    lda $070F
    bne @skip_c3
.endif
    lda BarbaPalC3,x
    sta $69DE
@skip_c3:
    rts

; Side-view palette macro hook (called from SideViewPalHook7 at end of $D05B).
; Updates $69D2/$69D8/$69DE and overrides $0316..$0318 unless in an unlit dark grotto ($00 == #$40).
ApplyBarbaPalSideView12:
    jsr RollBarbaShuffle12
    jsr LoadBarbaPalCols12
    lda SD_ACTIVE
    beq :+
    lda $0785
    bne @apply_barba
    lda SD_DARK_ROOM
    bne @done
:   lda $00
    cmp #$40
    beq @done
@apply_barba:
    lda BarbaPalC1,x
    sta $0316
    lda BarbaPalC2,x
    sta $0317
.ifdef LINK_MODE
    lda $070F
    bne @done
.endif
    lda BarbaPalC3,x
    sta $0318
@done:
    rts

; Side-view room init palette hook (called from ArcadeSideViewInitFull2 in Bank 1).
ApplyBarbaPalRoom12:
    jsr LoadBarbaPalCols12
    jmp $FFC5

; Scales expiry palette restore (called from ScalesTick in Bank 6).
ApplyBarbaPalScales12:
    jsr LoadBarbaPalCols12
    lda $074B
    bne :+
    inc $074B
:   lda #$06
    jmp $FFCC

; Queue $3F11..$3F13 in PPU macro buffer $0302..$0308 and clear PAL_DIRTY.
QueueBarbaPal0302_12:
    lda SD_ACTIVE
    beq :+
    lda SD_DARK_ROOM
    beq :+
    lda $0785
    beq @skip_dark
:   jsr LoadBarbaPalCols12
    lda #$3F
    sta $0302
    lda #$11
    sta $0303
    lda #$03
    sta $0304
    lda BarbaPalC1,x
    sta $0305
    lda BarbaPalC2,x
    sta $0306
    lda BarbaPalC3,x
    sta $0307
    lda #$FF
    sta $0308
    lda #$06
    sta $0301
@skip_dark:
    lda #$00
    sta PAL_DIRTY
    rts

; Shared BANK12 dispatcher for BANK7_EXT trampolines (A on stack: 0=SideView, 1=Unblank, 2=FileSelect).
PalDispatch12:
    pla
    beq @side_view
    cmp #$01
    beq @unblank
    jsr AppendFileSelectPal12
    lda #>($B41D - 1)
    pha
    lda #<($B41D - 1)
    pha
    lda #$05
    jmp $FFCC
@unblank:
    jsr QueueBarbaPal0302_12
    lda #>($C72D - 1)
    pha
    lda #<($C72D - 1)
    pha
    jmp $FFC5
@side_view:
    jsr ApplyBarbaPalSideView12
    jmp $FFC9

.ifndef LINK_MODE
; STAR expiry palette restore (called from @star_expire in Bank 1).
ApplyBarbaPalStar12:
    jsr LoadBarbaPalCols12
    lda $074B
    bne :+
    inc $074B
:   lda ARCADE_ACTIVE_LO
    and #$EF
    sta ARCADE_ACTIVE_LO
    lda #>(StarPalRet1 - 1)
    pha
    lda #<(StarPalRet1 - 1)
    pha
    lda #$01
    jmp $FFCC
.endif

; File Select / Register / Eliminate palette append (called from FileSelectPalHook7 at $B25E).
AppendFileSelectPal12:
    jsr ResolveBarbaPalIdx12
    lda #$3F
    sta $7FA5
    lda #$11
    sta $7FA6
    lda #$03
    sta $7FA7
    lda BarbaPalC1,x
    sta $7FA8
    lda BarbaPalC2,x
    sta $7FA9
    lda BarbaPalC3,x
    sta $7FAA
    lda #$FF
    sta $7FAB
    rts

; Record Palace 1..6 crystal split into PALACE_SPLITS ($685A..$6865) [sec, total_min].
; Called from RoarGemEnd @finish in Bank 4; returns to Bank 4.
RecordPalaceSplit12:
    lda $056B
    beq @ret4
    cmp #$07
    bcs @ret4
    sec
    sbc #$01
    asl
    tax
    lda PALACE_SPLITS,x
    ora PALACE_SPLITS+1,x
    bne @ret4
    ; total_min = min(254, hr*60 + min)
    lda SPEEDRUN_FRAMES+2
    ldy SPEEDRUN_FRAMES+3
    beq @min_ok
@hr_loop:
    clc
    adc #60
    bcs @cap_min
    cmp #254
    bcs @cap_min
    dey
    bne @hr_loop
    beq @min_ok
@cap_min:
    lda #254
@min_ok:
    sta PALACE_SPLITS+1,x
    lda SPEEDRUN_FRAMES+1
    bne @store_sec
    lda PALACE_SPLITS+1,x
    bne @store_sec
    lda #$01                ; mark recorded even if < 1s
@store_sec:
    sta PALACE_SPLITS,x
    jsr SaveExtChecksum12
    sta SAVE_EXT_CHK
@ret4:
    lda #$04
    jmp $FFCC

; Queue PPU buffer 0 packet ($2037, 8 tiles: HH.MM.SS or 8x $F4) for the side-view HUD timer.
; Called from NmiRng6 via HudTimerHop6; returns to Bank 6.
HudSpeedTimer12:
    lda SPEEDRUN_FRAMES
    cmp #60
    bcc @chk_hud
    lda #$00
    sta SPEEDRUN_FRAMES
    inc SPEEDRUN_FRAMES+1
    lda SPEEDRUN_FRAMES+1
    cmp #60
    bcc @chk_hud
    lda #$00
    sta SPEEDRUN_FRAMES+1
    inc SPEEDRUN_FRAMES+2
    lda SPEEDRUN_FRAMES+2
    cmp #60
    bcc @chk_hud
    lda #$00
    sta SPEEDRUN_FRAMES+2
    lda SPEEDRUN_FRAMES+3
    cmp #99
    bcs @chk_hud
    inc SPEEDRUN_FRAMES+3
@chk_hud:
    lda $0736
    cmp #$0B
    bne @ret6_near
    lda OPT_FLAGS
    and #$02
    bne @chk_buf
    lda HUD_TMR_DRAWN
    beq @ret6_near
@chk_buf:
    lda $0301
    ora $0725
    bne @ret6_near
.ifdef WALDO_PORTAL
    lda $0707
    cmp #$01
    bne @not_arcade
    lda $056B
    bne @not_arcade
    lda $0561
    cmp #$1C
    beq @ret6_near
    cmp #$2A
    bne @not_arcade
@ret6_near:
    jmp @ret6
@not_arcade:
.else
    beq @not_arcade
@ret6_near:
    jmp @ret6
@not_arcade:
.endif
    lda #$20
    sta $0302
    lda #$37
    sta $0303
    lda #$08
    sta $0304
    ldx #$03
    lda OPT_FLAGS
    and #$02
    beq @erase
    lda SPEEDRUN_FRAMES+3
    jsr HudDec2_12
    lda #$CF                ; '.'
    sta $0302,x
    inx
    lda SPEEDRUN_FRAMES+2
    jsr HudDec2_12
    lda #$CF                ; '.'
    sta $0302,x
    inx
    lda SPEEDRUN_FRAMES+1
    sta HUD_TMR_LAST_SEC
    jsr HudDec2_12
    lda #$01
    sta HUD_TMR_DRAWN
    bne @commit
@erase:
    lda #$F4
@erase_lp:
    sta $0302,x
    inx
    cpx #$0B
    bcc @erase_lp
    lda #$00
    sta HUD_TMR_DRAWN
    lda #$FF
    sta HUD_TMR_LAST_SEC
@commit:
    lda #$FF
    sta $030D
    lda #$0B
    sta $0301
@ret6:
    lda #$06
    jmp $FFCC

; Emit A (0..99) as 2 digit tiles ($D0..$D9) into $0302,X. Advances X by 2.
HudDec2_12:
    ldy #$D0
:   cmp #10
    bcc :+
    sbc #10
    iny
    bne :-
:   pha
    tya
    sta $0302,x
    inx
    pla
    ora #$D0
    sta $0302,x
    inx
    rts
