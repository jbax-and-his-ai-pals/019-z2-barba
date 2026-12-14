; Procedural Superdungeon Floor, Room & Enemy Generator (BANK13).
; Included by src/superdungeon.inc.

.segment "BANK13"

; Seed 16-bit Galois LFSR ($06/$07) deterministically from SD_RUN_SEED, SD_FLOOR, and A (room_idx).
SdSeedRng13:
    pha
    asl
    asl
    asl
    eor SD_RUN_SEED_HI
    eor #$3D
    sta $07
    lda SD_FLOOR
    asl
    asl
    clc
    adc SD_FLOOR            ; fl * 5
    clc
    adc $07
    sta $07
    pla
    eor SD_RUN_SEED_LO
    sta $06
    lda SD_FLOOR
    asl
    clc
    adc SD_FLOOR            ; fl * 3
    clc
    adc $06
    sta $06
    ora $07
    bne :+
    lda #$A5
    sta $06
    lda #$5A
    sta $07
:   lda SD_FLOOR
    and #$03
    clc
    adc #$0C                ; 12..15 warmup shifts mix all 16 bits
    tay
@warm:
    jsr SdNextRng13
    dey
    bne @warm
    rts

; Advance 16-bit Galois LFSR ($06/$07). Returns A = $06. Preserves X, Y.
SdNextRng13:
    lda $06
    asl
    rol $07
    bcc :+
    eor #$2D
:   sta $06
    rts

; Seed RNG for floor X and salt A without clobbering SD_FLOOR, then advance once.
; Preserves SD_FLOOR. Returns A = $06.
SdFloorRng13:
    tay                     ; salt
    lda SD_FLOOR
    pha
    stx SD_FLOOR
    tya
    jsr SdSeedRng13
    pla
    sta SD_FLOOR
    jmp SdNextRng13

; Divide A by 5 -> A = quotient, SD_TMP0 = remainder. Preserves X, Y.
SdDiv5_13:
    ldx #$00
@loop:
    cmp #$05
    bcc @done
    sbc #$05
    inx
    bne @loop
@done:
    sta SD_TMP0
    txa
    rts

; Compute floor metadata for SD_FLOOR:
; Sets SD_FLOOR_WORLD, SD_FLOOR_REGION, SD_FLOOR_CHR, SD_FLOOR_ROOMS,
; SD_EXIT_ROOM, SD_EXIT_PAGE, SD_BOSS_IDX, and writes $6AFC connectivity.
SdComputeFloor13:
    lda SD_FLOOR
    bne @not_f0
    lda #$03
    sta SD_FLOOR_WORLD
    lda #$00
    sta SD_FLOOR_REGION
    lda #$04
    sta SD_FLOOR_CHR
    lda #$01
    sta SD_FLOOR_ROOMS
    sta SD_EXIT_PAGE
    lda #$00
    sta SD_EXIT_ROOM
    lda #$FC
    sta $6AFC
    sta $6AFF
    lda #$F8                ; CONN_DESCEND
    sta $6AFD
    lda #$00
    sta $6AFE
    rts

@not_f0:
    jsr SdDiv5_13
    lda SD_TMP0
    beq :+
    jmp @proc_floor
:

    ; ---- Milestone Floor (SD_FLOOR % 5 == 0) ----
    ; FL 5..35: escalating slots 0..6; FL 40+: seed-shuffled slot (never repeats FL-5)
    lda SD_FLOOR
    jsr SdDiv5_13           ; A = SD_FLOOR / 5 (>= 1)
    sec
    sbc #$01
    cmp #$07
    bcc @got_slot
    ; FL 40+: roll boss index from (SD_RUN_SEED, SD_FLOOR) mod 7
    ldx SD_FLOOR
    lda #$53
    jsr SdFloorRng13
    eor $07
@mod7:
    cmp #$07
    bcc :+
    sbc #$07
    bcs @mod7
:   sta SD_TMP1
    ; Avoid repeating previous milestone floor (SD_FLOOR - 5)
    lda SD_FLOOR
    sec
    sbc #$05
    cmp #40
    bcc @prev_was_tb        ; FL 40 follows FL 35 (slot 6 Thunderbird)
    tax
    lda #$53
    jsr SdFloorRng13
    eor $07
@pmod7:
    cmp #$07
    bcc :+
    sbc #$07
    bcs @pmod7
:   .byte $2C
@prev_was_tb:
    lda #$06
    cmp SD_TMP1
    bne @boss_picked
    inc SD_TMP1
    lda SD_TMP1
    cmp #$07
    bcc @boss_picked
    lda #$00
    sta SD_TMP1
@boss_picked:
    lda SD_TMP1
@got_slot:
    tay
    lda SdBossReqSpell,y
    cmp #$FF
    beq @boss_ok
    cmp #$81
    bne @chk_thunder
    lda $0781               ; Reflect spell
    bne @boss_ok
    ldy #$03                ; fallback -> Gooma
    bne @boss_ok
@chk_thunder:
    lda $0782               ; Thunder spell
    bne @boss_ok
    ldy #$02                ; fallback -> Rebonack
@boss_ok:
    sty SD_BOSS_IDX
    lda SdBossWorld,y
    sta SD_FLOOR_WORLD
    lda SdBossRegion,y
    sta SD_FLOOR_REGION
    lda SdBossChr,y
    sta SD_FLOOR_CHR
    lda #$02
    sta SD_FLOOR_ROOMS
    lda #$01
    sta SD_EXIT_ROOM
    sta SD_EXIT_PAGE
    ; R0 (3-page boss room): L=$FC, R1=$04 on Pages 1..3
    lda #$FC
    sta $6AFC
    lda #$04
    sta $6AFD
    sta $6AFE
    sta $6AFF
    ; R1 (2-page sanctuary): L=$01 (back to R0 right edge; @set_ptrs upgrades 48-col to Page 2), R=$FC
    lda #$01
    sta $6B00
    lda #$FC
    sta $6B01
    sta $6B02
    sta $6B03
    rts

@proc_floor:
    ; ---- Procedural Floor (SD_FLOOR % 5 != 0) ----
    ; FL 1..4 stay World 3 CHR $05 (W3Easy on-ramp); FL 6+ mix palace strata by (run_seed, floor)
    ldy #$00
    lda SD_FLOOR
    cmp #$05
    bcc @got_stratum
    ldx SD_FLOOR
    jsr SdRawStratum13      ; A = stratum (0..4), Y = tbl_idx (0..7)
    pha                     ; save cur_stratum
    tya
    pha                     ; save tbl_idx
    lda SD_FLOOR
    cmp #$07
    bcc @keep_strat
    sec
    sbc #$01
    jsr SdDiv5_13
    lda SD_TMP0
    beq @keep_strat         ; FL-1 was milestone boss, keep cur_stratum
    ldx SD_FLOOR
    dex
    jsr SdRawStratum13      ; A = prev floor's stratum
    sta SD_TMP0
    pla
    tay                     ; tbl_idx
    pla                     ; cur_stratum
    cmp SD_TMP0
    bne @strat_ready
    iny
    tya
    and #$07
    tay
    ldx SD_FLOOR
    jsr SdReadStratumTbl13  ; adjacent table slot is guaranteed different stratum
    bne @strat_ready
    beq @strat_ready
@keep_strat:
    pla
    tay
    pla
@strat_ready:
    tay
@got_stratum:
    lda SdStratumWorld,y
    sta SD_FLOOR_WORLD
    lda SdStratumRegion,y
    sta SD_FLOOR_REGION
    lda SdStratumChr,y
    sta SD_FLOOR_CHR

    ; Topology (all procedural floors FL >= 1):
    ; 25% right-only (12.5% 2-room, 12.5% 3-room)
    ; 25% left-only  (12.5% 2-room, 12.5% 3-room)
    ; 50% both-ways branching from R0 (25% exit left + wing right, 25% exit right + wing left)
    lda #$00
    jsr SdSeedRng13
    jsr SdNextRng13
    and #$07
    beq @topo2_right
    cmp #$01
    beq @topo2_left_j
    cmp #$02
    beq @topo3_wing_l_j
    cmp #$03
    beq @topo3_wing_r_j
    cmp #$04
    beq @topo3_right_j
    cmp #$05
    beq @topo3_left_j
    cmp #$06
    beq @topo3_wing_l_j
    jmp @topo3_wing_right

@topo2_left_j:
    jmp @topo2_left
@topo3_right_j:
    lda #$03
    sta SD_FLOOR_ROOMS
    jmp @topo3_right
@topo3_left_j:
    lda #$03
    sta SD_FLOOR_ROOMS
    jmp @topo3_left
@topo3_wing_l_j:
    lda #$03
    sta SD_FLOOR_ROOMS
    jmp @topo3_wing_left
@topo3_wing_r_j:
    lda #$03
    sta SD_FLOOR_ROOMS
    jmp @topo3_wing_right

@topo2_right:
    lda #$02
    sta SD_FLOOR_ROOMS
    ; 2-room linear right: R0(elev_up L-sealed) -> R1(elev_down R-sealed)
    lda #$01
    sta SD_EXIT_ROOM
    sta SD_EXIT_PAGE
    ; R0: L=$FC, R=$04 (Pages 1..3 -> R1 Page 0)
    lda #$FC
    sta $6AFC
    lda #$04
    sta $6AFD
    sta $6AFE
    sta $6AFF
    ; R1: L=$01, R=$FC (Pages 1..3 sealed)
    lda #$01
    sta $6B00
    lda #$FC
    sta $6B01
    sta $6B02
    sta $6B03
    rts

@topo2_left:
    lda #$02
    sta SD_FLOOR_ROOMS
    ; 2-room linear left: R1(elev_down L-sealed) <- R0(elev_up R-sealed)
    lda #$01
    sta SD_EXIT_ROOM
    lda #$00
    sta SD_EXIT_PAGE
    ; R0: L=$05 (R1 Page 1/2 right edge), R=$FC (Pages 1..3 sealed)
    lda #$05
    sta $6AFC
    lda #$FC
    sta $6AFD
    sta $6AFE
    sta $6AFF
    ; R1: L=$FC, R=$00 (Pages 1..3 -> R0 Page 0)
    lda #$FC
    sta $6B00
    lda #$00
    sta $6B01
    sta $6B02
    sta $6B03
    rts

@topo3:
    lda #$03
    sta SD_FLOOR_ROOMS
    jsr SdNextRng13
    and #$03
    beq @topo3_right
    cmp #$01
    beq @topo3_left
    cmp #$02
    beq @topo3_wing_left
    jmp @topo3_wing_right

@topo3_right:
    ; 3-room linear right: R0 -> R1 -> R2(elev_down R)
    lda #$02
    sta SD_EXIT_ROOM
    lda #$01
    sta SD_EXIT_PAGE
    ; R0: L=$FC, R=$04 (Pages 1..3 -> R1 Page 0)
    lda #$FC
    sta $6AFC
    lda #$04
    sta $6AFD
    sta $6AFE
    sta $6AFF
    ; R1: L=$01 (back to R0), R=$08 (Pages 1..3 -> R2 Page 0)
    lda #$01
    sta $6B00
    lda #$08
    sta $6B01
    sta $6B02
    sta $6B03
    ; R2: L=$05 (back to R1), R=$FC (Pages 1..3 sealed)
    lda #$05
    sta $6B04
    lda #$FC
    sta $6B05
    sta $6B06
    sta $6B07
    rts

@topo3_left:
    ; 3-room linear left: R2(elev_down L) <- R1 <- R0(elev_up R-sealed)
    lda #$02
    sta SD_EXIT_ROOM
    lda #$00
    sta SD_EXIT_PAGE
    ; R0: L=$05 (R1 Page 1/2 right edge), R=$FC (Pages 1..3 sealed)
    lda #$05
    sta $6AFC
    lda #$FC
    sta $6AFD
    sta $6AFE
    sta $6AFF
    ; R1: L=$09 (R2 Page 1 right edge), R=$00 (Pages 1..3 -> R0 Page 0)
    lda #$09
    sta $6B00
    lda #$00
    sta $6B01
    sta $6B02
    sta $6B03
    ; R2: L=$FC, R=$04 (Pages 1..3 -> R1 Page 0)
    lda #$FC
    sta $6B04
    lda #$04
    sta $6B05
    sta $6B06
    sta $6B07
    rts

@topo3_wing_left:
    ; 3-room branching wing (exit left): R1(elev_down L) <- R0 -> R2(right dead-end)
    lda #$01
    sta SD_EXIT_ROOM
    lda #$00
    sta SD_EXIT_PAGE
    ; R0: L=$05 (R1 Page 1 right edge), R=$08 (Pages 1..3 -> R2 Page 0)
    lda #$05
    sta $6AFC
    lda #$08
    sta $6AFD
    sta $6AFE
    sta $6AFF
    ; R1: L=$FC, R=$00 (Pages 1..3 -> R0 Page 0)
    lda #$FC
    sta $6B00
    lda #$00
    sta $6B01
    sta $6B02
    sta $6B03
    ; R2: L=$01 (back to R0), R=$FC (Pages 1..3 sealed)
    lda #$01
    sta $6B04
    lda #$FC
    sta $6B05
    sta $6B06
    sta $6B07
    rts

@topo3_wing_right:
    lda #$03
    sta SD_FLOOR_ROOMS
    ; 3-room branching wing (exit right): R2(left dead-end) <- R0 -> R1(elev_down R)
    lda #$01
    sta SD_EXIT_ROOM
    sta SD_EXIT_PAGE
    ; R0: L=$09 (R2 Page 1 right edge), R=$04 (Pages 1..3 -> R1 Page 0)
    lda #$09
    sta $6AFC
    lda #$04
    sta $6AFD
    sta $6AFE
    sta $6AFF
    ; R1: L=$01 (back to R0), R=$FC (Pages 1..3 sealed)
    lda #$01
    sta $6B00
    lda #$FC
    sta $6B01
    sta $6B02
    sta $6B03
    ; R2: L=$FC, R=$00 (Pages 1..3 -> R0 Page 0)
    lda #$FC
    sta $6B04
    lda #$00
    sta $6B05
    sta $6B06
    sta $6B07
    rts

SdStratumWorld:  .byte $03, $03, $04, $04, $05
SdStratumRegion: .byte $00, $00, $00, $00, $00
SdStratumChr:    .byte $05, $0B, $0A, $0C, $06

; All adjacent entries (including wrap 7->0) are distinct strata so nudging +1 always changes tileset.
SdStratMidTbl:   .byte 0, 1, 2, 3, 0, 1, 2, 3
SdStratDeepTbl:  .byte 0, 2, 4, 1, 3, 4, 2, 3
SdStratAbyssTbl: .byte 1, 4, 2, 3, 4, 2, 4, 3

; Pick raw stratum (0..4) and table index (0..7) in Y for procedural floor X (>= 6).
SdRawStratum13:
    lda #$3B
    jsr SdFloorRng13
    eor $07
    and #$07
    tay
SdReadStratumTbl13:
    cpx #10
    bcc @mid
    cpx #20
    bcc @deep
    lda SdStratAbyssTbl,y
    rts
@deep:
    lda SdStratDeepTbl,y
    rts
@mid:
    lda SdStratMidTbl,y
    rts

; ---- Room Generator ($7C00 area stream + $67C0..$67FF SD_COL_MAP) ----
; Zero-page temps during generation:
;   $04 = room_arch (0..4), $05 = seg_limit,
;   $06/$07 = RNG, $08 = room_idx ($0561), $09 = width_cols (32 or 48),
;   $0A = stream_x (last emitted object col; ONLY updated by SdEmitXYObj13),
;   $0B = write_idx into $7C00, $0C = cur_cf, $0D = prev_seg_kind,
;   $0E = seg_x (current segment start col, advances by 5..7)
SdGenRoom13:
    lda $0561
    sta $08
    jsr SdSeedRng13

    ; Clear SD_COL_MAP ($67C0..$67FF) -> floor=11 ($0B)
    ldx #$3F
    lda #$0B
:   sta SD_COL_MAP,x
    dex
    bpl :-

    ; Determine room flags
    lda #$00
    sta SD_ROOM_FLAGS
    sta SD_DARK_ROOM
    lda $08
    bne @not_r0_flag
    lda #$08                ; FLAG_ELEV_UP
    sta SD_ROOM_FLAGS
@not_r0_flag:
    lda $08
    cmp SD_EXIT_ROOM
    bne @not_exit_flag
    lda SD_ROOM_FLAGS
    ora #$04                ; FLAG_ELEV_DOWN
    sta SD_ROOM_FLAGS
@not_exit_flag:
@chk_unlit:
    ; Unlit Palace Room: ~25% on SD_FLOOR >= 6 (dark only without Candle $0785)
    lda SD_FLOOR
    cmp #$06
    bcc @chk_arena
    jsr SdNextRng13
    and #$03
    bne @chk_arena
    lda SD_ROOM_FLAGS
    ora #$10                ; FLAG_UNLIT
    sta SD_ROOM_FLAGS
    lda $0785
    bne @chk_arena
    lda #$01
    sta SD_DARK_ROOM
@chk_arena:
    ; Sealed Wave Arena: ~25% on SD_EXIT_ROOM when SD_FLOOR >= 4 (always guards elev_down)
    lda $08
    cmp SD_EXIT_ROOM
    bne @chk_width
    lda SD_FLOOR
    cmp #$04
    bcc @chk_width
    jsr SdNextRng13
    and #$03
    bne @chk_width
    lda SD_ROOM_FLAGS
    ora #$20                ; FLAG_ARENA
    sta SD_ROOM_FLAGS

@chk_width:
    ; Width: 32 cols for FL 1, Arena, R2 wing, elev_down, or left-going R0 (keeps shaft page fixed); else 50% 32 / 50% 48
    ldx #32
    lda SD_FLOOR
    cmp #$02
    bcc @set_width
    lda SD_ROOM_FLAGS
    and #$24                ; FLAG_ARENA | FLAG_ELEV_DOWN
    bne @set_width
    lda $08
    bne :+
    lda $6AFF               ; left-going R0 (conn[R] == $FC) keeps elev_up at Page 1
    cmp #$FC
    beq @set_width
:   lda $08
    cmp #$02
    beq @set_width
    jsr SdNextRng13
    and #$01
    beq @set_width
    ldx #48
@set_width:
    stx $09                 ; width_cols (32 or 48)

    ; Write 4-byte room header at $7C00..$7C03 (always palace interior)
    lda #$00
    sta $7C00               ; length placeholder
    lda $09
    cmp #48
    lda #$20                ; width_screens_minus_1 = 1
    bcc :+
    lda #$40                ; width_screens_minus_1 = 2
:   sta $7C01

    ; Header byte 2: ground_type=0 | init_cf (open doorway if conn[L] != $FC, else solid wall)
    lda $08
    asl
    asl
    tax
    lda #$0F
    ldy $6AFC,x             ; conn[L] for current room
    cpy #$FC
    beq :+
    lda #$0D
:   sta $7C02
    lda #$08                ; standard palace ceiling+floor
    sta $0C                 ; cur_cf

    ; Header byte 3: bg_pal = 1 (palaces)
    lda #$08
    sta $7C03

    lda #$00
    sta $0A                 ; stream_x = 0
    sta $0E                 ; seg_x = 0
    lda #$04
    sta $0B                 ; write_idx = 4
    lda #$FF
    sta $0D                 ; prev_seg_kind

    ; Pick room archetype ($04) from floor/room RNG, shifting by room_idx so adjacent rooms differ
    ; FL 1: archetypes 0, 1, 3 (Palace Mix, Terraced Keep, Ruined Bastion)
    ; FL 2..3: archetypes 0..3 (adds Lava Foundry / Skybridge)
    ; FL 4+: archetypes 0..4 (adds Vaulted Crypt)
    jsr SdNextRng13
    and #$03
    clc
    adc $08                 ; vary by room index on the same floor
    ldx SD_FLOOR
    cpx #$02
    bcs @arch_fl2
@arch_mod3:
    cmp #$03
    bcc @arch_fl1_map
    sbc #$03
    bcs @arch_mod3
@arch_fl1_map:
    tax
    lda SdFl1ArchTbl,x
    bne @set_arch
    beq @set_arch
@arch_fl2:
    cpx #$04
    bcs @arch_fl4
    and #$03                ; 0..3
    bpl @set_arch
@arch_fl4:
    jsr SdNextRng13
    clc
    adc $08
    jsr SdDiv5_13           ; SD_TMP0 = 0..4
    lda SD_TMP0
@set_arch:
    sta $04                 ; room_arch (0..4)

    ; Entry zone (R0 elev_up vs left-side elev_down vs plain entry)
    lda $08
    bne @non_r0_entry
    lda $6AFF               ; R0 conn[R]
    cmp #$FC
    bne @r0_left_or_hub
    ; Left-going R0 (conn[R] == $FC): open left doorway cols 0..2, segments 3..21, elev_up at cols 23..24
    ldx #$03
    stx $0E
    lda #$D0
    ldy #$08
    jsr SdEmitXYObj13
    ldx #$03
    lda #$8B
:   sta SD_COL_MAP,x
    dex
    bpl :-
    jmp @seg_loop
@r0_left_or_hub:
    lda $6AFC               ; R0 conn[L]
    cmp #$FC
    beq @r0_sealed_left
    ; Open left doorway (wing hub): doorway cols 0..2, open 3..5, shaft wall at col 6
    ldx #$03
    lda #$D0
    ldy #$08                ; cf = $08 at col 3 (after open left doorway)
    jsr SdEmitXYObj13
    lda #$06
    jsr SdEmitShaftWall13   ; left shaft wall (rows 2..7), exit at rows 8..10
    lda #$07
    jsr SdEmitElevUp13
    jmp @r0_right_wall
@r0_sealed_left:
    ; Sealed left side: keep init_cf=$0F solid across cols 0..6, elev_up at 7..8
    lda #$07
    jsr SdEmitElevUp13
    ldx #$09
    lda #$D0
    ldy #$08                ; cf = $08 at col 9 (after solid left wall + elev shaft)
    jsr SdEmitXYObj13
@r0_right_wall:
    lda #$09
    jsr SdEmitShaftWall13   ; right shaft wall (rows 2..7), exit at rows 8..10
    lda #10
    sta $0E                 ; seg_x = 10 (cols 0..9 reserved for elev_up)
    ; Mark cols 0..9 blocked/safe
    ldx #$09
    lda #$8B
:   sta SD_COL_MAP,x
    dex
    bpl :-
    jmp @seg_loop

@non_r0_entry:
    lda $08
    asl
    asl
    tax
    ldy $6AFC,x             ; conn[L]
    cpy #$FC
    bne @plain_left_entry
    lda SD_ROOM_FLAGS
    and #$04                ; FLAG_ELEV_DOWN on left side?
    beq @plain_left_entry
    ; Left-side elev_down: init_cf=$0F solid across cols 0..6, elev_down at 7..8, landing at 9
    lda #$07
    jsr SdEmitElevDown13
    ldx #$09
    lda #$D0
    ldy #$08
    jsr SdEmitXYObj13
    ldx #$09
    lda #$8B
:   sta SD_COL_MAP,x
    dex
    bpl :-
    lda #10
    sta $0E                 ; seg_x = 10
    lda SD_ROOM_FLAGS
    and #$20                ; FLAG_ARENA guards left elev_down at col 10
    beq @seg_loop_near
    lda #10
    sta SD_ARENA_GATE_COL
    jsr SdEmitGate13
    ldx #10
    lda #$8A
    sta SD_COL_MAP,x
    jsr SdSetArenaQuota13
    lda #11
    sta $0E                 ; seg_x = 11
@seg_loop_near:
    jmp @seg_loop

@plain_left_entry:
    ldx #$03
    cpy #$FC
    bne :+
    ldx #$02
:   stx $0E
    lda #$D0
    ldy #$08
    jsr SdEmitXYObj13
    ldx #$03
    lda #$8B
:   sta SD_COL_MAP,x
    dex
    bpl :-

@seg_loop:
    ; Reserve right tail:
    ; - Left-going R0 (conn[R]==$FC): 10 cols (col 22 shaft wall, 23..24 elev_up, 25..31 solid)
    ; - Right-side elev_down (FLAG_ELEV_DOWN && conn[R]==$FC): 10 cols (11 if Arena)
    ; - Otherwise: 4 cols (plain right doorway or sealed dead-end wall)
    lda $08
    bne @res_chk_elev_down
    lda $6AFF
    cmp #$FC
    bne @res_plain4
    lda #$0A
    bne @res_done
@res_chk_elev_down:
    lda SD_ROOM_FLAGS
    and #$04
    beq @res_plain4
    lda $08
    asl
    asl
    clc
    adc #$03
    tax
    lda $6AFC,x             ; conn[R]
    cmp #$FC
    bne @res_plain4
    lda SD_ROOM_FLAGS
    and #$20
    lda #$0A
    beq @res_done
    lda #$0B
    bne @res_done
@res_plain4:
    lda #$04
@res_done:
    sta SD_TMP0
    lda $09
    sec
    sbc SD_TMP0
    sta $05                 ; seg_limit
    lda $05
    sec
    sbc $0E
    bcc @do_exit_zone_far   ; $0E > $05
    cmp #$05                ; need at least 5 cols for smallest segment
    bcs @seg_has_room
@do_exit_zone_far:
    jmp @do_exit_zone
@seg_has_room:
    sta SD_TMP3             ; remaining cols (>= 5)

    ; Pick segment kind:
    ; - Start of room ($0D == $FF) or after a ground-feature segment -> pick an Open/Overhead segment.
    ; - After an Open/Overhead segment -> pick from room archetype table SdArchSegTbl (8 entries).
    lda $0D
    bmi @pick_open
    tax
    lda SdSegIsOpenTbl,x
    bne @pick_arch
@pick_open:
    jsr SdNextRng13
    and #$07
    tay
    lda SdOpenSegTbl,y
    cmp $0D
    bne @got_pick
    tya
    eor #$03
    tay
    lda SdOpenSegTbl,y
    jmp @got_pick

@pick_arch:
    lda $04
    asl
    asl
    asl
    sta SD_TMP0
    jsr SdNextRng13
    and #$07
    ora SD_TMP0
    tay
    lda SdArchSegTbl,y
    cmp $0D
    bne @got_pick
    tya
    eor #$03
    tay
    lda SdArchSegTbl,y
@got_pick:
    ; Gate False-Brick (Seg 12) to FL >= 2
    ldx SD_FLOOR
    cpx #$02
    bcs @chk_arena_seg
    cmp #12
    bne @chk_arena_seg
    lda #$01                ; fallback to Stepped Stone Terrace on FL 1
@chk_arena_seg:
    ; Sealed Wave Arenas avoid lava/pit segments (3, 4, 5, 9) so wave fights stay on solid floor
    tay                     ; save picked seg in Y
    lda SD_ROOM_FLAGS
    and #$20                ; FLAG_ARENA
    beq @chk_fit
    tya
    cmp #$03
    beq @arena_remap
    cmp #$04
    beq @arena_remap
    cmp #$05
    beq @arena_remap
    cmp #$09
    bne @chk_fit
@arena_remap:
    jsr SdNextRng13
    and #$01
    beq :+
    lda #$06                ; Seg 6 (Masonry Block Set)
    .byte $2C
:   lda #$01                ; Seg 1 (Stepped Terrace)
    tay
@chk_fit:
    ; Ensure segment width fits inside remaining columns (SD_TMP3 >= 5)
    lda SdSegWidthTbl,y
    cmp SD_TMP3
    beq @fit_ok
    bcc @fit_ok
    ; Segment too wide for remaining gap: fall back to Open Hallway (7 cols or 5 cols)
    lda SD_TMP3
    cmp #$07
    bcc @use_open5
    ldy #14                 ; Seg 14 (Open Window/Curtain Gallery, 7 cols)
    bne @fit_ok
@use_open5:
    ldy #$00                ; Seg 0 (Open Colonnade, 5 cols)
@fit_ok:
    tya
    sta $0D
    jsr SdEmitSegment13
    jmp @seg_loop

@do_exit_zone:
    ; Left-going R0 (conn[R] == $FC): shaft wall at width-10, elev_up at width-9, solid wall width-7..width-1
    lda $08
    bne @exit_not_r0
    lda $6AFF
    cmp #$FC
    beq :+
    jmp @plain_exit
:   lda $09
    sec
    sbc #10                 ; col 22
    jsr SdEmitShaftWall13
    lda $09
    sec
    sbc #$09                ; col 23..24
    jsr SdEmitElevUp13
    lda $09
    sec
    sbc #10
    tax
    lda #$8B
:   sta SD_COL_MAP,x
    inx
    cpx $09
    bcc :-
    lda $09
    sec
    sbc #$07                ; col 25
    tax
    lda #$D0
    ldy #$0F
    jsr SdEmitXYObj13
    jmp @finish_area

@exit_not_r0:
    lda SD_ROOM_FLAGS
    and #$04
    beq @plain_exit
    lda $08
    asl
    asl
    clc
    adc #$03
    tax
    lda $6AFC,x             ; conn[R] for current room
    cmp #$FC
    bne @plain_exit         ; left-side elev_down exits right via @plain_exit

    ; Right-side elev_down: optional Arena gate at width-11, elev_down at width-9, solid wall width-7..width-1
    lda SD_ROOM_FLAGS
    and #$20
    beq @no_arena_gate
    lda $09
    sec
    sbc #$0B                ; col 21 (for 32-col) or 37 (for 48-col)
    sta SD_ARENA_GATE_COL
    jsr SdEmitGate13
    ldx SD_ARENA_GATE_COL
    lda #$8A
    sta SD_COL_MAP,x
    jsr SdSetArenaQuota13

@no_arena_gate:
    lda $09
    sec
    sbc #$09                ; col 23 (32-col) or 39 (48-col)
    jsr SdEmitElevDown13
    ; Mark landing, shaft, and trailing solid wall cols blocked (width-10 .. width-1)
    lda $09
    sec
    sbc #10
    tax
    lda #$8B
:   sta SD_COL_MAP,x
    inx
    cpx $09
    bcc :-
    lda $09
    sec
    sbc #$07
    tax
    lda #$D0
    ldy #$0F
    jsr SdEmitXYObj13
    jmp @finish_area

@plain_exit:
    lda $08
    asl
    asl
    clc
    adc #$03
    tax
    ldy #$0D
    lda $6AFC,x             ; conn[R] for current room
    cmp #$FC
    bne :+
    ldy #$0F
:   lda $09
    sec
    sbc #$02
    tax
    lda #$D0
    jsr SdEmitXYObj13
    ; Block right exit doorway/wall and 1-col buffer (width-3 .. width-1)
    lda $09
    sec
    sbc #$03
    tax
    lda #$8B
    sta SD_COL_MAP,x
    sta SD_COL_MAP+1,x
    sta SD_COL_MAP+2,x

@finish_area:
    lda $0B
    sta $7C00               ; store total area length
    rts

; Arena waves are all placed directly in $7000 inside SD_COL_MAP-verified bounds (no offscreen edge respawns).
SdSetArenaQuota13:
    lda #$00
    sta SD_ARENA_LEFT
    lda #$03
    sta SD_ARENA_QUOTA
    rts

; Emit (X = target_col, A = y_nibble << 4, Y = obj)
SdEmitXYObj13:
    pha                     ; save y << 4
    stx SD_TMP3             ; target_col
    sty SD_TMP0             ; obj
@adv:
    lda SD_TMP3
    sec
    sbc $0A
    cmp #16
    bcc @ok
    lda $0A
    clc
    adc #15
    sta $0A
    ldx $0B
    lda #$DF
    sta $7C00,x
    lda $0C                 ; cur_cf
    sta $7C01,x
    inx
    inx
    stx $0B
    bne @adv
@ok:
    sta SD_TMP3             ; dx (0..15)
    lda $0A
    clc
    adc SD_TMP3
    sta $0A
    pla                     ; y << 4
    ora SD_TMP3
    ldx $0B
    sta $7C00,x
    lda SD_TMP0
    sta $7C01,x
    inx
    inx
    stx $0B
    rts

; Emit elev_up at col A (World 3/4 vs World 5, 2-col shaft)
SdEmitElevUp13:
    sta SD_TMP2             ; col x
    lda SD_FLOOR_WORLD
    cmp #$05
    beq @eu_w5
    ; W3/W4
    ldx SD_TMP2
    lda #$00
    ldy #$F1
    jsr SdEmitXYObj13
    ldx SD_TMP2
    lda #$F0
    ldy #$50
    jsr SdEmitXYObj13
    ldx SD_TMP2
    lda #$B0
    ldy #$71
    jmp SdEmitXYObj13
@eu_w5:
    ldx SD_TMP2
    lda #$00
    ldy #$06
    jsr SdEmitXYObj13
    ldx SD_TMP2
    lda #$F0
    ldy #$50
    jsr SdEmitXYObj13
    ldx SD_TMP2
    lda #$B0
    ldy #$90
    jsr SdEmitXYObj13
    inc SD_TMP2
    ldx SD_TMP2
    lda #$00
    ldy #$06
    jsr SdEmitXYObj13
    ldx SD_TMP2
    lda #$B0
    ldy #$90
    jmp SdEmitXYObj13

; Emit 6-high palace brick shaft wall (rows 2..7) at col A, leaving rows 8..10 open as exit.
SdEmitShaftWall13:
    sta SD_TMP2
    ldy #$70                ; W3/W4 2-high bricks
    lda SD_FLOOR_WORLD
    cmp #$05
    bne :+
    ldy #$90                ; W5 2-high bricks
:   sty SD_TMP1
    ldx SD_TMP2
    lda #$20                ; rows 2..3
    jsr SdEmitXYObj13
    ldx SD_TMP2
    lda #$40                ; rows 4..5
    ldy SD_TMP1
    jsr SdEmitXYObj13
    ldx SD_TMP2
    lda #$60                ; rows 6..7
    ldy SD_TMP1
    jmp SdEmitXYObj13

; Emit elev_down at col A (2-col shafts, monotonic ox)
SdEmitElevDown13:
    sta SD_TMP2             ; col x
    lda SD_FLOOR_WORLD
    cmp #$05
    beq @ed_w5
    ldx SD_TMP2
    lda #$80
    ldy #$F1
    jsr SdEmitXYObj13
    ldx SD_TMP2
    lda #$F0
    ldy #$50
    jmp SdEmitXYObj13
@ed_w5:
    ldx SD_TMP2
    lda #$F0
    ldy #$50
    jsr SdEmitXYObj13
    ldx SD_TMP2
    lda #$80
    ldy #$06
    jsr SdEmitXYObj13
    inc SD_TMP2
    ldx SD_TMP2
    lda #$80
    ldy #$06
    jmp SdEmitXYObj13

; Emit 3-high carved stone Arena barrier at col A ($40 pedestal in W3/4/5, BG3 accent palette)
SdEmitGate13:
    sta SD_TMP2
    ldy #$40
    sty SD_TMP1
    ldx SD_TMP2
    lda #$80
    jsr SdEmitXYObj13
    ldx SD_TMP2
    lda #$90
    ldy SD_TMP1
    jsr SdEmitXYObj13
    ldx SD_TMP2
    lda #$A0
    ldy SD_TMP1
    jmp SdEmitXYObj13

; ---- Platforming Archetypes, Helpers & 16 Segments ----
SdFl1ArchTbl:
    .byte $00, $01, $03

; 1 = Open/Overhead segment (zero floor blocks; allows follow-up from SdArchSegTbl)
; 0 = Feature/Set-piece/Hazard segment (always followed by an Open/Overhead segment)
SdSegIsOpenTbl:
    .byte 1, 0, 1, 0, 0, 0, 0, 1
    .byte 0, 0, 0, 0, 0, 1, 1, 1

; 8-entry table of Open/Overhead segments
SdOpenSegTbl:
    .byte 0, 2, 13, 14, 15, 0, 13, 7

; 5 Archetypes x 8 segment indices (0..15)
SdArchSegTbl:
    .byte 1, 6, 11, 3, 0, 8, 13, 10      ; Arch 0: Balanced Palace Mix
    .byte 1, 10, 6, 11, 1, 10, 2, 14     ; Arch 1: Terraced Keep (broad steps & block sets)
    .byte 3, 4, 5, 9, 3, 4, 2, 15        ; Arch 2: Lava Foundry / Skybridge
    .byte 8, 12, 6, 11, 8, 1, 0, 14      ; Arch 3: Ruined Bastion (breakables & block sets)
    .byte 12, 3, 4, 10, 7, 5, 13, 15     ; Arch 4: Vaulted Crypt (ceilings, false bricks & lava)

; Advance width (cols) of each segment 0..15
SdSegWidthTbl:
    .byte 5, 8, 7, 9, 9, 8, 8, 6
    .byte 8, 10, 8, 8, 7, 7, 7, 7

; Maps W3/W4 high nibble ($0..$F) -> W5 high nibble
SdW5HighTbl:
    .byte $00, $10, $20, $30, $40, $70, $80, $90
    .byte $A0, $C0, $B0, $B0, $F0, $D0, $E0, $F0

; Emit cf change at col X with new_cf = A, keeping $0C in sync.
SdEmitCf13:
    sta $0C
    tay
    lda #$D0
    jmp SdEmitXYObj13

; Emit world-mapped object (X = col, A = y<<4, Y = W3/W4 obj byte).
SdEmitWorldXY13:
    pha
    lda SD_FLOOR_WORLD
    cmp #$05
    bne @emit
    tya
    cmp #$09
    bne @not_statue
    ldy #$0A
    bne @emit
@not_statue:
    and #$0F
    sta SD_TMP1
    tya
    lsr
    lsr
    lsr
    lsr
    tay
    lda SdW5HighTbl,y
    ora SD_TMP1
    tay
@emit:
    pla
    jmp SdEmitXYObj13

; Emit pit at col X, width A (1..4). Handles W3/W4 ($F0|(w-1)) vs W5 (w x $06).
SdEmitPit13:
    stx SD_TMP1             ; cur_col
    sta SD_TMP2             ; width
    lda SD_FLOOR_WORLD
    cmp #$05
    beq @pit_w5
    ldy SD_TMP2
    dey
    tya
    ora #$F0
    tay
    ldx SD_TMP1
    lda #$80
    jmp SdEmitXYObj13
@pit_w5:
    ldx SD_TMP1
    lda #$80
    ldy #$06
    jsr SdEmitXYObj13
    inc SD_TMP1
    dec SD_TMP2
    bne @pit_w5
    rts

; OR mask A into SD_COL_MAP[X .. X+Y-1].
SdOrColMap13:
    sta SD_TMP1
@lp:
    lda SD_COL_MAP,x
    ora SD_TMP1
    sta SD_COL_MAP,x
    inx
    dey
    bne @lp
    rts

; Mark pit/lava at X, width A: sets $40 on [X .. X+A-1] and $10 buffer on [X-4 .. X+A+3].
SdMarkHazardBuf13:
    stx SD_TMP0             ; pit_start
    sta SD_TMP1             ; pit_width
    pha
    tay
    lda #$40
    jsr SdOrColMap13        ; marks [pit_start .. pit_start+w-1] |= $40 (clobbers SD_TMP1)
    pla
    sta SD_TMP1             ; restore pit_width
    lda SD_TMP0
    sec
    sbc #$04
    bcs :+
    lda #$00
:   tax                     ; buf_start = max(0, pit_start - 4)
    lda SD_TMP0
    clc
    adc SD_TMP1
    clc
    adc #$04
    cmp $09
    bcc :+
    lda $09
:   sta SD_TMP0             ; buf_end_excl = min(width, pit_start + pit_width + 4)
@buf_lp:
    cpx SD_TMP0
    bcs @buf_done
    lda SD_COL_MAP,x
    ora #$10
    sta SD_COL_MAP,x
    inx
    bne @buf_lp
@buf_done:
    rts

; Emit segment kind A (0..15) starting at $0E (seg_x). Advances $0E by SdSegWidthTbl[A].
SdEmitSegment13:
    asl
    tax
    lda SdSegJumpTbl+1,x
    pha
    lda SdSegJumpTbl,x
    pha
    rts

SdSegJumpTbl:
    .word @seg0 - 1, @seg1 - 1, @seg2 - 1, @seg3 - 1
    .word @seg4 - 1, @seg5 - 1, @seg6 - 1, @seg7 - 1
    .word @seg8 - 1, @seg9 - 1, @seg10 - 1, @seg11 - 1
    .word @seg12 - 1, @seg13 - 1, @seg14 - 1, @seg15 - 1

; Seg 0: Open Colonnade / Curtain Hall (5 cols, 1 column max, zero floor blocks)
@seg0:
    jsr SdNextRng13
    and #$01
    bne @seg0_curtains
    ldx $0E
    inx
    lda #$20
    ldy #$C8                ; +1: single column
    jsr SdEmitWorldXY13
    ldx $0E
    inx
    inx
    inx
    lda #$40
    ldy #$00                ; +3: window at row 4
    jsr SdEmitXYObj13
    jmp @adv5
@seg0_curtains:
    ldx $0E
    inx
    lda #$20
    ldy #$81                ; +1..+2: 2-wide curtains at row 2
    jsr SdEmitWorldXY13
    lda $0E
    clc
    adc #$04
    tax
    lda #$20
    ldy #$C8                ; +4: single column
    jsr SdEmitWorldXY13
@adv5:
    lda #$05
    bne @adv_add
@adv6:
    lda #$06
    bne @adv_add
@adv7:
    lda #$07
    bne @adv_add
@adv8:
    lda #$08
    bne @adv_add
@adv9:
    lda #$09
    bne @adv_add
@adv10:
    lda #$0A
@adv_add:
    clc
    adc $0E
    sta $0E
    rts

; Seg 1: Broad Stepped Stone Terrace via cf=$01/$02 (8 cols: 2-2-2 tiers, random window/curtains)
@seg1:
    ldx $0E
    inx
    lda #$01
    jsr SdEmitCf13          ; +1..+2: floor row 10
    jsr SdNextRng13
    and #$01
    bne @seg1_curt
    lda $0E
    clc
    adc #$03
    tax
    lda #$02
    jsr SdEmitCf13          ; +3..+4: floor row 9
    lda $0E
    clc
    adc #$03
    tax
    lda #$30
    ldy #$00                ; +3: window at row 3
    jsr SdEmitXYObj13
    beq @seg1_tail
    bne @seg1_tail
@seg1_curt:
    lda $0E
    clc
    adc #$02
    tax
    lda #$10
    ldy #$83                ; +2..+5: 4-wide curtains at row 1 (hanging from cf=$01/$02 row-0 ceiling)
    jsr SdEmitWorldXY13
    lda $0E
    clc
    adc #$03
    tax
    lda #$02
    jsr SdEmitCf13          ; +3..+4: floor row 9
@seg1_tail:
    lda $0E
    clc
    adc #$05
    tax
    lda #$01
    jsr SdEmitCf13          ; +5..+6: floor row 10
    lda $0E
    clc
    adc #$07
    tax
    lda #$08
    jsr SdEmitCf13          ; +7: restore floor row 11
    ldx $0E
    inx
    ldy #$06
    lda #$40
    jsr SdOrColMap13        ; +1..+6 floor raised
    jmp @adv8

; Seg 2: Overhead Bridge Gallery (7 cols, 4-wide high bridge/arch at row 6, column clear at +6)
@seg2:
    jsr SdNextRng13
    pha                     ; save RNG across SdEmitWorldXY13
    and #$01
    beq :+
    ldy #$73                ; bricks_2h
    .byte $2C
:   ldy #$63                ; bridge_2h
    ldx $0E
    inx
    lda #$60                ; +1..+4 at row 6 (rows 8..10 clear)
    jsr SdEmitWorldXY13
    pla
    and #$02
    bne @seg2_curt
    lda $0E
    clc
    adc #$02
    tax
    lda #$30
    ldy #$00                ; +2: window at row 3
    jsr SdEmitXYObj13
    beq @seg2_col
    bne @seg2_col
@seg2_curt:
    ldx $0E
    inx
    lda #$20
    ldy #$83                ; +1..+4: 4-wide curtains at row 2
    jsr SdEmitWorldXY13
@seg2_col:
    lda $0E
    clc
    adc #$06
    tax
    lda #$20
    ldy #$C8                ; +6: single column clear of bridge
    jsr SdEmitWorldXY13
    ldx $0E
    inx
    ldy #$04
    lda #$20
    jsr SdOrColMap13        ; +1..+4 row 6 blocks aerials
    jmp @adv7

; Seg 3: Curbed Lava Basin (9 cols: 2-wide cf=$01 curbs + 3-wide lava + 2-wide cf=$01 curb)
@seg3:
    ldx $0E
    inx
    lda #$01
    jsr SdEmitCf13          ; +1..+2: 2-wide stone curb (row 10)
    lda $0E
    clc
    adc #$03
    tax
    lda #$08
    jsr SdEmitCf13          ; +3: floor row 11 for lava
    lda $0E
    clc
    adc #$03
    tax
    lda #$F0
    ldy #$12                ; +3..+5: 3-wide lava_pit
    jsr SdEmitXYObj13
    jsr SdNextRng13
    and #$03
    beq @seg3_curbs         ; 25% bare vaulted lava
    cmp #$01
    beq @seg3_curt          ; 25% curtains over lava
    lda $0E
    clc
    adc #$04
    tax
    lda #$30
    ldy #$00                ; 50% centered window at row 3
    jsr SdEmitXYObj13
    beq @seg3_curbs
    bne @seg3_curbs
@seg3_curt:
    lda $0E
    clc
    adc #$03
    tax
    lda #$20
    ldy #$82                ; +3..+5: 3-wide curtains at row 2
    jsr SdEmitWorldXY13
@seg3_curbs:
    lda $0E
    clc
    adc #$06
    tax
    lda #$01
    jsr SdEmitCf13          ; +6..+7: 2-wide stone curb (row 10)
    lda $0E
    clc
    adc #$08
    tax
    lda #$08
    jsr SdEmitCf13          ; +8: restore flat floor
    ldx $0E
    inx
    ldy #$07
    lda #$40
    jsr SdOrColMap13        ; +1..+7 curb/lava unusable for grounded spawns
    lda $0E
    clc
    adc #$03
    tax
    lda #$03
    jsr SdMarkHazardBuf13   ; 4-col grounded safety buffer around +3..+5 lava
    jmp @adv9

; Seg 4: Framed Crumbly Bridge Crossing over Lava or Pit (FL >= 6) (9 cols)
@seg4:
    ldx $0E
    inx
    lda #$01
    jsr SdEmitCf13          ; +1..+2: 2-wide stone bridgehead (row 10)
    lda $0E
    clc
    adc #$03
    tax
    lda #$08
    jsr SdEmitCf13          ; +3: floor row 11 for lava/pit
    lda SD_FLOOR
    cmp #$06
    bcc @seg4_lava
    jsr SdNextRng13
    and #$01
    beq @seg4_lava
    lda SD_FLOOR_WORLD
    cmp #$05
    beq @seg4_pit_w5
    lda $0E
    clc
    adc #$03
    tax
    lda #$03
    jsr SdEmitPit13         ; W3/W4: +3..+5 3-wide pit (ox stays +3)
    lda $0E
    clc
    adc #$03
    tax
    lda #$A0
    ldy #$52                ; +3..+5: 3-wide crumbly_bridge at row 10
    jsr SdEmitWorldXY13
    jmp @seg4_exit_curb
@seg4_pit_w5:
    ; W5: emit pit ($06) + crumbly_bridge ($70) column-by-column so ox stays monotonic
    lda $0E
    clc
    adc #$03
    pha                     ; stack: col
    lda #$03
    sta SD_TMP2
@s4_w5_lp:
    pla
    pha
    tax
    lda #$80
    ldy #$06
    jsr SdEmitXYObj13
    pla
    pha
    tax
    lda #$A0
    ldy #$70
    jsr SdEmitXYObj13
    pla
    clc
    adc #$01
    pha
    dec SD_TMP2
    bne @s4_w5_lp
    pla
    jmp @seg4_exit_curb
@seg4_lava:
    lda $0E
    clc
    adc #$03
    tax
    lda #$F0
    ldy #$12                ; +3..+5: 3-wide lava_pit
    jsr SdEmitXYObj13
    lda $0E
    clc
    adc #$03
    tax
    lda #$A0
    ldy #$52                ; +3..+5: 3-wide crumbly_bridge at row 10
    jsr SdEmitWorldXY13
@seg4_exit_curb:
    lda $0E
    clc
    adc #$06
    tax
    lda #$01
    jsr SdEmitCf13          ; +6..+7: 2-wide stone bridgehead (row 10)
    lda $0E
    clc
    adc #$08
    tax
    lda #$08
    jsr SdEmitCf13          ; +8: restore flat floor
    ldx $0E
    inx
    ldy #$07
    lda #$40
    jsr SdOrColMap13        ; +1..+7 curb/bridge/hazard
    lda $0E
    clc
    adc #$03
    tax
    lda #$03
    jsr SdMarkHazardBuf13   ; 4-col grounded safety buffer around +3..+5
    jmp @adv9

; Seg 5: Skybridge Overpass over Curbed Lava (8 cols)
@seg5:
    ldx $0E
    inx
    lda #$01
    jsr SdEmitCf13          ; +1..+2: 2-wide stone curb (row 10)
    ldx $0E
    inx
    inx
    lda #$50
    ldy #$63                ; +2..+5: 4-wide bridge_2h at row 5 (rows 7..9 clear above row 10)
    jsr SdEmitWorldXY13
    lda $0E
    clc
    adc #$03
    tax
    lda #$08
    jsr SdEmitCf13          ; +3: floor row 11 for lava
    lda $0E
    clc
    adc #$03
    tax
    lda #$F0
    ldy #$11                ; +3..+4: 2-wide lava_pit underneath
    jsr SdEmitXYObj13
    lda $0E
    clc
    adc #$05
    tax
    lda #$01
    jsr SdEmitCf13          ; +5..+6: 2-wide stone curb (row 10)
    lda $0E
    clc
    adc #$07
    tax
    lda #$08
    jsr SdEmitCf13          ; +7: restore flat floor
    ldx $0E
    inx
    ldy #$06
    lda #$40
    jsr SdOrColMap13        ; +1..+6 curb/lava
    ldx $0E
    inx
    inx
    ldy #$04
    lda #$20
    jsr SdOrColMap13        ; +2..+5 bridge at row 5 blocks aerials
    lda $0E
    clc
    adc #$03
    tax
    lda #$02
    jsr SdMarkHazardBuf13   ; 4-col grounded safety buffer around +3..+4 lava
    jmp @adv8

; Seg 6: Stepped Masonry Block Set (8 cols: pyramid, twin 2x2, or 2x2 + pedestal)
@seg6:
    jsr SdNextRng13
    and #$03
    cmp #$02
    beq @seg6_twin
    cmp #$03
    beq @seg6_ped
    ; Variant A (50%): 2-wide row10 + 2-wide rows9..10 + 2-wide row10
    ldx $0E
    inx
    lda #$A0
    ldy #$21
    jsr SdEmitXYObj13
    lda $0E
    clc
    adc #$03
    tax
    lda #$90
    ldy #$71
    jsr SdEmitWorldXY13
    lda $0E
    clc
    adc #$05
    tax
    lda #$A0
    ldy #$21
    jsr SdEmitXYObj13
    beq @seg6_colmap
    bne @seg6_colmap
@seg6_twin:
    ; Variant B (25%): twin 2x2 masonry blocks (+1..+2 and +5..+6) separated by 2-col center gap
    ldx $0E
    inx
    lda #$90
    ldy #$71
    jsr SdEmitWorldXY13
    lda $0E
    clc
    adc #$05
    tax
    lda #$90
    ldy #$71
    jsr SdEmitWorldXY13
    beq @seg6_colmap
    bne @seg6_colmap
@seg6_ped:
    ; Variant C (25%): 2x2 masonry (+1..+2) + window (+4 row 4) + 2-wide pedestal (+5..+6 row 10)
    ldx $0E
    inx
    lda #$90
    ldy #$71
    jsr SdEmitWorldXY13
    lda $0E
    clc
    adc #$04
    tax
    lda #$40
    ldy #$00
    jsr SdEmitXYObj13
    lda $0E
    clc
    adc #$05
    tax
    lda #$A0
    ldy #$41
    jsr SdEmitXYObj13
@seg6_colmap:
    ldx $0E
    inx
    ldy #$06
    lda #$40
    jsr SdOrColMap13        ; +1..+6 block set
    jmp @adv8

; Seg 7: Vaulted Ceiling Combat Hall via cf=$0B/$0C (6 cols, open flat floor)
@seg7:
    jsr SdNextRng13
    and #$01
    pha                     ; save RNG across SdEmitCf13
    ldx $0E
    inx
    lda #$0B
    jsr SdEmitCf13          ; +1: ceiling rows 0..4
    pla
    bne :+
    ldx $0E
    inx
    inx
    lda #$0C
    jsr SdEmitCf13          ; +2..+4: lower ceiling rows 0..5
:   lda $0E
    clc
    adc #$05
    tax
    lda #$08
    jsr SdEmitCf13          ; +5: restore normal ceiling
    ldx $0E
    inx
    ldy #$04
    lda #$20
    jsr SdOrColMap13        ; +1..+4 low ceiling blocks aerials
    jmp @adv6

; Seg 8: Breakable Palace Wall (7 cols: 2-wide steps + 2-wide breakable_2h)
@seg8:
    ldx $0E
    inx
    lda #$A0
    ldy #$21                ; +1..+2: 2-wide brick step at row 10
    jsr SdEmitXYObj13
    jsr SdNextRng13
    and #$01
    beq @seg8_no_roof
    lda $0E
    clc
    adc #$03
    tax
    lda #$50
    ldy #$21                ; +3..+4: optional 2-wide overhead arch at row 5
    jsr SdEmitXYObj13
    lda $0E
    clc
    adc #$03
    tax
    ldy #$02
    lda #$20
    jsr SdOrColMap13
@seg8_no_roof:
    lda $0E
    clc
    adc #$03
    tax
    lda #$90
    ldy #$91                ; +3..+4: 2-wide breakable_2h at rows 9..10
    jsr SdEmitWorldXY13
    lda $0E
    clc
    adc #$05
    tax
    lda #$A0
    ldy #$21                ; +5..+6: 2-wide brick step at row 10
    jsr SdEmitXYObj13
    ldx $0E
    inx
    ldy #$06
    lda #$40
    jsr SdOrColMap13        ; +1..+6 block set
    jmp @adv8

; Seg 9: Twin-Span Lava Causeway (10 cols: 2-wide curbs + 2-wide crumbly + 2-wide solid pier, random order)
@seg9:
    ldx $0E
    inx
    lda #$01
    jsr SdEmitCf13          ; +1..+2: 2-wide stone bridgehead (row 10)
    lda $0E
    clc
    adc #$03
    tax
    lda #$08
    jsr SdEmitCf13          ; +3: floor row 11 for lava
    lda $0E
    clc
    adc #$03
    tax
    lda #$F0
    ldy #$13                ; +3..+6: 4-wide lava_pit
    jsr SdEmitXYObj13
    jsr SdNextRng13
    and #$01
    bne @seg9_pier_first
    lda $0E
    clc
    adc #$03
    tax
    lda #$A0
    ldy #$51                ; +3..+4: 2-wide crumbly_bridge at row 10
    jsr SdEmitWorldXY13
    lda $0E
    clc
    adc #$05
    tax
    lda #$90
    ldy #$21                ; +5..+6: 2-wide solid refuge pier at row 9
    jsr SdEmitXYObj13
    beq @seg9_curb_r
    bne @seg9_curb_r
@seg9_pier_first:
    lda $0E
    clc
    adc #$03
    tax
    lda #$90
    ldy #$21                ; +3..+4: 2-wide solid refuge pier at row 9
    jsr SdEmitXYObj13
    lda $0E
    clc
    adc #$05
    tax
    lda #$A0
    ldy #$51                ; +5..+6: 2-wide crumbly_bridge at row 10
    jsr SdEmitWorldXY13
@seg9_curb_r:
    lda $0E
    clc
    adc #$07
    tax
    lda #$01
    jsr SdEmitCf13          ; +7..+8: 2-wide stone bridgehead (row 10)
    lda $0E
    clc
    adc #$09
    tax
    lda #$08
    jsr SdEmitCf13          ; +9: restore flat floor
    ldx $0E
    inx
    ldy #$08
    lda #$40
    jsr SdOrColMap13        ; +1..+8 curb/lava/bridge
    lda $0E
    clc
    adc #$03
    tax
    lda #$04
    jsr SdMarkHazardBuf13   ; 4-col grounded safety buffer around +3..+6 lava
    jmp @adv10

; Seg 10: Battlement Dais via cf=$01 -> $03 -> $01 -> $08 (8 cols)
@seg10:
    ldx $0E
    inx
    lda #$01
    jsr SdEmitCf13          ; +1..+2: floor row 10
    lda $0E
    clc
    adc #$03
    tax
    lda #$03
    jsr SdEmitCf13          ; +3..+4: floor row 8
    lda SD_FLOOR_WORLD
    cmp #$05
    beq @seg10_w5_win
    lda $0E
    clc
    adc #$03
    tax
    lda #$60
    ldy #$09                ; +3: statue on top of row-8 dais (W3/W4 non-solid)
    jsr SdEmitWorldXY13
    beq @seg10_after_decor
    bne @seg10_after_decor
@seg10_w5_win:
    lda $0E
    clc
    adc #$03
    tax
    lda #$40
    ldy #$00                ; +3: window above dais in W5 (avoids solid $4B Fokka base)
    jsr SdEmitXYObj13
@seg10_after_decor:
    lda $0E
    clc
    adc #$05
    tax
    lda #$01
    jsr SdEmitCf13          ; +5..+6: floor row 10
    lda $0E
    clc
    adc #$07
    tax
    lda #$08
    jsr SdEmitCf13          ; +7: restore floor row 11
    ldx $0E
    inx
    ldy #$06
    lda #$40
    jsr SdOrColMap13        ; +1..+6 raised stone floor
    jmp @adv8

; Seg 11: Two-Deck Ledge Formation (8 cols: 5-wide row 9 deck + centered row 7 balcony, varied width/material)
@seg11:
    ldx $0E
    inx
    inx
    lda #$90
    ldy #$24                ; +2..+6: 5-wide lower deck at row 9
    jsr SdEmitXYObj13
    jsr SdNextRng13
    pha                     ; save RNG
    and #$01
    beq :+
    lda #$01                ; 2-wide (+3..+4)
    .byte $2C
:   lda #$02                ; 3-wide (+3..+5), always keeps +2 and +6 open above row 9
    sta SD_TMP0
    pla
    and #$02
    beq :+
    lda #$40                ; pedestal_1h
    .byte $2C
:   lda #$20                ; bricks_1h
    ora SD_TMP0
    tay
    lda $0E
    clc
    adc #$03
    tax
    lda #$70                ; row 7
    jsr SdEmitXYObj13
    ldx $0E
    inx
    inx
    ldy #$05
    lda #$40
    jsr SdOrColMap13        ; +2..+6 raised ledge
    jmp @adv8

; Seg 12: False-Brick Vaulted Passage (7 cols, FL >= 2)
@seg12:
    ldx $0E
    inx
    lda #$60
    ldy #$73                ; +1..+4: 4-wide bricks_2h header (rows 6..7)
    jsr SdEmitWorldXY13
    ldx $0E
    inx
    inx
    lda #$90
    ldy #$A1                ; +2..+3: 2-wide false_bricks_2h (rows 9..10, pass-through)
    jsr SdEmitWorldXY13
    ldx $0E
    inx
    ldy #$04
    lda #$20
    jsr SdOrColMap13        ; +1..+4 row 6 blocks aerials
    ldx $0E
    inx
    inx
    ldy #$02
    lda #$40
    jsr SdOrColMap13        ; +2..+3 keep grounded enemies out of false wall
    jmp @adv7

; Seg 13: Wide Elevated Palace Ledge (7 cols, width 3 or 4, row 6 or 7, open floor below)
@seg13:
    jsr SdNextRng13
    sta SD_TMP0             ; bit 0 = width (3 or 4), bits 1..2 = material, bit 3 = row (6 or 7)
    ldy #$02                ; w1 = 2 (width 3)
    and #$01
    beq :+
    ldy #$03                ; w1 = 3 (width 4)
:   sty SD_TMP3
    lda SD_TMP0
    lsr
    and #$03
    cmp #$02
    beq @s13_bridge
    cmp #$01
    beq @s13_ped
    lda #$20                ; bricks_1h
    bne @s13_got_mat
@s13_ped:
    lda #$40                ; pedestal_1h
    bne @s13_got_mat
@s13_bridge:
    lda #$60                ; bridge_2h (always row 6 -> rows 6..7)
@s13_got_mat:
    ora SD_TMP3
    pha                     ; stack: obj
    and #$F0
    cmp #$60
    beq @s13_r6
    lda SD_TMP0
    and #$08
    bne @s13_r7
@s13_r6:
    lda #$60
    .byte $2C
@s13_r7:
    lda #$70
    pha                     ; stack: obj, row<<4
    ldx $0E
    inx
    inx
    ldy SD_TMP3
    iny
    lda #$20
    jsr SdOrColMap13        ; +2..+4/+5 aerials clear of elevated ledge
    pla                     ; row<<4
    sta SD_TMP0
    pla                     ; obj
    tay
    ldx $0E
    inx
    inx
    lda SD_TMP0
    jsr SdEmitWorldXY13
    lda $0E
    clc
    adc #$03
    tax
    lda #$30
    ldy #$00                ; +3: window at row 3 above ledge
    jsr SdEmitXYObj13
    jmp @adv7

; Seg 14: Open Window & Curtain Gallery (7 cols, zero floor blocks, 3 variants)
@seg14:
    jsr SdNextRng13
    and #$03
    cmp #$02
    beq @seg14_curt
    cmp #$03
    beq @seg14_twincol
    ; Variant A: window (+1) + center column (+3) + window (+5)
    ldx $0E
    inx
    lda #$40
    ldy #$00
    jsr SdEmitXYObj13
    lda $0E
    clc
    adc #$03
    tax
    lda #$20
    ldy #$C8
    jsr SdEmitWorldXY13
    lda $0E
    clc
    adc #$05
    tax
    lda #$40
    ldy #$00
    jsr SdEmitXYObj13
    jmp @adv7
@seg14_curt:
    ; Variant B: 5-wide curtains (+1..+5 row 2) + center column (+3)
    ldx $0E
    inx
    lda #$20
    ldy #$84
    jsr SdEmitWorldXY13
    lda $0E
    clc
    adc #$03
    tax
    lda #$20
    ldy #$C8
    jsr SdEmitWorldXY13
    jmp @adv7
@seg14_twincol:
    ; Variant C: column (+1) + centered window (+3) + column (+5)
    ldx $0E
    inx
    lda #$20
    ldy #$C8
    jsr SdEmitWorldXY13
    lda $0E
    clc
    adc #$03
    tax
    lda #$40
    ldy #$00
    jsr SdEmitXYObj13
    lda $0E
    clc
    adc #$05
    tax
    lda #$20
    ldy #$C8
    jsr SdEmitWorldXY13
    jmp @adv7

; Seg 15: Heavy Masonry Archway / Overhead Skybridge (7 cols, zero floor blocks)
@seg15:
    jsr SdNextRng13
    and #$01
    bne @seg15_bridge
    ; Variant A: 4-wide bricks_2h arch at row 6 (+1..+4) + window (+3)
    ldx $0E
    inx
    lda #$60
    ldy #$73                ; +1..+4: bricks_2h at row 6 (rows 8..10 open)
    jsr SdEmitWorldXY13
    beq @seg15_decor
    bne @seg15_decor
@seg15_bridge:
    ; Variant B: 5-wide overhead skybridge (+1..+5) at row 6/7
    jsr SdNextRng13
    and #$01
    beq @s15_b2h
    lda #$70
    ldy #$54                ; 5-wide crumbly_bridge at row 7
    bne @s15_emit
@s15_b2h:
    lda #$60
    ldy #$64                ; 5-wide bridge_2h at row 6
@s15_emit:
    ldx $0E
    inx
    jsr SdEmitWorldXY13
@seg15_decor:
    lda $0E
    clc
    adc #$03
    tax
    lda #$30
    ldy #$00                ; +3: window at row 3
    jsr SdEmitXYObj13
    ldx $0E
    inx
    ldy #$05
    lda #$20
    jsr SdOrColMap13        ; +1..+5 row 6/7 blocks aerials
    jmp @adv7

; ---- Post-Pass Procedural Enemy Placer ($7000) ----
SdPlaceEnemies13:
    ; Pick palace enemy pool matching SD_FLOOR, world, and CHR bank
    lda SD_FLOOR
    cmp #$05
    bcs @not_easy
    lda #<SdPool_W3Easy
    sta $02
    lda #>SdPool_W3Easy
    sta $03
    bne @got_pool
@not_easy:
    lda SD_FLOOR_WORLD
    cmp #$03
    bne @not_w3
    lda SD_FLOOR_CHR
    cmp #$0B
    beq @pool_w3b
    lda #<SdPool_W3A
    sta $02
    lda #>SdPool_W3A
    sta $03
    bne @got_pool
@pool_w3b:
    lda #<SdPool_W3B
    sta $02
    lda #>SdPool_W3B
    sta $03
    bne @got_pool
@not_w3:
    cmp #$04
    bne @pool_w5
    lda #<SdPool_W4
    sta $02
    lda #>SdPool_W4
    sta $03
    bne @got_pool
@pool_w5:
    lda #<SdPool_W5
    sta $02
    lda #>SdPool_W5
    sta $03

@got_pool:
    ; Enemy count:
    ; - Arena: 3 (all placed inside verified Arena bounds; SD_ARENA_QUOTA = actual count)
    ; - World 5 (Great Palace strata): 2 (or 2..3 in 48-col non-elevator rooms)
    ; - FL <= 3 or 32-col elevator rooms ($0C): 2 (elevator $13 already takes a slot)
    ; - Otherwise: 2..3 (32-col) or 3..4 (48-col)
    lda SD_ROOM_FLAGS
    and #$20
    beq @not_arena_cnt
    lda #$03
    bne @set_cnt
@not_arena_cnt:
    lda SD_FLOOR_WORLD
    cmp #$05
    bne @not_w5_cnt
    lda $09
    cmp #48
    bcc @cnt_2
    lda SD_ROOM_FLAGS
    and #$0C
    bne @cnt_2
    jsr SdNextRng13
    and #$01
    clc
    adc #$02
    bne @set_cnt
@not_w5_cnt:
    lda SD_FLOOR
    cmp #$04
    bcc @cnt_2_elev
    lda $09
    cmp #48
    bcs @cnt_3_4
    lda SD_ROOM_FLAGS
    and #$0C
    bne @cnt_2
    beq @cnt_2_3
@cnt_2_elev:
    lda SD_ROOM_FLAGS
    and #$0C
    bne @cnt_2
@cnt_2_3:
    jsr SdNextRng13
    and #$01
    clc
    adc #$02
    bne @set_cnt
@cnt_3_4:
    jsr SdNextRng13
    and #$01
    clc
    adc #$03
    bne @set_cnt
@cnt_2:
    lda #$02
@set_cnt:
    sta SD_TMP2             ; count
    lda #$01
    sta SD_TMP3             ; write_idx into $7000

@en_loop:
    lda SD_TMP2
    bne :+
    jmp @en_done
:   lda #$00
    sta $04                 ; aerial-fallback guard (0 = primary, 1 = fallback used)
    jsr SdNextRng13
    and #$07
    tay
    lda ($02),y
    sta SD_TMP0             ; raw enemy_id (bit 7 = aerial)

    ; Try up to 32 candidate columns in [4 .. width-1] (SD_COL_MAP filters walls/hazards)
    lda #32
    sta SD_TMP1
@try_col:
    jsr SdNextRng13
    ldx $09
    cpx #33
    bcc @mask32
    and #$3F                ; 0..63 for 48-col rooms
    bpl @chk_col
@mask32:
    and #$1F                ; 0..31 for 32-col rooms
@chk_col:
    cmp $09
    bcc :+
    jmp @retry
:   cmp #$04
    bcs :+
    jmp @retry              ; keep left entry/doorway clear (cols 0..3)
:   tax
    lda SD_COL_MAP,x
    bmi @retry              ; bit 7 = blocked (elevator/entry/solid/occupied)
    bit SD_TMP0
    bmi @aerial_ok
    ; Grounded: must be dry flat floor away from lava/pit buffers (bit 6==0, bit 4==0, floor==11)
    and #$5F
    cmp #$0B
    bne @retry
    lda #$70                ; Y_FLOOR ($7 << 4)
    bne @emit_en
@aerial_ok:
    and #$20                ; skip mid-air vault perch obstruction
    bne @retry
    lda SD_ROOM_FLAGS
    and #$08                ; skip elev_up shaft page (Page 1 if conn[R]==$FC, else Page 0)
    beq @aerial_place
    lda $6AFF
    cmp #$FC
    beq @skip_p1
    cpx #16
    bcc @retry
    bcs @aerial_place
@skip_p1:
    cpx #16
    bcs @retry
@aerial_place:
    lda #$30                ; Y_MID ($3 << 4)
@emit_en:
    ; Mark column and immediate neighbors occupied so enemies spread across screens
    pha
    lda SD_COL_MAP,x
    ora #$80
    sta SD_COL_MAP,x
    cpx #$05
    bcc :+
    lda SD_COL_MAP-1,x
    ora #$80
    sta SD_COL_MAP-1,x
:   inx
    cpx $09
    bcs :+
    lda SD_COL_MAP,x
    ora #$80
    sta SD_COL_MAP,x
:   dex
    ; A = y_idx<<4, X = col, SD_TMP0 & $3F = enemy_id
    txa
    and #$0F
    sta SD_TMP1
    pla
    ora SD_TMP1
    ldy SD_TMP3
    sta $7000,y
    txa
    and #$30
    asl
    asl
    sta SD_TMP1
    lda SD_TMP0
    and #$3F
    ora SD_TMP1
    sta $7001,y
    iny
    iny
    sty SD_TMP3
    dec SD_TMP2
    jmp @en_loop
@retry:
    dec SD_TMP1
    beq :+
    jmp @try_col
:   ; If grounded spawn could not find a safe dry column, fall back once to an aerial from the pool
    lda $04
    bne @give_up_en
    bit SD_TMP0
    bmi @give_up_en
    lda #$01
    sta $04
    ldy #$07
@find_aer:
    lda ($02),y
    bmi @found_aer
    dey
    bpl @find_aer
@give_up_en:
    dec SD_TMP2
    jmp @en_loop
@found_aer:
    sta SD_TMP0
    lda #32
    sta SD_TMP1
    jmp @try_col

@en_done:
    ; Wing dead-end secret cache: when R2 is a dead-end wing (SD_EXIT_ROOM == 1),
    ; 75% chance to spawn a bonus Fairy, Red/Blue Magic Jar, or P-Bag near the sealed far end.
    lda SD_FLOOR
    beq @no_cache_j
    lda $08
    cmp #$02
    bne @no_cache_j
    lda SD_EXIT_ROOM
    cmp #$01
    bne @no_cache_j
    lda SD_ROOM_FLAGS
    and #$20
    bne @no_cache_j
    jsr SdNextRng13
    and #$03
    bne @cache_find
@no_cache_j:
    jmp @no_cache
@cache_find:
    ; Find dry flat floor col near sealed far end ($6B04 == $FC -> left end; else right end)
    lda $6B04
    cmp #$FC
    beq @cache_scan_l
    lda $09
    sec
    sbc #$05
    tax
@cache_lp_r:
    lda SD_COL_MAP,x
    bmi @cache_next_r
    and #$5F
    cmp #$0B
    beq @cache_place
@cache_next_r:
    dex
    cpx #$04
    bcs @cache_lp_r
    bcc @no_cache
@cache_scan_l:
    ldx #$04
@cache_lp_l:
    lda SD_COL_MAP,x
    bmi @cache_next_l
    and #$5F
    cmp #$0B
    beq @cache_place
@cache_next_l:
    inx
    txa
    clc
    adc #$04
    cmp $09
    bcc @cache_lp_l
    bcs @no_cache
@cache_place:
    ; X = cache col. Roll kind 0..3: Fairy ($00), Red Jar ($91), Blue Jar ($90), P-Bag ($8C/$8D)
    txa
    pha
    jsr SdNextRng13
    and #$03
    beq @cache_fairy
    cmp #$01
    beq @cache_red_jar
    cmp #$02
    beq @cache_blue_jar
    lda #$8C                ; 200P P-Bag (500P on FL >= 10)
    ldy SD_FLOOR
    cpy #10
    bcc @cache_set_jar
    lda #$8D
    bne @cache_set_jar
@cache_red_jar:
    lda #$91
    bne @cache_set_jar
@cache_blue_jar:
    lda #$90
@cache_set_jar:
    sta SD_BARGAIN_STATE
    lda #$01                ; pickup item eid
    ldy #$70                ; Y_FLOOR
    bne @cache_write
@cache_fairy:
    lda #$00                ; Fairy eid
    ldy #$50                ; Y_LOW ($90)
@cache_write:
    sta SD_TMP0             ; eid ($00 or $01)
    sty SD_TMP1             ; y_idx << 4
    pla
    tax
    lda SD_COL_MAP,x
    ora #$80
    sta SD_COL_MAP,x
    txa
    and #$0F
    ora SD_TMP1
    ldy SD_TMP3
    sta $7000,y
    txa
    and #$30
    asl
    asl
    ora SD_TMP0
    sta $7001,y
    iny
    iny
    sty SD_TMP3
@no_cache:
    lda SD_TMP3
    sta $7000
    lda SD_ROOM_FLAGS
    and #$20
    beq :+
    lda SD_TMP3
    sec
    sbc #$01
    lsr
    sta SD_ARENA_QUOTA
    lda #$00
    sta SD_ARENA_LEFT
:   rts
