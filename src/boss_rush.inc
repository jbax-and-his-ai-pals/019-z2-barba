; Boss Rush Palace runtime engine (BANK14).
; Activated by stepping onto the Boss Rush Palace 1 tile above North Castle
; (X=$17, Y=$33, KeyArea $38 -> $056C = $04). Uses SD_ACTIVE = 2.
.include "boss_rush_data.inc"

.segment "BANK14"
.export BrPreWorld14, BrPostWorld14, BrLoadRoom14, BrPitFinish14, BrPitExit14
.export BrHudDraw14, BrFrameTickEntry14, BrVictory14

BrSaveHyruleItems14:
    lda $0600
    sta BR_SAVED_ITEMS_A+0
    lda $0601
    sta BR_SAVED_ITEMS_A+1
    lda $0680
    sta BR_SAVED_ITEMS_A+2
    lda $0681
    sta BR_SAVED_ITEMS_A+3
    lda $06A0
    sta BR_SAVED_ITEMS_A+4
    lda $06A1
    sta BR_SAVED_ITEMS_B+0
    lda $06C0
    sta BR_SAVED_ITEMS_B+1
    lda $06C1
    sta BR_SAVED_ITEMS_B+2
    lda $0793
    sta BR_SAVED_KEYS
    rts

BrRestoreHyruleItems14:
    lda BR_SAVED_ITEMS_A+0
    sta $0600
    lda BR_SAVED_ITEMS_A+1
    sta $0601
    lda BR_SAVED_ITEMS_A+2
    sta $0680
    lda BR_SAVED_ITEMS_A+3
    sta $0681
    lda BR_SAVED_ITEMS_A+4
    sta $06A0
    lda BR_SAVED_ITEMS_B+0
    sta $06A1
    lda BR_SAVED_ITEMS_B+1
    sta $06C0
    lda BR_SAVED_ITEMS_B+2
    sta $06C1
    lda BR_SAVED_KEYS
    sta $0793
    rts

BrResetFloorItems14:
    lda #$FF
    sta $0600
    sta $0601
    sta $0680
    sta $0681
    sta $06A0
    sta $06A1
    sta $06C0
    sta $06C1
    rts

BrUpdateSaveChk14:
    txa
    pha
    lda #$A5
    ldx #SAVE_EXT_END - OPT_FLAGS - 1
@lp:
    eor OPT_FLAGS,x
    dex
    bpl @lp
    sta SAVE_EXT_CHK
    pla
    tax
    rts

; Compute max HP (Y=1) or MP (Y=0) in A = ($0783,y << 5) - 1. Preserves X.
BrMaxMeter14:
    lda $0783,y
    asl
    asl
    asl
    asl
    asl
    sec
    sbc #$01
    rts

; Add A to $0773,y (Y=0 MP, Y=1 HP), capped at BrMaxMeter14. Preserves X.
BrAddMeter14:
    sta BR_TMP0
    jsr BrMaxMeter14
    sta BR_TMP1
    lda $0773,y
    clc
    adc BR_TMP0
    bcs @cap
    cmp BR_TMP1
    bcc @store
@cap:
    lda BR_TMP1
@store:
    sta $0773,y
    rts

BrRefillAll14:
    ldy #$01
    jsr BrMaxMeter14
    sta $0774
    ldy #$00
    jsr BrMaxMeter14
    sta $0773
    rts

; Called from SdPreWorld13 when SD_ACTIVE == 2 or ($0707 >= 3 && $0706 == 0 && $056C == $04).
; Returns via RTS to SdWorldHook7 -> JSR $CD40.
BrPreWorld14:
    lda $0769
    sta BR_TMP2             ; previous PRG bank
    lda BR_STAGE_STEP
    sta BR_TMP3             ; 1 if descending between Boss Rush stages
    lda $0707
    cmp #$03
    bcc @chk_active_exit
    lda SD_ACTIVE
    cmp #$02
    beq @already_active
    lda $0706
    bne @ret
    lda $056C
    cmp #$04                ; KeyArea $38 -> $056C = 4
    bne @ret
    ; Fresh Boss Rush entry from Overworld
    lda #$02
    sta SD_ACTIVE
    lda #$00
    sta BR_STAGE
    sta BR_STAGE_STEP
    sta BR_BOSS_DEAD
    sta BR_BOSS_SEEN
    sta BR_GATE_COL
    sta BR_RUN_FRAMES
    sta BR_RUN_SEC
    sta BR_RUN_MIN
    lda $0706
    sta BR_ENTRY_REGION
    jsr BrSaveHyruleItems14
    jmp @apply_world

@chk_active_exit:
    lda SD_ACTIVE
    cmp #$02
    bne @clear
    lda BR_STAGE_STEP
    bne @step_ok
    jmp @clear              ; exited BR-0 left to Overworld (or File Select)

@already_active:
    lda BR_STAGE_STEP
    bne @step_ok
    lda $056C
    cmp #$04
    bne @clear
@step_ok:
    lda #$00
    sta BR_STAGE_STEP
    jsr BrResetFloorItems14
@apply_world:
    ldx BR_STAGE
    beq @lobby_world
    dex                     ; 0..7
    lda BrBossWorld,x
    sta $0707
    lda BrBossRegion,x
    sta $0706
    sta $070A
@ret:
    rts
@lobby_world:
    lda #$03
    sta $0707
    lda #$00
    sta $0706
    sta $070A
    rts

@clear:
    lda SD_ACTIVE
    cmp #$02
    bne @zero_flags
    jsr BrRestoreHyruleItems14
    lda BR_ENTRY_REGION
    sta $0706
    sta $070A
@zero_flags:
    lda #$00
    sta SD_ACTIVE
    sta BR_STAGE
    sta BR_ROOM_FLAGS
    sta BR_STAGE_STEP
    sta BR_GATE_COL
    sta BR_BOSS_DEAD
    sta BR_BOSS_SEEN
    sta SD_ROOM_FLAGS
    sta SD_DARK_ROOM
    rts

; Write Boss Rush connectivity to $6AFC..$6AFF (1 room per stage: R0).
BrWriteConn14:
    lda #$FC
    sta $6AFC               ; L = exit / sealed
    sta $6AFE               ; U = sealed (no backtracking)
    sta $6AFF               ; R = sealed
    lda BR_STAGE
    cmp #BR_STAGE_COUNT
    bcs @final_conn
    lda #$F8                ; CONN_DESCEND
    bne :+
@final_conn:
    lda #$FC                ; Stage 8 (Dark Barba) has no down elevator
:   sta $6AFD
    rts

; Called from SdPostWorld13 after $CD40 when SD_ACTIVE == 2.
BrPostWorld14:
    jsr BrWriteConn14
    ldx BR_STAGE
    beq @lobby_chr
    dex
    lda BrBossChr,x
    bne @set_chr
@lobby_chr:
    lda #$04
@set_chr:
    sta $070B
    asl
    sta $076E
    lda #$00
    sta $056B               ; clear palace number

    ; Copy 16-byte palette BrPalTable + BR_STAGE * 16 -> $7919..$7998
    lda BR_STAGE
    sta $00
    lda #$00
    sta $01
    .repeat 4
    asl $00
    rol $01
    .endrep
    lda $00
    clc
    adc #<BrPalTable
    sta $00
    lda $01
    adc #>BrPalTable
    sta $01
    ldy #$00
@pal_ent:
    lda ($00),y
    sta $7919,y
    iny
    cpy #$10
    bcc @pal_ent
    ldx #$00
@pal_int:
    txa
    and #$0F
    tay
    lda ($00),y
    sta $7929,x
    inx
    cpx #$70
    bcc @pal_int

    ; Preserve music continuity when staying in same PRG bank (unless music stopped)
    lda BR_TMP3
    beq @after_music
    lda $0769
    cmp BR_TMP2
    bne @after_music
    lda $07FB
    beq @after_music
    lda #$00
    sta $075F
@after_music:
    lda #$00
    sta $0709
    lda #$07
    sta $0736               ; force Side-View Area Load
    rts

; Called from SdLoadRoom13 when SD_ACTIVE == 2.
BrLoadRoom14:
    ; If arriving on BR-0 via Game Over Continue (Game Mode 7 skips SdWorldHook7),
    ; ensure World 3, CHR $04, PRG Bank 4, $6AFC, and Lobby palette are restored.
    lda BR_STAGE
    bne @no_cont_fix
    lda BR_STAGE_STEP
    beq @no_cont_fix
    lda #$00
    sta BR_STAGE_STEP
    sta BR_RUN_FRAMES
    sta BR_RUN_SEC
    sta BR_RUN_MIN
    sta $056B
    lda #$03
    sta $0707
    lda #$04
    sta $0769
    sta $070B
    asl
    sta $076E
    jsr BrWriteConn14
    ldx #$00
@cont_pal:
    txa
    and #$0F
    tay
    lda BrPalTable,y
    sta $7919,x
    inx
    cpx #$80
    bcc @cont_pal
@no_cont_fix:
    lda #$00
    sta BR_BOSS_SEEN
    sta BR_BOSS_DEAD
    sta BR_GATE_COL
    sta SD_DARK_ROOM
    sta $6E3F               ; clear Thunderbird Thunder-hit flag

    lda BR_STAGE
    bne @boss_stage
    ; Stage 0: Boss Rush Lobby
    lda #<BrRoom_br0_lobby
    sta $02
    lda #>BrRoom_br0_lobby
    sta $03
    jsr BrCopyRoom7C00_14
    lda #$01
    sta $7000               ; 0 enemies
    lda #$01                ; FLAG_OUTDOOR_CLOUDS only (exit is open pit)
    sta SD_ROOM_FLAGS
    sta BR_ROOM_FLAGS
    jmp @set_ptrs

@boss_stage:
    tax
    dex                     ; 0..7
    lda BrBossTmplIdx,x
    tay
    lda BrBossTmplLo,y
    sta $02
    lda BrBossTmplHi,y
    sta $03
    jsr BrCopyRoom7C00_14
    ldx BR_STAGE
    dex
    lda #$03
    sta $7000
    lda BrBossSpawnXY,x
    sta $7001
    lda BrBossEnemy,x
    ora #$40                ; Page 1
    sta $7002
    lda BR_STAGE
    cmp #BR_STAGE_COUNT
    bcs @final_flags
    lda #$40                ; FLAG_BOSS_ROOM only (top drop shaft + Page 2 exit pit)
    sta SD_ROOM_FLAGS
    sta BR_ROOM_FLAGS
    lda #37                 ; barrier gate col 37
    sta BR_GATE_COL
    bne @set_ptrs
@final_flags:
    lda #$40                ; FLAG_BOSS_ROOM only (top drop shaft, no exit pit)
    sta SD_ROOM_FLAGS
    sta BR_ROOM_FLAGS

@set_ptrs:
    lda BR_STAGE
    beq @music_ok
    lda $07FB
    ora $075F
    bne @music_ok
    lda #$02
    sta $075F
@music_ok:
    ; Pad $7C00[len..$FF] with $FF so bank7_process_map_data ($C755) cannot
    ; read stale bytes from a longer prior room past $072E (area length).
    ldy $7C00
    beq @pad_done
    lda #$FF
@pad_7c00:
    sta $7C00,y
    iny
    bne @pad_7c00
@pad_done:
    lda #$00
    sta $D4
    lda #$7C
    sta $D5
    lda #$00
    sta $D6
    lda #$70
    sta $D7
    rts

BrCopyRoom7C00_14:
    ldy #$00
    lda ($02),y
    sta BR_TMP1
@lp:
    lda ($02),y
    sta $7C00,y
    iny
    cpy BR_TMP1
    bcc @lp
    rts

; Entered from Bank 0 ($902D) at the end of Mode $0F ($29 >= $E8).
; For Boss Rush (SD_ACTIVE == 2), advances stages via BrPitExit14; otherwise
; performs the vanilla $08/$10 Mode transition and restores SavedPRG ($FFC9).
BrPitFinish14:
    lda SD_ACTIVE
    cmp #$02
    beq BrPitExit14
    lda #$08
    ldy $0707
    beq :+
    lda #$10
:   sta $0736
    jmp $FFC9

; Advances Boss Rush stage from a pit-fall transition ($0704 = 1 top drop-in).
BrPitExit14:
    lda BR_STAGE
    cmp #BR_STAGE_COUNT
    bcs @fallback
    cmp #$00
    bne @between_bosses
    ; Lobby (0) -> Boss 1: reset Boss Rush timer
    sta BR_RUN_FRAMES
    sta BR_RUN_SEC
    sta BR_RUN_MIN
    beq @advance
@between_bosses:
    cmp #$04                ; Halfway Respite after Boss 4 (Carock) -> full heal
    bne @partial_heal
    jsr BrRefillAll14
    lda #$02
    sta $EF                 ; healing chime
    bne @advance
@partial_heal:
    lda #$20                ; +32 HP & +32 MP (2 bars each)
    ldy #$01
    jsr BrAddMeter14
    lda #$20
    ldy #$00
    jsr BrAddMeter14
@advance:
    inc BR_STAGE
    lda #$00                ; entry page 0 (drop shaft at Page 0 cols 7..8)
    sta $3B
    sta $072A
    sta $0561
    sta $FD
    sta $072C
    lda #$01
    sta $0704               ; start at top of screen ($29 = $00) for drop-in
    lda #$70
    sta $4D
    ldx #$04
    stx $075C
    jsr $C690
    lda #$01
    sta $0705
    sta BR_STAGE_STEP
    sta $0726               ; keep screen blanked through Mode 0/7/8/9/A until Side_View_Init
    lda #$00
    sta $0701
    sta $0754
    sta $0757
    sta $073D
    sta $0734
    sta $0735
    sta $0736               ; Game Mode 0 -> SdWorldHook7 -> BrPreWorld14
    jmp $FFC9
@fallback:
    jsr $FFC9
    jmp $CF4C

; Draw "RUSH" (Stage 0) or "BR01".."BR08" at PPU $2055..$2058 once per room.
; Returns to Bank 6 via $FFCC.
BrHudDraw14:
    lda $0726
    bne @ret
    lda $0736
    cmp #$0B
    bne @ret
    lda $0301
    ora $0725
    bne @ret
    lda BR_STAGE
    bne @draw_stage
    lda #$EB                ; 'R'
    sta $0305
    lda #$EE                ; 'U'
    sta $0306
    lda #$EC                ; 'S'
    sta $0307
    lda #$E1                ; 'H'
    sta $0308
    bne @commit
@draw_stage:
    lda #$DB                ; 'B'
    sta $0305
    lda #$EB                ; 'R'
    sta $0306
    lda #$D0                ; '0'
    sta $0307
    lda BR_STAGE
    ora #$D0                ; '1'..'8'
    sta $0308
@commit:
    lda #$20
    sta $0302
    lda #$55
    sta $0303
    lda #$04
    sta $0304
    lda #$FF
    sta $0309
    lda #$07
    sta $0301
    lda #$01
    sta SD_HUD_DRAWN
@ret:
    lda #$06
    jmp $FFCC

; Called from SdFrameTick13 when SD_ACTIVE == 2 (runs every 2 frames via Phase1FxHop0).
BrFrameTickEntry14:
    jsr BrFrameTick14
    lda #$0A
    jmp $FFCC

BrFrameTick14:
    lda BR_STAGE
    bne :+
    rts
:   ; Retry deferred PPU gate shatter if buffer was busy
    lda BR_GATE_COL
    bpl :+
    and #$7F
    jsr BrShatterGatePpu14
:   ; Tick Boss Rush timer during active combat/movement (freeze on Vanquished/clear)
    lda VANQ_STATE
    ora BR_BOSS_DEAD
    bne @skip_timer
    lda BR_STAGE
    cmp #BR_STAGE_COUNT
    bcc @tick_timer
    lda $63
    cmp #$05
    bcs @skip_timer
@tick_timer:
    lda BR_RUN_FRAMES
    clc
    adc #$02
    cmp #60
    bcc @st_fr
    sbc #60
    sta BR_RUN_FRAMES
    inc BR_RUN_SEC
    lda BR_RUN_SEC
    cmp #60
    bcc @skip_timer
    lda #$00
    sta BR_RUN_SEC
    lda BR_RUN_MIN
    cmp #99
    bcs @clamp_max
    inc BR_RUN_MIN
    bne @skip_timer
@clamp_max:
    lda #59
    sta BR_RUN_SEC
    lda #58
@st_fr:
    sta BR_RUN_FRAMES
@skip_timer:
    ; Prevent knockback across left camera-lock boundary ($3B < $072A) wrapping $CC >= $E8
    lda $0728
    beq @no_clamp
    lda $3B
    cmp $072A
    bcs @no_clamp
    lda $072A
    sta $3B
    lda #$08
    sta $4D
@no_clamp:
    ; Stage 8 (Dark Barba) ends via StatDarkBarba7 -> BrVictory14
    lda BR_STAGE
    cmp #BR_STAGE_COUNT
    bcc :+
    rts
:   lda BR_BOSS_DEAD
    bne @boss_already_dead

    ; Scan slots 0..5 for an active boss (ignoring pickups/doors & riderless horse)
    lda #$00
    sta BR_TMP0             ; active boss found flag
    ldx #$05
@scan_lp:
    lda $B6,x
    cmp #$01
    bne @scan_next
    lda $A1,x
    cmp #$03
    bcc @scan_next          ; skip $00..$02
    cmp #$20
    bne @is_boss
    lda $81,x
    bne @scan_next          ; Rebonack's riderless horse is not the boss
@is_boss:
    inc BR_TMP0
    lda BR_BOSS_SEEN
    bne @tb_chk_vuln
    lda #$01
    sta BR_BOSS_SEEN
    ; Stage 7 (Thunderbird): if player does not own Thunder ($0782 == 0), start HP at $BF
    ; so Thunderbird is still vulnerable without softlocking.
    lda BR_STAGE
    cmp #$07
    bne @scan_next
    lda $0782
    bne @tb_chk_vuln
    lda #$BF
    sta $C2,x
@tb_chk_vuln:
    lda BR_STAGE
    cmp #$07
    bne @scan_next
    lda $C2,x
    cmp #$C0
    bcs @scan_next
    ; Allow Barba breath to hurt Thunderbird ($6DF9+$22) once shield (< $C0 HP) is broken.
    lda $6E1B
    and #$DF
    sta $6E1B
@scan_next:
    dex
    bpl @scan_lp

    lda BR_BOSS_SEEN
    beq @ret_tick
    lda BR_TMP0
    beq :+
@ret_tick:
    rts
:   ; Boss died! Retire corpse slots immediately (so LB20D cannot restart boss
    ; music on the next odd frame), unlock camera, resume palace music & shatter gate.
    lda #$01
    sta BR_BOSS_DEAD
    jsr @horse_chk
    lda #$00
    sta $0728
    lda #$02
    sta $EB
    jmp BrShatterGate14

@boss_already_dead:
    lda #$00
    sta $0728
@horse_chk:
    ldx #$05
@horse_lp:
    lda $B6,x
    beq @horse_next
    ldy $A1,x
    cmp #$02
    bcs @retire_slot        ; suppress LDCF5 boss-death Slot-0 RAM stomp
    cpy #$20
    bne @horse_next
    lda $81,x
    beq @horse_next
@retire_slot:
    lda #$00
    sta $B6,x
@horse_next:
    dex
    bpl @horse_lp
@done:
    rts

; Shatter 3-high barrier at BR_GATE_COL (col 37) in $6000 and PPU nametable.
BrShatterGate14:
    lda BR_GATE_COL
    bne :+
    rts
:   pha
    lsr
    lsr
    lsr
    lsr
    tay
    lda BrPageBaseLo,y
    sta $00
    lda BrPageBaseHi,y
    sta $01
    pla
    pha
    and #$0F
    ora #$80                ; row 8
    tay
    lda #$42                ; palace interior wall ($68/$69)
    sta ($00),y
    tya
    clc
    adc #$10                ; row 9
    tay
    lda #$42
    sta ($00),y
    tya
    clc
    adc #$10                ; row 10
    tay
    lda #$42
    sta ($00),y
    lda #$08
    sta $EF
    pla
BrShatterGatePpu14:
    sta BR_TMP0
    lda $0301
    ora $0725
    beq @do_ppu
    lda BR_TMP0
    ora #$80
    sta BR_GATE_COL
    rts
@do_ppu:
    lda BR_TMP0
    and #$10
    beq :+
    lda #$24
    .byte $2C
:   lda #$20
    sta BR_TMP1
    lda BR_TMP0
    and #$0F
    asl
    sta BR_TMP2
    ldy #$00
    lda #20
    sta BR_TMP3
@ppu_row:
    lda BR_TMP3
    lsr
    lsr
    lsr
    ora BR_TMP1
    sta $0363,y
    iny
    lda BR_TMP3
    asl
    asl
    asl
    asl
    asl
    ora BR_TMP2
    sta $0363,y
    iny
    lda #$02
    sta $0363,y
    iny
    lda BR_TMP3
    and #$01
    ora #$68
    sta $0363,y
    iny
    eor #$01
    sta $0363,y
    iny
    inc BR_TMP3
    lda BR_TMP3
    cmp #26
    bcc @ppu_row
    ; Update the 2 affected PPU attribute bytes (Attr row 5 = rows 8..9, Attr row 6 = rows 10..11)
    lda BR_TMP0
    lsr
    lsr
    lsr
    lsr
    tax
    lda BrPageBaseLo,x
    sta $00
    lda BrPageBaseHi,x
    sta $01
    lda BR_TMP1
    clc
    adc #$03
    sta BR_TMP1             ; attr_hi ($23 or $27)
    lda BR_TMP0
    and #$0E
    sta BR_TMP2             ; c_even (0, 2, ..., 14)
    lsr
    sta BR_TMP3             ; attr_col (0..7)
    lda BR_TMP1
    sta $0363,y
    iny
    lda #$E8
    clc
    adc BR_TMP3
    sta $0363,y
    iny
    lda #$01
    sta $0363,y
    iny
    lda #$80
    ora BR_TMP2
    jsr BrGateAttrByte14
    sta $0363,y
    iny
    lda BR_TMP1
    sta $0363,y
    iny
    lda #$F0
    clc
    adc BR_TMP3
    sta $0363,y
    iny
    lda #$01
    sta $0363,y
    iny
    lda #$A0
    ora BR_TMP2
    jsr BrGateAttrByte14
    sta $0363,y
    iny
    lda #$FF
    sta $0363,y
    sty $0362
    lda #$01
    sta $0725
    lda #$00
    sta BR_GATE_COL
    rts

; Pack 32x32 attribute byte from ($00/$01) at TL offset A = (top_row<<4)|c_even.
; Preserves Y. Clobbers X, BR_TMP0.
BrGateAttrByte14:
    tax
    tya
    pha
    txa
    tay
    lda ($00),y             ; TL
    and #$C0
    lsr
    lsr
    sta BR_TMP0
    iny
    lda ($00),y             ; TR
    and #$C0
    ora BR_TMP0
    lsr
    lsr
    sta BR_TMP0
    tya
    clc
    adc #$0F
    tay
    lda ($00),y             ; BL
    and #$C0
    ora BR_TMP0
    lsr
    lsr
    sta BR_TMP0
    iny
    lda ($00),y             ; BR
    and #$C0
    ora BR_TMP0
    tax
    pla
    tay
    txa
    rts

BrPageBaseLo: .byte $00, $D0, $A0, $70
BrPageBaseHi: .byte $60, $60, $61, $62

; Entered from StatDarkBarba7 when SD_ACTIVE == 2 (Dark Barba defeated in Stage 8).
; Records Boss Rush clear + best time, refills HP/MP, restores Hyrule state,
; and returns cleanly to West Hyrule Overworld at ($17, $33).
BrVictory14:
    lda BOSS_RUSH_FLAGS
    ora #$01
    sta BOSS_RUSH_FLAGS
    inc BOSS_RUSH_TIMES+3
    bne :+
    dec BOSS_RUSH_TIMES+3
:   lda BOSS_RUSH_TIMES+0
    ora BOSS_RUSH_TIMES+1
    ora BOSS_RUSH_TIMES+2
    beq @save_best
    lda BR_RUN_MIN
    cmp BOSS_RUSH_TIMES+0
    bcc @save_best
    bne @time_done
    lda BR_RUN_SEC
    cmp BOSS_RUSH_TIMES+1
    bcc @save_best
    bne @time_done
    lda BR_RUN_FRAMES
    cmp BOSS_RUSH_TIMES+2
    bcs @time_done
@save_best:
    lda BR_RUN_MIN
    sta BOSS_RUSH_TIMES+0
    lda BR_RUN_SEC
    sta BOSS_RUSH_TIMES+1
    lda BR_RUN_FRAMES
    sta BOSS_RUSH_TIMES+2
@time_done:
    jsr BrUpdateSaveChk14
    jsr BrRefillAll14
    jsr BrRestoreHyruleItems14
    lda BR_ENTRY_REGION
    sta $0706
    sta $070A

    lda #$00
    sta SD_ACTIVE
    sta BR_STAGE
    sta BR_ROOM_FLAGS
    sta BR_STAGE_STEP
    sta BR_GATE_COL
    sta BR_BOSS_DEAD
    sta BR_BOSS_SEEN
    sta SD_ROOM_FLAGS
    sta SD_DARK_ROOM
    sta $0728
    sta $DE
    sta $074B
    sta $0751
    sta $056C
    sta $056B
    sta $B6
    sta $073D
    sta $0707
    sta $0736
    sta $2001

    lda #$01
    sta $0709
    sta $075F
    sta $076C
    sta $0726
    lda #$38
    sta $0748

    jsr $D24C               ; remove all sprites
    jsr $D03D               ; mute music
    jmp $FFC9               ; restore Bank 5 and return from enemy update
