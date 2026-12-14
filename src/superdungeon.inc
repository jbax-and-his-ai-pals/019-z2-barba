; Superdungeon runtime engine (BANK13) and fixed-bank hooks (BANK7_EXT).
.include "superdungeon_data.inc"
.include "superdungeon_gen.inc"

.segment "BANK7_EXT"
.export SdWorldHook7, SdRoomHook7, SdElevDir7, SdElevExitHook7

; Replaces Game Mode 0 pointer ($C2EC).
SdWorldHook7:
    lda #$0D
    jsr $FFCC               ; switch to BANK13
    jsr SdPreWorld13
    jsr $CD40               ; vanilla bank7_code18
    lda SD_ACTIVE
    beq @done
    lda #$0D
    jsr $FFCC
    jsr SdPostWorld13
    jmp $FFC9               ; SwapToSavedPRG (Bank 4/5) and RTS
@done:
    rts

; Replaces LDA $075A at $C53A inside bank7_code13.
SdRoomHook7:
    lda SD_ACTIVE
    beq @orig
    lda #$0D
    jsr $FFCC
    jsr SdLoadRoom13
    jsr $FFC9               ; restore Bank 4/5 before $C568 builds room geometry
@orig:
    lda $075A
    rts

; Replaces LDA $0743 at $D8D3 inside bank7_Enemy_Routines1_Elevator (must preserve X).
SdElevDir7:
    lda SD_ACTIVE
    beq @orig
    lda #$0D
    jsr $FFCC
    jsr SdElevDir13
    jsr $FFC9               ; restore Bank 4/5 (preserves X)
@orig:
    lda $0743
    rts

; Replaces Game Mode $13 pointer ($44 C6) at $C312.
SdElevExitHook7:
    lda SD_ACTIVE
    beq @vanilla
    lda #$0D
    jsr $FFCC               ; switch to BANK13
    jmp SdElevExit13
@vanilla:
    jmp $C644

.segment "BANK0"
.export SdColAttr0
; Replaces JSR $FED0 at Bank 0 $9AFD. Fixes dark-room BG3 attributes in $0471..$0477.
SdColAttr0:
    jsr $FED0               ; native tile + attribute column pack (returns in Bank 0)
    lda SD_DARK_ROOM
    beq @done
    lda #>(SdFixColAttr12 - 1)
    pha
    lda #<(SdFixColAttr12 - 1)
    pha
    lda #$0C
    jmp $FFCC               ; switch to BANK12 -> SdFixColAttr12 -> jmp $FFC5
@done:
    rts

.segment "BANK13"
.export SdHudDraw13, SdFrameTick13, SdBossDrop13, ScrollDecide13

; Save the 8 Hyrule item bytes ($0600/$0680/$06A0/$06C0 +0/+1) and $0793 Keys.
SdSaveHyruleItems13:
    lda $0600
    sta SD_SAVED_ITEMS+0
    lda $0601
    sta SD_SAVED_ITEMS+1
    lda $0680
    sta SD_SAVED_ITEMS+2
    lda $0681
    sta SD_SAVED_ITEMS+3
    lda $06A0
    sta SD_SAVED_ITEMS+4
    lda $06A1
    sta SD_SAVED_ITEMS+5
    lda $06C0
    sta SD_SAVED_ITEMS+6
    lda $06C1
    sta SD_SAVED_ITEMS+7
    lda $0793
    sta SD_SAVED_KEYS
    rts

SdRestoreHyruleItems13:
    lda SD_SAVED_ITEMS+0
    sta $0600
    lda SD_SAVED_ITEMS+1
    sta $0601
    lda SD_SAVED_ITEMS+2
    sta $0680
    lda SD_SAVED_ITEMS+3
    sta $0681
    lda SD_SAVED_ITEMS+4
    sta $06A0
    lda SD_SAVED_ITEMS+5
    sta $06A1
    lda SD_SAVED_ITEMS+6
    sta $06C0
    lda SD_SAVED_ITEMS+7
    sta $06C1
    lda SD_SAVED_KEYS
    sta $0793
    rts

SdResetFloorItems13:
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

; Recompute SAVE_EXT_CHK ($6843) = $A5 ^ xor($6844..$689F). Preserves X.
SdUpdateSaveChk13:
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

; Roll a fresh 16-bit SD_RUN_SEED from native PRNG + frame counter.
SdRollRunSeed13:
    lda $051A
    eor $12
    sta SD_RUN_SEED_LO
    lda $051B
    eor $051C
    eor #$5A
    sta SD_RUN_SEED_HI
    ora SD_RUN_SEED_LO
    bne :+
    lda #$A5
    sta SD_RUN_SEED_LO
:   rts

; Called before vanilla bank7_code18 ($CD40).
SdPreWorld13:
    lda SD_ACTIVE
    cmp #$02
    beq @to_br_pre
    lda $0707
    cmp #$03
    bcc :+
    lda SD_ACTIVE
    bne :+
    lda $0706
    bne :+
    lda $056C
    cmp #$04                ; KeyArea $38 (Boss Rush)
    bne :+
@to_br_pre:
    lda #>(BrPreWorld14 - 1)
    pha
    lda #<(BrPreWorld14 - 1)
    pha
    lda #$0E
    jmp $FFCC
:   lda $0769
    sta SD_TMP2             ; previous PRG bank (for music continuity check)
    lda SD_FLOOR_STEP
    sta SD_TMP3             ; 1 if stepping between Superdungeon floors
    lda $0707
    cmp #$03
    bcc @chk_active_exit
    lda SD_ACTIVE
    bne @already_active
    lda $0706
    bne @ret                ; temp entrance is West Hyrule ($0706 == 0)
    lda $056C
    cmp #$03                ; KeyArea $37 -> $056C = 3
    bne @ret
    ; Fresh Superdungeon entry from Overworld
    lda #$01
    sta SD_ACTIVE
    sta SD_START_FLOOR
    sta SD_PURE_RUN
    lda #$00
    sta SD_FLOOR
    sta SD_RUN_BOONS
    lda $0706
    sta SD_ENTRY_REGION
    jsr SdRollRunSeed13
    jsr SdSaveHyruleItems13
    jmp @apply_world

@chk_active_exit:
    lda SD_ACTIVE
    beq @clear
    lda SD_FLOOR_STEP
    bne @step_ok
    jmp @clear              ; exited FL-0 left to Overworld

@already_active:
    lda SD_FLOOR_STEP
    bne @step_ok
    lda $056C
    cmp #$03
    bne @clear
@step_ok:
    lda #$00
    sta SD_FLOOR_STEP
    jsr SdResetFloorItems13
@apply_world:
    jsr SdComputeFloor13
    lda SD_FLOOR_WORLD
    sta $0707
    lda SD_FLOOR_REGION
    sta $0706
    sta $070A
@ret:
    rts
@clear:
    lda SD_ACTIVE
    beq :+
    jsr SdRestoreHyruleItems13
    lda SD_ENTRY_REGION
    sta $0706
    sta $070A
:   lda #$00
    sta SD_ACTIVE
    sta SD_FLOOR
    sta SD_ROOM_FLAGS
    sta SD_FLOOR_STEP
    sta SD_RUN_BOONS
    sta SD_DARK_ROOM
    rts

; Called after vanilla bank7_code18 ($CD40) when SD_ACTIVE != 0.
SdPostWorld13:
    lda SD_ACTIVE
    cmp #$02
    bne :+
    lda #>(BrPostWorld14 - 1)
    pha
    lda #<(BrPostWorld14 - 1)
    pha
    lda #$0E
    jmp $FFCC
:   jsr SdComputeFloor13    ; restore $6AFC connectivity overwritten by $CD40
    lda SD_FLOOR_CHR
    sta $070B
    asl
    sta $076E
    lda #$00
    sta $056B               ; clear palace number so P5 boss/split checks never fire

    ; Select floor palette index -> $00/$01 (seeded per floor, never repeating prev 2 floors)
    lda SD_FLOOR
    bne @not_f0_pal
    lda #$00                ; SdPalEntrance
    beq @copy_pal
@not_f0_pal:
    jsr SdFloorPalIdx13
@copy_pal:
    sta $00
    lda #$00
    sta $01
    .repeat 4
    asl $00
    rol $01
    .endrep
    lda $00
    clc
    adc #<SdPalTable
    sta $00
    lda $01
    adc #>SdPalTable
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

    ; Music continuity when staying in same PRG bank (unless music is stopped)
    lda SD_TMP3
    beq @after_music
    lda $0769
    cmp SD_TMP2
    bne @after_music
    lda $07FB
    beq @after_music
    lda #$00
    sta $075F
@after_music:
    ; On descent into SD_FLOOR >= 1: apply Run Boons + update Deepest/Pure records
    lda SD_FLOOR
    beq @post_done
    lda SD_TMP3
    beq @post_done
    lda SD_RUN_BOONS
    and #$01                ; BOON_VITAL_STEP (+16 HP)
    beq @no_vital
    lda $0784
    asl
    asl
    asl
    asl
    asl
    sec
    sbc #$01
    sta SD_TMP0             ; max HP
    lda $0774
    clc
    adc #$10
    bcs @cap_hp
    cmp SD_TMP0
    bcc @set_hp
@cap_hp:
    lda SD_TMP0
@set_hp:
    sta $0774
@no_vital:
    lda SD_RUN_BOONS
    and #$02                ; BOON_MANA_STEP (+16 MP)
    beq @no_mana
    lda $0783
    asl
    asl
    asl
    asl
    asl
    sec
    sbc #$01
    sta SD_TMP0
    lda $0773
    clc
    adc #$10
    bcs @cap_mp
    cmp SD_TMP0
    bcc @set_mp
@cap_mp:
    lda SD_TMP0
@set_mp:
    sta $0773
@no_mana:
    lda SD_FLOOR
    cmp STAT_SD_DEEPEST
    bcc @chk_pure
    beq @chk_pure
    sta STAT_SD_DEEPEST
@chk_pure:
    lda SD_PURE_RUN
    beq @chk_done
    lda SD_FLOOR
    cmp STAT_SD_PURE
    bcc @chk_done
    beq @chk_done
    sta STAT_SD_PURE
@chk_done:
    jsr SdUpdateSaveChk13
@post_done:
    lda SD_FLOOR
    beq :+
    lda #$00
    sta $0709
    lda #$07
    sta $0736               ; force Side-View Area Load (even for World 0 floors)
:   rts

; Deterministic raw procedural palette offset (0..SD_PROC_PAL_COUNT-1) for floor X.
; Preserves SD_FLOOR.
SdRawPal13:
    lda #$71
    jsr SdFloorRng13
    eor $07
@mod:
    cmp #SD_PROC_PAL_COUNT
    bcc @ok
    sbc #SD_PROC_PAL_COUNT
    bcs @mod
@ok:
    rts

; Pick palette index (SD_PROC_PAL_START .. SD_PROC_PAL_START + SD_PROC_PAL_COUNT - 1)
; for SD_FLOOR >= 1, ensuring it never repeats SD_FLOOR-1 or SD_FLOOR-2.
; Preserves SD_TMP2 and SD_TMP3.
SdFloorPalIdx13:
    lda #$FF
    sta SD_TMP0             ; prev2
    sta SD_TMP1             ; prev1
    lda SD_FLOOR
    cmp #$03
    bcc @chk_p1
    sec
    sbc #$02
    tax
    jsr SdRawPal13
    sta SD_TMP0
@chk_p1:
    lda SD_FLOOR
    cmp #$02
    bcc @pick_cur
    sec
    sbc #$01
    tax
    jsr SdRawPal13
    cmp SD_TMP0
    bne :+
    clc
    adc #$0B
    cmp #SD_PROC_PAL_COUNT
    bcc :+
    sbc #SD_PROC_PAL_COUNT
:   sta SD_TMP1
@pick_cur:
    ldx SD_FLOOR
    jsr SdRawPal13
    cmp SD_TMP1
    bne :+
    clc
    adc #$0B
    cmp #SD_PROC_PAL_COUNT
    bcc :+
    sbc #SD_PROC_PAL_COUNT
:   cmp SD_TMP0
    bne :+
    clc
    adc #$07
    cmp #SD_PROC_PAL_COUNT
    bcc :+
    sbc #SD_PROC_PAL_COUNT
:   cmp SD_TMP1
    bne :+
    clc
    adc #$07
    cmp #SD_PROC_PAL_COUNT
    bcc :+
    sbc #SD_PROC_PAL_COUNT
:   clc
    adc #SD_PROC_PAL_START
    rts

; Called from SdRoomHook7 ($C53A) when SD_ACTIVE != 0.
SdLoadRoom13:
    lda SD_ACTIVE
    cmp #$02
    bne :+
    lda #>(BrLoadRoom14 - 1)
    pha
    lda #<(BrLoadRoom14 - 1)
    pha
    lda #$0E
    jmp $FFCC
:   ; If arriving on FL-0 via Game Over Continue (Game Mode 7 skips SdWorldHook7),
    ; ensure World 3, CHR $04, PRG Bank 4, $6AFC, and Entrance palette are restored.
    lda SD_FLOOR
    bne @no_cont_fix
    lda SD_FLOOR_STEP
    beq @no_cont_fix
    lda #$00
    sta SD_FLOOR_STEP
    sta $056B
    lda #$03
    sta $0707
    lda #$04
    sta $0769
    sta $070B
    asl
    sta $076E
    jsr SdRollRunSeed13
    jsr SdComputeFloor13
    ldx #$00
@cont_pal:
    txa
    and #$0F
    tay
    lda SdPalTable,y
    sta $7919,x
    inx
    cpx #$80
    bcc @cont_pal
@no_cont_fix:
    ldx #$05
    lda #$00
:   sta SD_SLOT_SEEN,x
    sta SD_SLOT_ELITE,x
    dex
    bpl :-
    sta SD_ARENA_QUOTA
    sta SD_ARENA_LEFT
    sta SD_ARENA_GATE_COL
    sta SD_BARGAIN_STATE
    sta SD_DARK_ROOM

    lda SD_FLOOR
    bne @not_f0
    ; Floor 0: copy static Entrance
    lda #<SdRoom_f0_entrance
    sta $02
    lda #>SdRoom_f0_entrance
    sta $03
    jsr SdCopyRoom7C00_13
    lda #$01
    sta $7000               ; 0 enemies
    lda #$05                ; FLAG_OUTDOOR_CLOUDS | FLAG_ELEV_DOWN
    sta SD_ROOM_FLAGS
    jmp @set_ptrs

@not_f0:
    jsr SdDiv5_13
    lda SD_TMP0
    beq @milestone_room
    jsr SdGenRoom13
    jsr SdPlaceEnemies13
    ; Unlit (no Candle): copy SdPalDark (SdPalTable + 16) -> $7929..$7998.
    ; Lit (normal or Candle owned): restore floor stratum palette $7919..$7928 -> $7929..$7998.
    lda #<(SdPalTable + 16)
    ldy #>(SdPalTable + 16)
    ldx SD_DARK_ROOM
    bne @pal_set_src
@pal_restore_floor:
    lda #$19
    ldy #$79
@pal_set_src:
    sta $02
    sty $03
    ldx #$00
@pal_cp:
    txa
    and #$0F
    tay
    lda ($02),y
    sta $7929,x
    inx
    cpx #$70
    bcc @pal_cp
    jmp @set_ptrs

@milestone_room:
    lda $0561
    bne @sanctuary_room
    ; Boss Room (R0)
    ldy SD_BOSS_IDX
    lda SdBossTmplIdx,y
    tax
    lda SdBossTmplLo,x
    sta $02
    lda SdBossTmplHi,x
    sta $03
    jsr SdCopyRoom7C00_13
    ; Single boss enemy at Page 1, X=13, per-boss Y_IDX
    lda #$03
    sta $7000
    ldy SD_BOSS_IDX
    lda SdBossSpawnXY,y     ; (y_idx << 4) | x=8
    sta $7001
    lda SdBossEnemy,y
    ora #$40                ; page 1
    sta $7002
    lda #$48                ; FLAG_ELEV_UP | FLAG_BOSS_ROOM
    sta SD_ROOM_FLAGS
    lda #44
    sta SD_ARENA_GATE_COL
    jmp @pal_restore_floor

@sanctuary_room:
    ; Sanctuary Room (R1)
    ldx #$00
    lda SD_FLOOR_WORLD
    cmp #$04
    bne :+
    ldx #$01
    bne @got_sanc
:   cmp #$05
    bne @got_sanc
    ldx #$02
@got_sanc:
    lda SdSancTmplLo,x
    sta $02
    lda SdSancTmplHi,x
    sta $03
    jsr SdCopyRoom7C00_13
    lda SdSancEnLo,x
    sta $02
    lda SdSancEnHi,x
    sta $03
    ldy #$00
    lda ($02),y
    sta SD_TMP1
@sanc_en:
    lda ($02),y
    sta $7000,y
    iny
    cpy SD_TMP1
    bcc @sanc_en
    lda #$04                ; FLAG_ELEV_DOWN
    sta SD_ROOM_FLAGS
    lda #$91                ; Red Magic Jar
    sta SD_BARGAIN_STATE

    ; Unlock shortcut & milestone rewards
    lda SD_FLOOR
    cmp SD_SHORTCUT_MAX
    bcc :+
    sta SD_SHORTCUT_MAX
:   lda SD_REWARD_FLAGS
    ora #$01                ; FL-5 cleared
    ldx SD_FLOOR
    cpx #10
    bcc :+
    ora #$02                ; FL-10 Abyssal palette
:   cpx #20
    bcc :+
    ora #$04                ; FL-20 Astral palette
:   cpx #30
    bcc :+
    ora #$08                ; FL-30 Void Gold palette
:   sta SD_REWARD_FLAGS
    jsr SdUpdateSaveChk13
    lda #<(SdPalTable + 32)
    ldy #>(SdPalTable + 32)
    jmp @pal_set_src

@set_ptrs:
    ; When walking left into a 48-col (3-page) room, upgrade entry_page 1 -> 2 (right edge of Page 2)
    lda $0704
    bne @ptrs_ok
    lda $0701
    cmp #$01
    bne @ptrs_ok
    lda $075C
    cmp #$01
    bne @ptrs_ok
    lda $7C01
    and #$60
    cmp #$40
    bne @ptrs_ok
    lda #$02
    sta $075C
@ptrs_ok:
    ; Restart palace music if entering a non-boss room >= FL-1 with music stopped
    lda SD_FLOOR
    beq @music_ok
    lda SD_ROOM_FLAGS
    and #$40
    bne @music_ok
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

SdCopyRoom7C00_13:
    ldy #$00
    lda ($02),y
    sta SD_TMP1
@lp:
    lda ($02),y
    sta $7C00,y
    iny
    cpy SD_TMP1
    bcc @lp
    rts

SdBossTmplLo: .byte <SdRoom_boss_w3, <SdRoom_boss_lavalink, <SdRoom_boss_w5
SdBossTmplHi: .byte >SdRoom_boss_w3, >SdRoom_boss_lavalink, >SdRoom_boss_w5
SdSancTmplLo: .byte <SdRoom_sanc_w3, <SdRoom_sanc_w4, <SdRoom_sanc_w5
SdSancTmplHi: .byte >SdRoom_sanc_w3, >SdRoom_sanc_w4, >SdRoom_sanc_w5
SdSancEnLo:   .byte <SdEnemies_sanc_w3, <SdEnemies_sanc_w4, <SdEnemies_sanc_w5
SdSancEnHi:   .byte >SdEnemies_sanc_w3, >SdEnemies_sanc_w4, >SdEnemies_sanc_w5

; Called from SdElevDir7 ($D8D3) when SD_ACTIVE != 0. Must preserve X.
SdElevDir13:
    lda SD_ACTIVE
    cmp #$02
    bne :+
    rts                     ; Boss Rush uses pits, no elevators
:   lda $0743
    and #$0C
    beq @done
    cmp #$04
    beq @try_down
    cmp #$08
    beq @try_up
    lda #$00
    beq @store
@try_down:
    lda SD_ROOM_FLAGS
    and #$04
    bne @done
    lda $2A,x
    cmp #$98
    bcc @done
    lda #$00
    beq @store
@try_up:
    lda SD_ROOM_FLAGS
    and #$08
    beq :+
    jmp @done
:   lda $2A,x
    cmp #$99
    bcs @done
    lda #$00
@store:
    sta $0743
@done:
    rts

; Called from SdElevExitHook7 ($C312, Game Mode $13) when SD_ACTIVE != 0.
SdElevExit13:
    lda SD_ACTIVE
    cmp #$02
    bne :+
    jmp @intra_floor        ; Boss Rush uses pits (Mode $10), no elevators
:   lda $0743
    cmp #$08
    bne :+
    jmp @go_up
:

    ; Descending (DOWN): check FLAG_ELEV_DOWN ($04) in SD_ROOM_FLAGS
    lda SD_ROOM_FLAGS
    and #$04
    bne :+
    jmp @intra_floor
:   lda SD_FLOOR
    beq :+
    jmp @next_floor
:   ; Descending from FL-0 -> SD_START_FLOOR (1 or dialed shortcut)
    lda SD_RUN_SEED_LO
    ora SD_RUN_SEED_HI
    bne :+
    jsr SdRollRunSeed13
:   lda SD_START_FLOOR
    sta SD_FLOOR
    cmp #$01
    lda #$00
    bcc :+
    bne :+
    lda #$01
:   sta SD_PURE_RUN
    lda #$00
    sta SD_RUN_BOONS
    beq @enter_top
@next_floor:
    cmp #$FF
    bne :+
    jmp @intra_floor        ; cap at 255
:   clc
    adc #$01
    sta SD_FLOOR
@enter_top:
    jsr SdComputeFloor13    ; populate $6AFC for the new SD_FLOOR
    lda #$00
    sta SD_TMP0             ; target room = 0
    ldx #$00                ; entry page = 0 (elev_up at Page 0 cols 7..8)
    lda $6AFF               ; R0 conn[R]
    cmp #$FC
    bne :+
    inx                     ; entry page = 1 (elev_up at Page 1 cols 23..24)
:   txa
    ldy #$01                ; $0704 = 1 (arrive at top shaft Y=$10)
    bne @do_step

@go_up:
    ; Ascending (UP): check FLAG_ELEV_UP ($08) in SD_ROOM_FLAGS
    lda SD_ROOM_FLAGS
    and #$08
    bne :+
    jmp @intra_floor
:   lda SD_FLOOR
    bne :+
    jmp @intra_floor
:   cmp SD_START_FLOOR
    bne @prev_floor
    ; Ascending from start floor -> return to FL-0 Entrance
    lda #$00
    sta SD_FLOOR
    sta SD_TMP0
    lda #$01                ; Entrance elev_down is at Page 1
    ldy #$00
    beq @do_step
@prev_floor:
    sec
    sbc #$01
    sta SD_FLOOR
    jsr SdComputeFloor13
    lda SD_EXIT_ROOM
    sta SD_TMP0
    lda SD_EXIT_PAGE
    ldy #$00

@do_step:
    sta $3B
    sta $072A
    sty $0704
    lda SD_TMP0
    sta $0561
    lda #$00
    sta $FD
    sta $072C
    lda #$70
    sta $4D
    ldx #$04
    stx $075C
    jsr $C690
    lda #$01
    sta $0705
    sta SD_FLOOR_STEP
    sta $0726               ; keep screen blanked through Mode 0/7/8/9/A until Side_View_Init clears it
    lda #$00
    sta $0701
    sta $0754
    sta $0757
    sta $073D
    sta $0734
    sta $0735
    sta $0736
    jmp $FFC9
@intra_floor:
    jsr $FFC9
    jmp $C644

; Draw "FL01".."FL99" or "F100".."F255" at PPU $2055..$2058 once per room.
SdHudDraw13:
    lda SD_ACTIVE
    cmp #$02
    bne :+
    lda #>(BrHudDraw14 - 1)
    pha
    lda #<(BrHudDraw14 - 1)
    pha
    lda #$0E
    jmp $FFCC
:   lda $0726
    beq :+
    jmp @ret
:   lda $0736
    cmp #$0B
    beq :+
    jmp @ret
:   lda $0301
    ora $0725
    beq :+
    jmp @ret
:   lda SD_FLOOR
    bne @draw_num
    ; Floor 0: show shortcut target if unlocked AND standing on elevator
    lda SD_SHORTCUT_MAX
    cmp #$05
    bcc @blank
    lda $0754
    beq @blank
    lda SD_START_FLOOR
    bne @draw_num
@blank:
    lda #$F4
    sta $0305
    sta $0306
    sta $0307
    sta $0308
    bne @commit
@draw_num:
    ; A = floor (1..255)
    cmp #100
    bcc @under100
    ldy #$D1                ; '1'
    cmp #200
    bcc :+
    sbc #200
    ldy #$D2                ; '2'
    bne @h_ok
:   sbc #100
@h_ok:
    sty $0306
    lda #$DF                ; 'F'
    sta $0305
    bne @two_dig
@under100:
    pha
    lda #$DF                ; 'F'
    sta $0305
    lda #$E5                ; 'L'
    sta $0306
    pla
@two_dig:
    ldy #$D0
:   cmp #10
    bcc :+
    sbc #10
    iny
    bne :-
:   sty $0307
    ora #$D0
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

; ---- Per-frame Superdungeon Tick (called from Phase1FxTick10 in BANK10) ----
SdFrameTick13:
    lda SD_ACTIVE
    cmp #$02
    bne :+
    lda #>(BrFrameTickEntry14 - 1)
    pha
    lda #<(BrFrameTickEntry14 - 1)
    pha
    lda #$0E
    jmp $FFCC
:   jsr SdFrameTickBody13
    lda #$0A
    jmp $FFCC

SdFrameTickBody13:
    ; 1. Floor 0 Shortcut Dial (Left/Right on elevator when SD_SHORTCUT_MAX >= 5)
    lda SD_FLOOR
    bne @not_f0_tick
    lda SD_SHORTCUT_MAX
    cmp #$05
    bcs :+
    jmp @done
:   lda $0754
    bne :+
    jmp @done
:   lda $0744
    eor #$FF
    and $F7
    and #$03                ; Left ($02) / Right ($01)
    bne :+
    jmp @done
:   and #$01
    beq @dial_left
    ; Right: +5 up to SD_SHORTCUT_MAX + 1
    lda SD_START_FLOOR
    clc
    adc #$05
    sta SD_TMP0
    lda SD_SHORTCUT_MAX
    clc
    adc #$01
    cmp SD_TMP0
    bcs :+
    jmp @done
:   lda SD_TMP0
    sta SD_START_FLOOR
    jmp @dial_fx
@dial_left:
    lda SD_START_FLOOR
    cmp #$06
    bcs :+
    jmp @done
:   sec
    sbc #$05
    sta SD_START_FLOOR
@dial_fx:
    lda #$10
    sta $EF
    lda #$00
    sta SD_HUD_DRAWN
@done:
    rts

@not_f0_tick:
    ; 2. Sanctuary / Wing Cache Item Tagging (untagged $01 pickup -> SD_BARGAIN_STATE)
    lda SD_BARGAIN_STATE
    beq @chk_enemies
    ldx #$05
@sanc_tag_lp:
    lda $B6,x
    cmp #$01
    bne @sanc_tag_next
    lda $A1,x
    cmp #$01
    bne @sanc_tag_next
    lda $AF,x
    bne @sanc_tag_next
    lda SD_BARGAIN_STATE
    sta $AF,x
    lda #$00
    sta SD_BARGAIN_STATE
    beq @chk_enemies
@sanc_tag_next:
    dex
    bpl @sanc_tag_lp

@chk_enemies:
    ; 2b. Retry pending PPU gate shatter if buffer was busy on kill frame
    lda SD_ARENA_GATE_COL
    bpl :+
    and #$7F
    jsr SdShatterGatePpu13
:   ; 3. Enemy Scaling, Elite Promotion & Death/Arena Handling
    ldx #$05
@slot_lp:
    lda $B6,x
    ora SD_SLOT_SEEN,x
    bne :+
    jmp @slot_next          ; empty slot never seen
:   lda $A1,x
    cmp #$03
    bcc @skip_actor         ; skip $00 Fairy, $01 Pickup, $02 Locked Door
    cmp #$13
    bne :+
@skip_actor:
    jmp @slot_next          ; skip $13 Elevator
:   lda $B6,x
    cmp #$01
    beq :+
    jmp @chk_died
:   lda SD_SLOT_SEEN,x
    beq :+
    ; Already active: emit golden sparkle aura every 16 frames (staggered per slot)
    lda SD_SLOT_ELITE,x
    bne @maybe_sparkle
    jmp @slot_next
@maybe_sparkle:
    txa
    clc
    adc $12
    and #$0F
    beq :+
    jmp @slot_next
:   lda SD_SLOT_SEEN,x
    beq @new_enemy
    jsr SdEmitEliteSparkle13
    jmp @slot_next
@new_enemy:
    ; Newly active enemy!
    lda #$01
    sta SD_SLOT_SEEN,x
    ; Skip tier HP scaling & elite roll on boss rooms (preserves BossMeterMaxHP)
    lda SD_ROOM_FLAGS
    and #$40
    beq :+
    jmp @slot_next
:   ; Apply tier HP scaling
    lda SD_FLOOR
    sec
    sbc #$01
    jsr SdDiv5_13
    jsr SdDiv5_13           ; A = tier
    cmp #$03
    bcc :+
    lda #$03
:   asl
    asl
    asl                     ; tier * 8
    clc
    adc $C2,x
    bcc :+
    lda #$FE
:   sta $C2,x
    ; Elite roll (FL >= 3)
    lda SD_FLOOR
    cmp #$03
    bcs :+
    jmp @slot_next
:   lda $051A
    eor $12
    and #$07
    beq :+
    jmp @slot_next
:   lda #$01
    sta SD_SLOT_ELITE,x
    lda $C2,x
    lsr
    clc
    adc $C2,x
    bcc :+
    lda #$FE
:   sta $C2,x
    jmp @slot_next

@chk_died:
    lda SD_SLOT_SEEN,x
    bne :+
    jmp @slot_next
:   ; Enemy died or exploded!
    lda #$00
    sta SD_SLOT_SEEN,x
    lda SD_SLOT_ELITE,x
    beq @chk_boss_kill
    lda #$00
    sta SD_SLOT_ELITE,x
    inc STAT_SD_ELITES
    bne :+
    dec STAT_SD_ELITES
:   jsr SdUpdateSaveChk13
    lda $B6,x
    cmp #$02
    bne @chk_boss_kill
    lda #$91                ; Guaranteed Red Magic Jar drop
    sta $048E,x
    lda $0414,x
    ora #$80
    sta $0414,x
@chk_boss_kill:
    lda SD_ROOM_FLAGS
    and #$40
    beq @chk_arena_kill
    jmp @slot_next          ; boss unlock/shatter runs in SdBossDrop13 after Vanquished banner

@chk_arena_kill:
    lda SD_ARENA_QUOTA
    beq @slot_next
    dec SD_ARENA_QUOTA
    bne @spawn_wave
    jsr SdShatterGate13
    jmp @slot_next
@spawn_wave:
    lda SD_ARENA_LEFT
    beq @slot_next
    dec SD_ARENA_LEFT
    ; Clear bit 7 on first dead entry in $7000 and move to active spawn edge so $D603 spawns it
    ldy #$01
@w_lp:
    cpy $7000
    bcs @slot_next
    lda $7000,y
    bpl @w_next
    ; Pick spawn edge: left ($0732/$0734) if valid in 2-page room and >= col 4, else right ($0733/$0735)
    txa
    pha
    ldx #$00
    lda $0732
    cmp #$02
    bcs @use_right          ; wrapped ($03) or out of 2-page arena
    cmp #$01
    beq @edge_ok            ; page 1 is always inside arena
    lda $0734
    cmp #$04
    bcs @edge_ok
@use_right:
    inx
@edge_ok:
    lda $7000,y
    and #$70                ; clear bit 7 & old col, keep y_idx
    ora $0734,x
    sta $7000,y
    lda $0732,x
    asl
    asl
    asl
    asl
    asl
    asl
    sta SD_TMP0
    lda $7001,y
    and #$3F
    ora SD_TMP0
    sta $7001,y
    pla
    tax
    jmp @slot_next
@w_next:
    iny
    iny
    bne @w_lp

@slot_next:
    dex
    bmi :+
    jmp @slot_lp
:   ; If a Superdungeon boss has already been defeated (SD_ARENA_GATE_COL == 0),
    ; keep $0728 unlocked and retire any lingering riderless horse ($20/$81!=0)
    ; so its LB20D update cannot re-lock $0728 or restart boss music.
    lda SD_ROOM_FLAGS
    and #$40
    beq @slots_done
    lda SD_ARENA_GATE_COL
    beq @boss_unlocked
    bpl @slots_done
@boss_unlocked:
    lda #$00
    sta $0728
    ldx #$05
@post_boss_lp:
    lda $B6,x
    cmp #$01
    bne @post_boss_next
    lda $A1,x
    cmp #$20
    bne @post_boss_next
    lda $81,x
    beq @post_boss_next
    lda #$00
    sta $B6,x
    sta SD_SLOT_SEEN,x
@post_boss_next:
    dex
    bpl @post_boss_lp
@slots_done:
    rts

; Emit 1 golden sparkle particle in PARTICLE_POOL ($68A0..$68DF) at enemy slot X. Preserves X.
SdEmitEliteSparkle13:
    lda SD_DARK_ROOM
    beq :+
    lda $0785
    bne :+
    rts
:   txa
    pha
    ldy #PTCL_COUNT - 1
@find:
    lda PTCL_KIND,y
    beq @found
    dey
    bpl @find
    bmi @done
@found:
    lda #$02
    sta PTCL_KIND,y
    inc PTCL_ACTIVE
    lda #18
    sta PTCL_TMR,y
    lda $12
    and #$0F
    clc
    adc $4E,x
    sta PTCL_X_LO,y
    lda $3C,x
    adc #$00
    sta PTCL_X_HI,y
    lda $2A,x
    sta PTCL_Y,y
    lda #$00
    sta PTCL_VX,y
    lda #$FF
    sta PTCL_VY,y
    lda #$7B
    sta PTCL_ATTR_TILE,y
@done:
    pla
    tax
    rts

; Shatter 3-high barrier at SD_ARENA_GATE_COL in $6000 and PPU nametable, and play chime.
SdShatterGate13:
    lda SD_ARENA_GATE_COL
    bne :+
    rts
:   pha
    lsr
    lsr
    lsr
    lsr
    tay
    lda SdPageBaseLo,y
    sta $00
    lda SdPageBaseHi,y
    sta $01
    pla
    pha
    and #$0F
    ora #$80                ; row 8
    tay
    lda #$42                ; palace interior background ($68/$69), not $40 ($F4 black sky)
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

    ; Play shatter chime, then queue PPU buffer 1 wall-restore (or defer via bit 7 if busy)
    lda #$08
    sta $EF
    pla
SdShatterGatePpu13:
    sta SD_TMP0             ; gate_col (0..63)
    lda $0301
    ora $0725
    beq @do_ppu
    lda SD_TMP0
    ora #$80                ; retry PPU write next frame once buffer is free
    sta SD_ARENA_GATE_COL
    rts
@do_ppu:
    ; PPU NT = $20 if (gate_col & $10) == 0 else $24; col2 = (gate_col & $0F) * 2
    lda #$20
    ldy SD_TMP0
    tya
    and #$10
    beq :+
    lda #$24
    .byte $2C
:   lda #$20
    sta SD_TMP1             ; NT hi base ($20/$24)
    lda SD_TMP0
    and #$0F
    asl
    sta SD_TMP2             ; tile col (0..30)
    ; 6 tile rows (20..25), 2 tiles wide: palace interior wall ($68/$69 even, $69/$68 odd)
    ldy #$00
    lda #20
    sta SD_TMP3
@ppu_row:
    lda SD_TMP3
    lsr
    lsr
    lsr
    ora SD_TMP1
    sta $0363,y
    iny
    lda SD_TMP3
    asl
    asl
    asl
    asl
    asl
    ora SD_TMP2
    sta $0363,y
    iny
    lda #$02
    sta $0363,y
    iny
    lda SD_TMP3
    and #$01
    ora #$68
    sta $0363,y
    iny
    eor #$01
    sta $0363,y
    iny
    inc SD_TMP3
    lda SD_TMP3
    cmp #26
    bcc @ppu_row
    ; Update the 2 affected PPU attribute bytes (Attr row 5 = rows 8..9, Attr row 6 = rows 10..11)
    lda SD_TMP0
    lsr
    lsr
    lsr
    lsr
    tax
    lda SdPageBaseLo,x
    sta $00
    lda SdPageBaseHi,x
    sta $01
    lda SD_TMP1
    clc
    adc #$03
    sta SD_TMP1             ; attr_hi ($23 or $27)
    lda SD_TMP0
    and #$0E
    sta SD_TMP2             ; c_even (0, 2, ..., 14)
    lsr
    sta SD_TMP3             ; attr_col (0..7)
    lda SD_TMP1
    sta $0363,y
    iny
    lda #$E8
    clc
    adc SD_TMP3
    sta $0363,y
    iny
    lda #$01
    sta $0363,y
    iny
    lda #$80
    ora SD_TMP2
    jsr SdGateAttrByte13
    sta $0363,y
    iny
    lda SD_TMP1
    sta $0363,y
    iny
    lda #$F0
    clc
    adc SD_TMP3
    sta $0363,y
    iny
    lda #$01
    sta $0363,y
    iny
    lda #$A0
    ora SD_TMP2
    jsr SdGateAttrByte13
    sta $0363,y
    iny
    lda #$FF
    sta $0363,y
    sty $0362
    lda #$01
    sta $0725
@skip_ppu:
    lda #$00
    sta SD_ARENA_GATE_COL
    rts

; Pack 32x32 attribute byte from ($00/$01) at TL offset A = (top_row<<4)|c_even.
; Preserves Y. Clobbers X, SD_TMP0.
SdGateAttrByte13:
    tax
    tya
    pha
    txa
    tay
    jsr SdGateQuadAttr13    ; TL
    lsr
    lsr
    sta SD_TMP0
    iny
    jsr SdGateQuadAttr13    ; TR
    ora SD_TMP0
    lsr
    lsr
    sta SD_TMP0
    tya
    clc
    adc #$0F
    tay
    jsr SdGateQuadAttr13    ; BL
    ora SD_TMP0
    lsr
    lsr
    sta SD_TMP0
    iny
    jsr SdGateQuadAttr13    ; BR
    ora SD_TMP0
    tax
    pla
    tay
    txa
    rts

; Read metatile at ($00),y and return attribute bits ($00/$40/$80/$C0),
; remapping $42 back wall to BG3 ($C0) when SD_DARK_ROOM != 0.
SdGateQuadAttr13:
    lda ($00),y
    ldx SD_DARK_ROOM
    beq :+
    cmp #$42
    bne :+
    lda #$C0
    rts
:   and #$C0
    rts

SdPageBaseLo: .byte $00, $D0, $A0, $70
SdPageBaseHi: .byte $60, $60, $61, $62

; Called from StatBoss7 ($DE15) with BANK13 mapped and X = boss enemy slot.
SdBossDrop13:
    inc STAT_BOSSES
    bne :+
    inc STAT_BOSSES+1
:   lda SD_ACTIVE
    bne @sd_boss
    lda #>($DE20 - 1)
    pha
    lda #<($DE20 - 1)
    pha
    jmp $FFC9               ; restore Bank 4/5 and RTS into vanilla $DE20 + $DE18 key
@sd_boss:
    cmp #$01
    bne @skip_sd_unlock     ; SD_ACTIVE == 2 (Boss Rush) unlocks via BrFrameTick14
    lda SD_ROOM_FLAGS
    and #$40
    beq @skip_sd_unlock
    txa
    pha
    inc STAT_SD_BOSSES
    bne :+
    dec STAT_SD_BOSSES
:   jsr SdUpdateSaveChk13
    lda #$00
    sta $0728               ; unlock camera after Vanquished banner / boss explosion
    jsr SdShatterGate13
    lda SD_BOSS_IDX
    cmp #$02                ; Rebonack: retire any lingering riderless horse ($20/$81!=0)
    bne @sd_boss_x
    ldx #$05
@retire_horse:
    lda $B6,x
    cmp #$01
    bne @retire_next
    lda $A1,x
    cmp #$20
    bne @retire_next
    lda $81,x
    beq @retire_next
    lda #$00
    sta $B6,x
    sta SD_SLOT_SEEN,x
@retire_next:
    dex
    bpl @retire_horse
@sd_boss_x:
    pla
    tax
@skip_sd_unlock:
    pla                     ; discard return to $DE18 (skip boss key drop)
    pla
    lda #$02
    sta $EB                 ; resume palace theme after boss death explosion
    jsr $DD34               ; remove boss entity ($B6,x = 0)
    jmp $FFC9               ; restore Bank 4/5 and RTS to caller of $DDEC

; Called from ScrollDecideHop0 (Bank 0 -> Bank 13).
; Pre-checked by ScrollDecide0: $D1 != 0 (in Y), $0728 == 0, $05C9 = 0, $00 = $14.
; Sets $01 = 1 to hold camera (@no_scr), or $01 = 0 to allow scroll ($9977).
ScrollDecide13:
    lda #$00
    sta $01
    ldx $5F                 ; 1 = right, 2 = left
    lda SCROLL_RECENTER
    beq @edges
    lda $0503               ; room-entry walk-in clears stale post-fight recenter state
    bne @clear_recenter
    lda $CC
    eor #$70
    and #$FE
    bne @recenter_chk
@clear_recenter:
    lda #$00
    sta SCROLL_RECENTER
    beq @edges
@recenter_chk:
    lda $CC
    cpx #$01
    bne @recenter_left
    cmp #$70
    bcc @hold
    bcs @edges
@recenter_left:
    cmp #$71
    bcs @hold
@edges:
    lda $072A
    cmp $69C1,y
    bmi @chk_r_only
    bne @chk_max
    lda $072C
    cmp #$04
    bcs @chk_max
@chk_r_only:
    cpx #$01
    bne @hold
    lda $CC
    clc
    adc #$20
    cmp #$90
    bcc @hold
@chk_max:
    lda $072C
    clc
    adc #$02
    lda $072A
    adc #$00
    cmp $69C4,y
    bne @allow
    cpx #$01
    beq @hold
    lda $CC
    sec
    sbc #$20
    cmp #$51
    bcc @allow
@hold:
    inc $01
@allow:
    jmp $FFC5
