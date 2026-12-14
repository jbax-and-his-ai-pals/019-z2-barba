; Draw from the enemy record after all native OAM writes, including Barba's
; third head column at $02C4 and the enemies' rotating sprite assignments.
.segment "PALACE_ROAR"
DrawBossMeter4:
.ifdef LINK_MODE
    lda OPT_FLAGS
    and #$08
    beq @use_vanilla_pips
    jsr FindBossForSouls4
    pha
    lda #>(SoulsBossBar1-1)
    pha
    lda #<(SoulsBossBar1-1)
    pha
    lda #$01
    jmp $FFCC
@use_vanilla_pips:
    lda #$00
    sta SOULS_ACTIVE
    sta SOULS_PHASE
    sta SOULS_BG_VALID
    jsr DrawBossPips
    lda #$06
    jmp $FFCC
.else
.if .defined(WALDO_PORTAL) && !.defined(SOULS_BOSS_METER)
    lda $0728
    bne @boss_check
    lda $0707
    cmp #$04
    bne @early_ret
    lda $056B
    cmp #$06
    bne @early_ret
    lda $0561
    cmp #$3A
    beq @boss_check
@early_ret:
    lda #$06
    jmp $FFCC
@boss_check:
.endif
.ifdef SOULS_BOSS_METER
    jsr FindBossForSouls4
    pha
    lda #>(SoulsBossBar1-1)
    pha
    lda #<(SoulsBossBar1-1)
    pha
    lda #$01
    jmp $FFCC
.else
    jsr DrawBossPips
    lda #$06
    jmp $FFCC
.endif
.endif

.if .defined(SOULS_BOSS_METER) || .defined(LINK_MODE)
; Returns A = boss HP (0 if dead, $FF if no active boss fight), Y = boss index (0..7).
FindBossForSouls4:
    lda $0736
    cmp #$0B
    beq :+
    jmp @none
:   lda SD_ACTIVE
    beq @vanilla_boss
    cmp #$02
    beq @br_boss
    lda SD_ROOM_FLAGS
    and #$40
    beq @none_near
    ldy SD_BOSS_IDX
    lda SdBossSoulsIdx4,y
    tay
    jmp @room
@br_boss:
    lda BR_ROOM_FLAGS
    and #$40
    beq @none_near
    ldy BR_STAGE
    bne :+
@none_near:
    jmp @none
:   dey
    cpy #$07
    bne @room
    lda $63
    cmp #$03
    bne @none
    lda $0505
    bne @none
    beq @room
@vanilla_boss:
    lda $056B
    sec
    sbc #1
    cmp #7
    bcs @none
    tay
    lda $0561
    cmp BossMeterRoom,y
    beq @room
    cpy #5
    bne @chk_dark_barba
    cmp #$2C
    beq @p6_rebonack
    cmp #$35
    bne @none
@p6_rebonack:
    ldy #$02
    bne @room
@chk_dark_barba:
    cmp #$36
    bne @none
    cpy #6
    bne @none
    lda $63
    cmp #3
    bne @none
    lda $0505
    bne @none
    iny
@room:
    lda $0707
    cmp BossMeterWorld,y
    bne @none
    cpy #5
    bne :+
    jsr RemapLavaLinkOam4
:
    cpy #4
    bne :+
    jsr PrioritizeGoomaWeapon
:
    ldx #5
@enemy:
    lda $B6,x
    cmp #1
    bne @next
    lda $A1,x
    cmp BossMeterEnemy,y
    bne @other
    cpy #2
    bne @found
    lda $81,x
    beq @found
    bne @next
@other:
    cpy #2
    bne @next
    cmp #$0A
    beq @found
@next:
    dex
    bpl @enemy
@none:
    lda #$FF
    rts
@found:
    cpy #5
    bne :+
.ifdef LINK_MODE
    lda $0728
    beq @none
.else
    lda $AF,x
    bpl @none
.endif
:
    cpy #6
    bne :+
    lda $0504,x
    bne @none
:
    lda $C2,x
    beq @dead
    cmp BossMeterMaxHP,y
    bcc @ok
    bne @dead
@ok:
    rts
@dead:
    lda #$00
    rts
.endif
.if (!.defined(SOULS_BOSS_METER)) || .defined(LINK_MODE)
DrawBossPips:
    lda $0736
    cmp #$0B                 ; side-view gameplay
    beq :+
    rts
:   lda SD_ACTIVE
    beq @vanilla_pips
    cmp #$02
    beq @br_pips
    lda SD_ROOM_FLAGS
    and #$40
    bne :+
    rts
:   ldy SD_BOSS_IDX
    lda SdBossSoulsIdx4,y
    tay
    jmp @room
@br_pips:
    lda BR_ROOM_FLAGS
    and #$40
    bne :+
    rts
:   ldy BR_STAGE
    bne :+
    rts
:   dey
    cpy #$07
    bne @room
    lda $63
    cmp #3
    bne @done
    lda $0505
    bne @done
    beq @room
@vanilla_pips:
    lda $056B
    sec
    sbc #1
    cmp #7
    bcs @done
    tay
    lda $0561
    cmp BossMeterRoom,y
    beq @room
    cpy #5
    bne @chk_dark_barba
    cmp #$2C
    beq @p6_rebonack
    cmp #$35
    bne @done
@p6_rebonack:
    ldy #$02
    bne @room
@chk_dark_barba:
    cmp #$36                 ; Dark Barba, second Great Palace fight
    bne @done
    cpy #6
    bne @done
    lda $63
    cmp #3
    bne @done
    lda $0505                ; wait until the entrance pose finishes
    bne @done
    iny
@room:
    lda $0707
    cmp BossMeterWorld,y
    bne @done
    cpy #5
    bne :+
    jsr RemapLavaLinkOam4
:
    cpy #4
    bne :+
    ; The final swing can remain in OAM on the frame HP reaches zero.
    jsr PrioritizeGoomaWeapon
:
    ldx #5
@enemy:
    lda $B6,x
    cmp #1
    bne @next
    lda $A1,x
    cmp BossMeterEnemy,y
    bne @other
    cpy #2
    bne @found
    lda $81,x                ; Rebonack's riderless horse remains in the room
    beq @found
    bne @next
@other:
    cpy #2
    bne @next
    cmp #$0A                 ; dismounted Rebonack
    beq @found
@next:
    dex
    bpl @enemy
@done:
    rts
@found:
    cpy #5
    bne :+
.ifdef LINK_MODE
    lda $0728
    beq @done                ; Dragon Barba has not locked scroll yet
.else
    lda $AF,x
    bpl @done                ; Lava Link has yet to start rising
.endif
:
    cpy #6
    bne :+
    lda $0504,x
    bne @done                ; Thunderbird's entrance timer
:
    lda $C2,x
    beq @done
    cmp BossMeterMaxHP,y
    bcc :+
    bne @done                ; death can leave an unsigned HP underflow
:
    ; Round up so a living boss always has at least one filled pip.
    ldx #0
    clc
@divide:
    inx
    sbc BossMeterHPPerPip,y
    bcs @divide
    stx $00
    ; Use the earliest free sprites. Keep the gameplay sprites in their
    ; original order and leave room for two 8x16 cells per meter scanline.
    ldx #0
    cpy #4
    bne :+
    ldx #$4C                 ; keep Gooma's ball, links and fireballs ahead
:
    ldy #$70
@slot:
    lda $6500,x
    cmp #$F0
    bcc @advance
    tya
    sta $6500,x
    lda #$71                 ; empty pip, rebased to sprite pattern table
    dec $00
    bmi :+
    lda #$6F
:
    sta $6501,x
    lda #1
    sta $6502,x
    lda #$10
    sta $6503,x
    tya
    sec
    sbc #8
    tay
    cmp #$30
    beq @done
@advance:
    inx
    inx
    inx
    inx
    bne @slot
    rts
.endif

.segment "BANK4_GEAR"
BossMeterRoom:     .byte $0D, $22, $0E, $1C, $29, $3A, $35, $36
.segment "PALACE_ROAR"
BossMeterWorld:    .byte    3,   3,   4,   4,   3,   4,   5,   5
BossMeterEnemy:    .byte $20, $21, $20, $22, $21, $21, $22, $23
BossMeterHPPerPip: .byte    4,   6,   9,   6,  18,  24,  24,   1
BossMeterMaxHP:    .byte   32,  48,  72,  48, 144, 192, 192,   8
SdBossSoulsIdx4:   .byte    0,   1,   2,   4,   3,   5,   6

; Keep Gooma's ball and links ahead of the fireballs and the boss body.
PrioritizeGoomaWeapon:
    lda $65A0
    cmp #$F0
    bcs @done
    ldx #$0F
@swap:
    lda $6528,x
    pha
    lda $65A0,x
    sta $6528,x
    pla
    sta $65A0,x
    dex
    bpl @swap
@done:
    rts

; Move Lava Link's sprites from BG bank 25 ($0000) to R5 bank 174 ($1000) so
; sprite fetches stay on A12=1 and never clock the MMC3 scanline counter early.
RemapLavaLinkOam4:
    tya
    pha
    lda #$05
    sta $64D5
    sta $8000
    lda #174
    sta $8001
    ldx #$00
@oam:
    lda $6500,x
    cmp #$F0
    bcs @next
    lda $6501,x
    lsr
    bcs @next
    asl
    ldy #15
@find:
    cmp LavaLinkSrcTile,y
    beq @hit
    dey
    bpl @find
    bmi @next
@hit:
.ifndef LINK_MODE
    cpy #10
    bcc @remap
    lda #$F8
    sta $6500,x
    bne @next
.endif
@remap:
    tya
    asl
    ora #$C1
    sta $6501,x
@next:
    inx
    inx
    inx
    inx
    bne @oam
    pla
    tay
    rts

LavaLinkSrcTile:
    .byte $14, $16, $1C, $22, $28, $2A, $A0, $A2, $52, $3C
    .byte $18, $1A, $24, $26, $2C, $2E
