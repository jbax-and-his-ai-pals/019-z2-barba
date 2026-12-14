; Dark Souls-style bottom boss health bar (Bank 4).
; Renders boss name above a 24-tile (192 px) horizontal bar at $2400 rows 0-2,
; displayed at scanline 215 via MMC3 IRQ + R1 CHR bank 156.
; On hit, the lost portion flashes white and drains smoothly right-to-left.

SOULS_ACTIVE      = $6352
SOULS_PHASE       = $6353
SOULS_BOSS_IDX    = $6354
SOULS_RED_STEPS   = $6355
SOULS_WHITE_STEPS = $6356
SOULS_HOLD_TIMER  = $6357
SOULS_DRAWN_RED   = $6358
SOULS_DRAWN_WHT   = $6359
SOULS_PREV_RED    = $635A
SOULS_SAVED_BG    = $635B
SOULS_BG_DIRTY    = $635C
SOULS_BG_VALID    = $635D

.export SOULS_SAVED_BG, SOULS_BG_DIRTY, SOULS_BG_VALID

.segment "BANK1_GEAR"
SoulsRedBase:
    .byte 0, 5, 9, 12, 14

.segment "BANK1_PAD2"
SoulsGapW48:
    lda SOULS_RED_STEPS
    cmp #48
    lda #$E4                 ; white | 2px gap | empty (LDA preserves C)
    bcc @done
    lda #$E1                 ; red | 2px gap | empty
@done:
    rts

.segment "BANK1_SOULS"

; Input on stack (from DrawBossMeter4): HP (0 if dead, $FF if inactive); Y = boss index (0..7).
; Returns to Bank 6 via $FFCC.
SoulsBossBar1:
    pla
    ldx VANQ_STATE
    beq @no_vanq
    jmp VanqHop1
@no_vanq:
    cmp #$FF
    bne @active
    lda #$00
    sta SOULS_ACTIVE
    sta SOULS_PHASE
    sta SOULS_BG_VALID
    jmp @return6

@active:
    sty SOULS_BOSS_IDX
    pha
    cpy #5
    beq :+
    cpy #7
    bcs :+
    lda SOULS_PHASE
    beq @do_remap
    lda #$05
    sta $64D5
    sta $8000
    lda BossSprR5Bank,y
    sta $8001
    bne :+
@do_remap:
    jsr RemapBossSpr1
:
    pla
    cmp #$00
    beq @dead
    ldy SOULS_BOSS_IDX
    jsr ComputeSoulsSteps
    jmp @update_state
@dead:
    lda #$00
@update_state:
    sta SOULS_RED_STEPS
    lda SOULS_PHASE
    bne @running
    ; First frame of this boss fight: initialize state.
    lda SOULS_RED_STEPS
    sta SOULS_WHITE_STEPS
    sta SOULS_PREV_RED
    lda #$00
    sta SOULS_HOLD_TIMER
    lda #$FF
    sta SOULS_DRAWN_RED
    sta SOULS_DRAWN_WHT
    lda #$01
    sta SOULS_PHASE
    bne @queue_ppu

@running:
    ; Detect new damage -> trigger white hold timer.
    lda SOULS_RED_STEPS
    cmp SOULS_PREV_RED
    bcs @no_new_hit
    sta SOULS_PREV_RED
    lda #14
    sta SOULS_HOLD_TIMER
    bne @check_drain
@no_new_hit:
    sta SOULS_PREV_RED
@check_drain:
    lda SOULS_RED_STEPS
    cmp SOULS_WHITE_STEPS
    bcc @white_above
    ; Snaps up if healed or phase-reset.
    sta SOULS_WHITE_STEPS
    lda #$00
    sta SOULS_HOLD_TIMER
    beq @check_dead_done
@white_above:
    lda SOULS_HOLD_TIMER
    beq @shrink
    dec SOULS_HOLD_TIMER
    jmp @queue_ppu
@shrink:
    dec SOULS_WHITE_STEPS
@check_dead_done:
    lda SOULS_RED_STEPS
    ora SOULS_WHITE_STEPS
    bne @queue_ppu
    ; Boss dead and white drain finished: hide bar cleanly.
    lda #$00
    sta SOULS_ACTIVE
    sta SOULS_PHASE
    sta SOULS_BG_VALID
@return6:
    lda #$06
    jmp $FFCC

@queue_ppu:
    lda $0725
    bne @ppu_busy_near
    lda $0362
    bne @ppu_busy_near
    lda $0301
    cmp #$0E            ; yield when buffer 0 has >= 2 pending PPU packets so VBlank never overflows
    bcs @ppu_busy_near
    lda SOULS_PHASE
    cmp #$01
    bne :+
    jmp @init_row0
:
    cmp #$02
    bne :+
    jmp @init_row1
:
    cmp #$03
    bne :+
    lda #$40
    ldy #$04
    jmp @init_blank_row
:
    cmp #$04
    bne :+
    lda #$60
    ldy #$05
    jmp @init_blank_row
:
    ; Phase 5 (live): rows 0..3 have flushed ($0725 == 0), so safe to enable IRQ split.
    lda #$01
    sta SOULS_ACTIVE
    ; Redraw only the changed bar tiles [min_tile..max_tile].
    lda SOULS_RED_STEPS
    cmp SOULS_DRAWN_RED
    bne @redraw_bar
    lda SOULS_WHITE_STEPS
    cmp SOULS_DRAWN_WHT
    bne @redraw_bar
@ppu_busy_near:
    jmp @return6
@redraw_bar:
    ; Find first changed step = min(RED, DRAWN_RED) if red changed, else min(WHT, DRAWN_WHT).
    lda SOULS_RED_STEPS
    cmp SOULS_DRAWN_RED
    beq @only_white
    bcc :+
    lda SOULS_DRAWN_RED
:
    lsr
    lsr
    sta $04                  ; start_tile (0..23)
    jmp @find_end
@only_white:
    lda SOULS_WHITE_STEPS
    cmp SOULS_DRAWN_WHT
    bcc :+
    lda SOULS_DRAWN_WHT
:
    lsr
    lsr
    sta $04                  ; start_tile (0..23)
@find_end:
    ; Last changed step = max(WHT, DRAWN_WHT, RED, DRAWN_RED) - 1 (clamped >= 0).
    lda SOULS_WHITE_STEPS
    cmp SOULS_DRAWN_WHT
    bcs :+
    lda SOULS_DRAWN_WHT
:
    cmp SOULS_RED_STEPS
    bcs :+
    lda SOULS_RED_STEPS
:
    cmp SOULS_DRAWN_RED
    bcs :+
    lda SOULS_DRAWN_RED
:
    beq :+
    sec
    sbc #$01
:
    lsr
    lsr
    cmp #24
    bcc :+
    lda #23
:
    sta $05                  ; end_tile (0..23)
    ; Clamp start_tile <= 23 and end_tile >= start_tile.
    lda $04
    cmp #24
    bcc :+
    lda #23
    sta $04
:
    lda $05
    cmp $04
    bcs :+
    lda $04
    sta $05
:
    ; Convert logical tile indices (0..23) to nametable columns (3..14, 16..27).
    lda $04
    cmp #12
    adc #3                  ; C=0 -> +3 (3..14), C=1 -> +4 (16..27)
    sta $04
    lda $05
    cmp #12
    adc #3
    ; Include center gap col 15 whenever redraw touches col 14 or col 16.
    ldy $04
    cpy #16
    bne :+
    dec $04
:
    cmp #14
    bne :+
    lda #15
:
    sec
    sbc $04
    clc
    adc #$01
    sta $06                  ; count (1..25)
    sta $0365
    lda #$24
    sta $0363
    lda #$20
    clc
    adc $04
    sta $0364
    ldx #$00
    jsr FillSoulsBarCols
    lda #$FF
    sta $0366,x
    txa
    clc
    adc #$04
    sta $0362
    lda #$01
    sta $0725
    lda SOULS_RED_STEPS
    sta SOULS_DRAWN_RED
    lda SOULS_WHITE_STEPS
    sta SOULS_DRAWN_WHT
@ppu_busy:
    jmp @return6

@init_row0:
    lda #$24
    sta $0363
    lda #$00
    sta $0364
    lda #32
    sta $0365
    ldx #31
    lda #$80
:
    sta $0366,x
    dex
    bpl :-
    ; Copy boss name at column 3 ($0366 + 3 = $0369), aligned with the bar's left endcap.
    ldy SOULS_BOSS_IDX
    cpy #$02
    bne @name_idx_ok
    lda $056B
    cmp #$06
    bne @name_idx_ok
    ldy #$08
@name_idx_ok:
    lda SoulsNamePtrLo,y
    sta $00
    lda SoulsNamePtrHi,y
    sta $01
    ldx #$03
@name_copy:
    ldy #$00
@name_loop:
    lda ($00),y
    beq @name_done
    sta $0366,x
    inx
    iny
    bne @name_loop
@name_done:
    lda #$FF
    sta $0366+32
    lda #36
    sta $0362
    lda #$01
    sta $0725
    lda #$02
    sta SOULS_PHASE
    jmp @return6

@init_row1:
    lda #$24
    sta $0363
    lda #$20
    sta $0364
    lda #32
    sta $0365
    lda #$80
    sta $0366
    sta $0367
    lda #$92                 ; left bar left endcap
    sta $0368
    lda #$03
    sta $04
    lda #25
    sta $06
    ldx #$03
    jsr FillSoulsBarCols
    lda #$93                 ; right endcap
    sta $0366+28
    lda #$80
    sta $0366+29
    sta $0366+30
    sta $0366+31
    lda #$FF
    sta $0366+32
    lda #36
    sta $0362
    lda #$01
    sta $0725
    lda SOULS_RED_STEPS
    sta SOULS_DRAWN_RED
    lda SOULS_WHITE_STEPS
    sta SOULS_DRAWN_WHT
    lda #$03
    sta SOULS_PHASE
    jmp @return6

; Input: A = nametable row low byte ($40 for row 2, $60 for row 3), Y = next SOULS_PHASE.
@init_blank_row:
    sta $0364
    sty SOULS_PHASE
    lda #$24
    sta $0363
    lda #32
    sta $0365
    ldx #31
    lda #$80
:
    sta $0366,x
    dex
    bpl :-
    lda #$FF
    sta $0366+32
    lda #36
    sta $0362
    lda #$01
    sta $0725
    jmp @return6

; Input: $04 = starting nametable column (3..27), $06 = column count (1..25),
;        X = starting offset in $0366.
; Writes single continuous bar with an 8px empty-bar gap ($94) at col 15,
; based on SOULS_RED_STEPS and SOULS_WHITE_STEPS (0..96). Advances X by count.
FillSoulsBarCols:
@col_loop:
    lda $04
    cmp #15
    beq @gap_tile
    bcc @left_half
    sbc #4                   ; C=1: col 16..27 -> logical tile 12..23
    bne @calc_tile
@left_half:
    sec
    sbc #3                   ; col 3..14 -> logical tile 0..11
@calc_tile:
    asl
    asl
    sta $07                  ; tile_base = logical_tile * 4
    ; r = clamp(RED - tile_base, 0, 4)
    lda SOULS_RED_STEPS
    sec
    sbc $07
    bcs :+
    lda #$00
:
    cmp #$04
    bcc :+
    lda #$04
:
    sta $02
    ; total_fill = clamp(WHT - tile_base, 0, 4)
    lda SOULS_WHITE_STEPS
    sec
    sbc $07
    bcs :+
    lda #$00
:
    cmp #$04
    bcc :+
    lda #$04
:
    sec
    sbc $02
    bcs :+
    lda #$00
:
    sta $03                  ; w
    txa
    pha
    ldx $02
    lda SoulsRedBase,x
    clc
    adc $03
    adc #$94
    sta $02
    pla
    tax
    lda $02
    bne @store_col
@gap_tile:
    lda SOULS_WHITE_STEPS
    cmp #48
    bcc @gap_empty
    beq @gap_w48
    lda SOULS_RED_STEPS
    cmp #48
    beq @gap_rw
    lda #$E0                 ; white | 2px gap | white (LDA preserves C)
    bcc @store_col
    lda #$DE                 ; red | 2px gap | red
    bne @store_col
@gap_rw:
    lda #$DF                 ; red | 2px gap | white
    bne @store_col
@gap_w48:
    jsr SoulsGapW48
    bne @store_col
@gap_empty:
    lda #$94
@store_col:
    sta $0366,x
    inx
    inc $04
    dec $06
    beq :+
    jmp @col_loop
:
    rts

; Input: A = HP (>0), Y = boss index (0..7). Output: A = steps (1..96).
ComputeSoulsSteps:
    cpy #0
    beq @mul3
    cpy #1
    beq @mul2
    cpy #3
    beq @mul2
    cpy #2
    beq @mul4_div3
    cpy #4
    beq @mul2_div3
    cpy #7
    beq @mul12
    ; cpy #5 or #6 (MaxHP = 192 -> HP / 2)
    lsr
    bne @done
    lda #$01
@done:
    rts
@mul3:
    sta $00
    asl
    clc
    adc $00
    rts
@mul2:
    asl
    rts
@mul12:
    asl
    asl
    sta $00
    asl
    clc
    adc $00
    rts
@mul4_div3:
    ; HP * 4 / 3 (HP <= 72 -> 2*HP <= 144, reuse SoulsMul2Div3Table)
    asl
@mul2_div3:
    ; A = HP (1..144). Returns max(1, (A * 2) / 3).
    ldx #$00
@div3_loop:
    cmp #$03
    bcc @div3_rem
    sbc #$03
    inx
    inx
    bne @div3_loop      ; always taken (max X = 96)
@div3_rem:
    cmp #$02
    bcc :+
    inx
:
    txa
    bne :+
    lda #$01
:
    rts

; Font tile IDs ($81..$91): A B C D E G H I K L M N O R S T U
.define SF_A $81
.define SF_B $82
.define SF_C $83
.define SF_D $84
.define SF_E $85
.define SF_G $86
.define SF_H $87
.define SF_I $88
.define SF_K $89
.define SF_L $8A
.define SF_M $8B
.define SF_N $8C
.define SF_O $8D
.define SF_R $8E
.define SF_S $8F
.define SF_T $90
.define SF_U $91
.define SF_SP $80
.define SF_CM $A3
.define SF_F $A4
.define SF_P $A5
.define SF_Q $A6
.define SF_W $A7
.define SF_X $A8
.define SF_Y $A9
.define SF_Z $AA
.define SF_V $AB

SoulsName0: .byte SF_H,SF_O,SF_R,SF_S,SF_E,SF_H,SF_E,SF_A,SF_D,SF_CM,SF_SP,SF_M,SF_A,SF_C,SF_E,SF_SP,SF_O,SF_F,SF_SP,SF_P,SF_A,SF_R,SF_A,SF_P,SF_A,0
SoulsName1: .byte SF_H,SF_E,SF_L,SF_M,SF_E,SF_T,SF_H,SF_E,SF_A,SF_D,SF_CM,SF_SP,SF_S,SF_W,SF_A,SF_M,SF_P,SF_SP,SF_S,SF_E,SF_N,SF_T,SF_I,SF_N,SF_E,SF_L,0
SoulsName2: .byte SF_R,SF_E,SF_B,SF_O,SF_N,SF_A,SF_C,SF_K,SF_CM,SF_SP,SF_I,SF_S,SF_L,SF_A,SF_N,SF_D,SF_SP,SF_L,SF_A,SF_N,SF_C,SF_E,SF_R,0
SoulsName3: .byte SF_C,SF_A,SF_R,SF_O,SF_C,SF_K,SF_CM,SF_SP,SF_W,SF_I,SF_Z,SF_A,SF_R,SF_D,SF_SP,SF_O,SF_F,SF_SP,SF_T,SF_H,SF_E,SF_SP,SF_M,SF_A,SF_Z,SF_E,0
SoulsName4: .byte SF_G,SF_O,SF_O,SF_M,SF_A,SF_CM,SF_SP,SF_T,SF_E,SF_R,SF_R,SF_O,SF_R,SF_SP,SF_O,SF_F,SF_SP,SF_T,SF_H,SF_E,SF_SP,SF_D,SF_E,SF_E,SF_P,0
.ifdef LINK_MODE
SoulsName5: .byte SF_B,SF_A,SF_R,SF_B,SF_A,SF_CM,SF_SP,SF_W,SF_Y,SF_R,SF_M,SF_SP,SF_O,SF_F,SF_SP,SF_L,SF_A,SF_V,SF_A,0
SoulsName6: .byte SF_T,SF_H,SF_U,SF_N,SF_D,SF_E,SF_R,SF_B,SF_I,SF_R,SF_D,SF_CM,SF_SP,SF_A,SF_S,SF_H,SF_E,SF_N,SF_SP,SF_P,SF_H,SF_O,SF_E,SF_N,SF_I,SF_X,0
SoulsName7: .byte SF_D,SF_A,SF_R,SF_K,SF_SP,SF_L,SF_I,SF_N,SF_K,SF_CM,SF_SP,SF_T,SF_H,SF_E,SF_SP,SF_S,SF_H,SF_A,SF_D,SF_O,SF_W,SF_SP,SF_S,SF_E,SF_L,SF_F,0
.else
SoulsName5: .byte SF_L,SF_I,SF_N,SF_K,SF_CM,SF_SP,SF_T,SF_H,SF_E,SF_SP,SF_S,SF_Q,SF_U,SF_A,SF_T,SF_T,SF_E,SF_R,0
SoulsName6: .byte SF_T,SF_H,SF_U,SF_N,SF_D,SF_E,SF_R,SF_B,SF_I,SF_R,SF_D,SF_CM,SF_SP,SF_A,SF_S,SF_H,SF_E,SF_N,SF_SP,SF_P,SF_H,SF_O,SF_E,SF_N,SF_I,SF_X,0
SoulsName7: .byte SF_D,SF_A,SF_R,SF_K,SF_SP,SF_B,SF_A,SF_R,SF_B,SF_A,SF_CM,SF_SP,SF_T,SF_H,SF_E,SF_SP,SF_O,SF_B,SF_L,SF_I,SF_G,SF_A,SF_T,SF_O,SF_R,SF_Y,0
.endif
SoulsName8: .byte SF_R,SF_E,SF_B,SF_O,SF_N,SF_A,SF_C,SF_K,SF_SP,SF_A,SF_G,SF_A,SF_I,SF_N,SF_CM,SF_SP,SF_I,SF_SP,SF_G,SF_U,SF_E,SF_S,SF_S,0

SoulsNamePtrLo:
    .byte <SoulsName0,<SoulsName1,<SoulsName2,<SoulsName3
    .byte <SoulsName4,<SoulsName5,<SoulsName6,<SoulsName7,<SoulsName8
SoulsNamePtrHi:
    .byte >SoulsName0,>SoulsName1,>SoulsName2,>SoulsName3
    .byte >SoulsName4,>SoulsName5,>SoulsName6,>SoulsName7,>SoulsName8

; Remap $0000 (even) boss sprites for Horsehead (0), Helmethead (1), Rebonack (2),
; Carock (3), Gooma (4), Thunderbird (6) to R5 extended banks 175..180 so all
; scanlines stay on A12=1.
RemapBossSpr1:
    tya
    pha
    lda BossSprR5Bank,y
    bne :+
    jmp @done
:
    pha
    lda #$05
    sta $64D5
    sta $8000
    pla
    sta $8001
    ldx #$20            ; 16-byte aligned start covers Gooma ($30+) & beams ($28..$48)
    cpy #$01
    bne :+
    lda #$CF            ; Helmethead odd tile remap
    bne @odd_path
:
    cpy #$03
    beq :+
    jmp @fast_loop
:
    lda #$DD            ; Carock ($91,x = $48) + odd tile remap
@odd_path:
    sta $00
    ldx #$20            ; boss parts can sit at $20 (census 176:0E/177:1C), projectiles $28..$48 and $E0..$F4
@odd_loop:
    lda $6500,x
    cmp #$F0
    bcs @odd_next
    lda $6501,x
    lsr
    bcs @odd_chk
    cmp #$52
    bcs @odd_next
    tay
    lda BossEvenRemapTbl,y
    beq @odd_next
    sta $6501,x
    bne @odd_next
@odd_chk:
    rol
    cmp $00
    bne @odd_next
    lda #$EF
    sta $6501,x
@odd_next:
    txa
    clc
    adc #$04
    tax
    bne @odd_loop
    pla
    tay
    rts
@fast_loop:
    lda $6500,x
    cmp #$F0
    bcs :++             ; skip hidden OAM slots (which retain stale $6501=$00)
    lda $6501,x
    lsr
    bcs :++             ; skip odd tiles with zero rol/cmp overhead
    cmp #$52
    bcs :++
    tay
    lda BossEvenRemapTbl,y
    bne :+
    cpy #$28
    bcc :++
    cpy #$30
    bcs :++
    lda SOULS_BOSS_IDX
    cmp #$02
    bne :++
    lda BossRebHiTbl-$28,y
:
    sta $6501,x
:
    txa
    clc
    adc #$04
    tax
    bne @fast_loop
@done:
    pla
    tay
    rts

; Indexed by (even_tile >> 1) for $00..$A2; 0 means unchanged (or Rebonack $50..$5E).
BossEvenRemapTbl:
    .byte $00,$00,$00,$00, $C1,$C3,$C5,$C7, $C9,$CB,$CD,$CF, $D1,$D3,$D5,$D7 ; $00..$1E
    .byte $D9,$DB,$DD,$DF, $E1,$E3,$E5,$E7, $00,$00,$00,$00, $00,$00,$00,$ED ; $20..$3E
    .byte $EF,$F1,$F3,$F5, $F7,$F9,$FB,$FD, $00,$00,$00,$00, $00,$00,$00,$00 ; $40..$5E
    .byte $00,$00,$00,$00, $00,$00,$00,$00, $00,$00,$00,$00, $00,$00,$00,$00 ; $60..$7E
    .byte $00,$00,$00,$00, $00,$00,$00,$00, $00,$00,$00,$00, $00,$00,$00,$E9 ; $80..$9E
    .byte $EB,$ED                                                             ; $A0..$A2
.segment "BANK1"
BossRebHiTbl:
    .byte $DB,$DD,$DF,$E1, $E3,$E5,$E7,$E9 ; $50..$5E + $8B

BossSprR5Bank:
    .byte 175, 176, 179, 177, 178, 0, 180
