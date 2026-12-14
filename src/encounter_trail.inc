; Sprite trail behind tall encountered Barba (Bank 2, BANK2_SMOKE).
; DrawEncounterTorso (7-byte Bank 0 stub) hops to DrawEncounterTorso2 for
; tall_geometry.lua and EncounterTorsoFrom6; FinishSceneOam6 hops directly
; to DrawSceneSprites2 (trail + downstab tail + town smoke in 1 round-trip).
.segment "BANK0"
.export DrawEncounterTorso
DrawEncounterTorso:
    lda #>(DrawEncounterTorso2-1)
    pha
    lda #<(DrawEncounterTorso2-1)
    pha
    lda #$02
    jmp $FFCC

.segment "BANK2_SMOKE"
; Fast side-view entry from FinishSceneOam6: trail + downstab tail + town smoke.
DrawSceneSprites2:
    lda ARCADE_DECOY_TMR
    beq @trail
    lda $12
    lsr
    bcs @trail                ; odd frames keep the native order (and favor Barba's trail)
    lda $0728
    bne @trail                ; boss sprite ordering owns the shadow here
    jsr ShareDecoyOam2
@trail:
    jsr DrawEncounterTorsoBody2
    lda DRAW_FRAME
    cmp #$51
    bne :+
    jsr DrawDownstabTail2
:
    lda $0707
    beq @ret6
    cmp #$03
    bcs @ret6
    lda SMOKE_COUNT
    beq @ret6
    jmp DrawTownSmoke2
@ret6:
    lda #$06
    jmp $FFCC

; Swap complete entries so the displaced room sprites still draw wherever
; their scanlines have space. The player and projectile slots stay in place.
ShareDecoyOam2:
    jsr DecoyOamSetup2
@slot:
    lda $6500,x
    cmp #$F0
    bcs @next
    cpx #$D8
    bcs :+
    cmp $00                 ; only the promoted head may use $D0/$D4
    bne @next
:
    lda $6501,x
    cmp #$10                ; rebased DECOY face, neck and lower torso tiles
    bcs @next
    lda $6502,x
    cmp $01
    bne @next
    .repeat 4, i
    .if i <> 2
    lda $6500+i,x
    pha
    lda $6500+i,y
    sta $6500+i,x
    pla
    sta $6500+i,y
    .endif
    .endrep
    lda $6502,y
    sta $6502,x
    lda $01                 ; the decoy's attribute matched before the swap
    sta $6502,y
    iny
    iny
    iny
    iny
@next:
    inx
    inx
    inx
    inx
    cpx #$F4
    bcc @slot
    rts

DrawEncounterTorso2:
    jsr DrawEncounterTorsoBody2
    lda #$06
    jmp $FFCC

ResetEncounterTrail2:
    lda #$00
    sta TRAIL_INDEX
    rts

DrawEncounterTorsoBody2:
    lda $13                   ; skip the native fairy/transform draw paths
    ora $048D
    bne ResetEncounterTrail2
    lda $80
    cmp #$0C
    bcs ResetEncounterTrail2
    lda DRAW_FRAME
    cmp #$51
    beq ResetEncounterTrail2
    lda LAVA_CONTACT
    ora $0752
    beq @not_submerged
    ldy $0479
    beq ResetEncounterTrail2
@not_submerged:
    ldy $6518                 ; center of the lower row; hidden when submerged
    cpy #$F0
    bcs ResetEncounterTrail2
    jsr SampleWigglingTrail2  ; $00 = torso Y, $03 = tip Y
    lda $00
    cmp #$20
    bcc @reject
    cmp #$F0
    bcs @reject
    lda $651A
    and #$DF                  ; keep the decoration visible over grass
    sta $01
    lda $651B
    bit $01
    bvs @facing_right
    clc
    adc #$10                  ; 24px after the left edge of the body
    bcc @place
@reject:
    rts
@facing_right:
    sec
    sbc #$18                  ; 16px before the left edge of the body
    bcc @reject
@place:
    cmp #$F8                  ; both columns must start within the screen
    bcs @reject
    sta $02                   ; left X
    bit $01
    bvs @tip_left
    adc #$10                  ; carry clear from CMP
    bcc @tip_x
    bcs @disable_tip
@tip_left:
    sec
    sbc #$08
    bcc @disable_tip
@tip_x:
    sta $07
    lda $03
    cmp #$20
    bcs DrawEncounterTrailSprites2
@disable_tip:
    lda #$F8
    sta $03

DrawEncounterTrailSprites2:
    ; Four pieces in priority order: near torso, outer torso, near tip, far
    ; tip. X in $08-$0B, Y in $0C-$0F (Y >= $F0 skips the piece).
    lda $00
    sta $0C
    sta $0D
    lda $03
    sta $0E
    sta $0F
    lda $07
    sta $0A
    lda $02
    bit $01
    bvs @torso_right
    sta $08                   ; facing left: the trail runs right
    clc
    adc #$08
    sta $09
    lda $07
    clc
    adc #$08                  ; far tip 8px further right
    bcc @far_x
    bcs @far_hidden
@torso_right:
    sta $09                   ; facing right: tiles mirror, near is on the right
    clc
    adc #$08
    sta $08
    lda $07
    sec
    sbc #$08
    bcs @far_x
@far_hidden:
    lda #$F8
    sta $0F                   ; the far column would wrap around the screen
@far_x:
    sta $0B
    lda DRAW_FRAME
    cmp #6*9                  ; keep the compact and downward head artwork
    bcc @bend
    cmp #10*9                 ; hurt pose keeps full-height torso
    beq @bend
    cmp #12*9                 ; full-height jump
    bne @place_trail
@bend:
    lda #TRAIL_BEND_CENTER
    sta $6519
    ldx #$1C                  ; back column for left-facing Barba
    bit $01
    bvc :+
    ldx #$14
:
    lda #TRAIL_BEND_BACK
    sta $6501,x
    ; Wiggle: lift the bend 1px while the delayed torso rides higher, so the
    ; curve bobs with the trail. Only upward: a downward nudge would open a
    ; blank row under the upright torso. Keep its rows separate during a
    ; shout so the elbow and upper body don't compete with the glyphs.
    lda SHOUT_WORD
    bne @seam
    lda $00
    cmp $6518
    bcs @seam
    dec $6518
    dec $6500,x
@seam:
    txa
    eor #$08                  ; the opposite column only held the old seam
    tax
    lda #$F8
    sta $6500,x
@place_trail:
    lda $0728                 ; keep boss sprites ($6550+) fixed ahead of Barba's trail
    bne @even_trail
    lda $12                   ; on odd frames, place directly at $6550-$655C
    lsr
    bcs @odd_frame
    ; Keep all visible geometry in OAM on both phases. The late slots let
    ; room sprites win crowded scanlines on even frames.
@even_trail:
    jmp DrawTrailFast2
@odd_frame:
    jmp TrailOddPlace2

TRAIL_FLOOR = $50
TRAIL_SLOTS = $02             ; $02-$05: free entries found, highest first
TRAIL_FREE = $06              ; visible pieces / free-slot cursor
TRAIL_POS = $07               ; next slot index in TRAIL_SLOTS

DrawTrailFast2:
    lda OAM_CURSOR
    cmp #$FC
    bne @slow
    lda $0C
    cmp #$F0
    bcs @slow
    lda $65F8
    and $65FC
    cmp #$F0
    bcc @slow
    lda $0E
    cmp #$F0
    bcc @chk4
    lda #$F4
    sta HALO_OAM_START
    ldy #$01
    bne @fast_loop
@chk4:
    lda $0F
    cmp #$F0
    bcs @slow
    lda $65F0
    and $65F4
    cmp #$F0
    bcc @slow
    lda #$EC
    sta HALO_OAM_START
    ldy #$03
@fast_loop:
    ldx #$0C
@loop:
    lda $000C,y
    sta $65F0,x
    lda $0008,y
    sta $65F3,x
    lda TrailPieceTiles2,y
    sta $65F1,x
    lda $01
    sta $65F2,x
    dex
    dex
    dex
    dex
    dey
    bpl @loop
    rts
@slow:
    jmp DrawTrailPlace2

DrawTrailPlace2:
    ldy #$03
    lda #$00
    sta TRAIL_FREE
@count:
    lda $000C,y               ; one entry per visible piece
    cmp #$F0
    bcs :+
    inc TRAIL_FREE
:
    dey
    bpl @count
    ldy TRAIL_FREE
    beq @done
    ldx OAM_CURSOR
    cpx #TRAIL_FLOOR
    bcc @done
@scan:
    lda $6500,x
    cmp #$F0
    bcs @found
    txa
    sbc #$03                  ; C=0 from cmp #$F0 -> subtracts 4
    tax
    cmp #TRAIL_FLOOR
    bcs @scan
    bcc @scanned
@found:
    dey
    stx TRAIL_SLOTS,y
    beq @found_all
    txa
    sbc #$04                  ; C=1 from cmp #$F0
    tax
    cmp #TRAIL_FLOOR
    bcs @scan
    bcc @scanned
@found_all:
    txa
    sbc #$04                  ; C=1 from cmp #$F0 -> lower-priority tail/cave halos start below trail
@scanned:
    sta HALO_OAM_START
    sty TRAIL_POS
@start_pieces:
    ldy #$00                  ; piece: near torso first, into the lowest entry found
@piece:
    lda $000C,y
    cmp #$F0
    bcs @next_piece
    ldx TRAIL_POS
    cpx TRAIL_FREE
    bcs @done                 ; no entry left for this or any farther piece
    inc TRAIL_POS
    lda TRAIL_SLOTS,x
    tax
    lda $000C,y
    sta $6500,x
    lda $0008,y
    sta $6503,x
    lda TrailPieceTiles2,y
    sta $6501,x
    lda $01
    sta $6502,x
@next_piece:
    iny
    cpy #$04
    bne @piece
@done:
    rts
TrailPieceTiles2:
    .byte TRAIL_TORSO_LEFT, TRAIL_TORSO_RIGHT, TRAIL_TIP, TRAIL_TIP_FAR

; On odd frames, place visible trail pieces directly into $6550-$655C
; (ahead of enemies in $6560-$65EF, behind Barba/fireballs in $6500-$654F),
; displacing only actually occupied slots to free slots from CLOUD_OAM_START down.
TrailOddPlace2:
    ldx OAM_CURSOR
    stx TRAIL_FREE
    ldx #$50
    ldy #$00
@piece:
    lda $000C,y
    cmp #$F0
    bcs @next_piece
    lda $6500,x
    cmp #$F0
    bcs @write_piece
    sty TRAIL_POS
    ldy TRAIL_FREE
@find_free:
    cpy #$60
    bcc @no_free
    lda $6500,y
    cmp #$F0
    bcs @got_free
    tya
    sbc #$03                  ; C=0 -> Y -= 4
    tay
    bcs @find_free
@no_free:
    ldy TRAIL_POS
    jmp @done
@got_free:
    lda $6500,x
    sta $6500,y
    lda $6501,x
    sta $6501,y
    lda $6502,x
    sta $6502,y
    lda $6503,x
    sta $6503,y
    tya
    sec
    sbc #$04
    sta TRAIL_FREE
    ldy TRAIL_POS
@write_piece:
    lda $000C,y
    sta $6500,x
    lda TrailPieceTiles2,y
    sta $6501,x
    lda $01
    sta $6502,x
    lda $0008,y
    sta $6503,x
    inx
    inx
    inx
    inx
@next_piece:
    iny
    cpy #$04
    bne @piece
@done:
    lda TRAIL_FREE
    sta HALO_OAM_START
    rts

EncounterTrailRefill2:
    tya
    sta $00
    sta $03
    ldx #$06
:
    sta TRAIL_HISTORY-1,x
    dex
    bne :-
    inx
    stx TRAIL_INDEX
    rts
TrailHalfCycle2:
    .byte 4, 5, 6, 1, 2, 3

SampleEncounterTrail2:
    ldx TRAIL_INDEX
    beq @refill
    cpx #$07
    bcs @refill
    tya
    sec
    sbc TRAIL_HISTORY-1,x
    clc
    adc #$30
    cmp #$61
    bcs @refill
    lda TRAIL_HISTORY-1,x
    sta $03
    tya
    sta TRAIL_HISTORY-1,x
    lda TrailHalfCycle2-1,x
    tay
    lda TRAIL_HISTORY-1,y
    sta $00
    inx
    cpx #$07
    bne @save
    ldx #$01
@save:
    stx TRAIL_INDEX
    rts
@refill:
    jmp EncounterTrailRefill2

; The rotated trail sways vertically across the same three poses as the
; upright torso. Sample the sway so the second joint gets it later too.
SampleWigglingTrail2:
    lda $6519
.ifdef SAMPLED_ROAR
    cmp #TRAIL_BEND_CENTER
    beq EncounterTrailRefill2 ; the raised-head roar draws its own floor-level bend
.endif
    cmp #TRAIL_CORRIDOR_BEND
    bne @walk
    ; The bend uses eight visible rows. The turned torso uses all sixteen,
    ; including the row at OAM Y+16 after the PPU's one-line offset.
    ; Refill from the floor so delayed samples cannot bury either piece.
    tya
    sec
    sbc #$09
    tay
    jmp EncounterTrailRefill2
@walk:
    lda $80
    cmp #$01
    beq @up
    cmp #$02
    bne SampleEncounterTrail2
    iny
    iny
    bne SampleEncounterTrail2
@up:
    dey
    dey
    jmp SampleEncounterTrail2

.segment "PALACE_ROAR"
; Dark Barba has its own lower row and palette. Alternate which end of the
; room's free OAM space holds the tail, using the lower row for the join.
DrawDarkTrail4:
    lda $0707
    cmp #$05
    bne @exit
    lda $A1
    cmp #$23
    bne @exit
    lda $B6
    beq @exit
    lda $6560
    cmp #$20
    bcc @exit
    cmp #$F0
    bcc @body
@exit:
    jmp @done
@body:
    sta $00
    lda $6562
    sta $01
    lda #$08
    ldy #$64
    bit $01
    bvc :+
    lda #$F8
    ldy #$5C
:
    sta $03
    lda $6563
    bvs @right
    clc
    adc #$10
    bcc @place
    bcs @exit
@right:
    sec
    sbc #$10
    bcs @place
    bcc @exit
@place:
    sta $02
    lda $6561                ; bend fits the idle, walk and standing attack rows
    cmp #$0D
    beq @bend
    cmp #$17
    beq @bend
    cmp #$07
    bne @draw
@bend:
    lda #TRAIL_BEND_CENTER
    sta $6561
    lda #TRAIL_BEND_BACK
    sta $6501,y
    tya
    eor #$38                 ; $5C <-> $64
    tay
    lda #$F8
    sta $6500,y
@draw:
    ldy #$00
    ldx #$FC
    lda #$FC
    sta $04                 ; even frames walk backward from the last slot
    lda $12
    lsr
    bcc @find
    ldx #$78
    lda #$04
    sta $04                 ; odd frames take the earliest free room slots
@find:
    lda $6500,x
    cmp #$F0
    bcc @next
    lda $00
    sta $6500,x
    lda DarkTrailTiles,y
    sta $6501,x
    lda $01
    sta $6502,x
    lda $02
    sta $6503,x
    iny
    cpy #$04
    beq @done
    clc
    adc $03
    sta $02
    bit $01
    bvs @next_right
    bcs @done
    bcc @next
@next_right:
    bcc @done
@next:
    txa
    clc
    adc $04
    tax
    cpx #$78
    bcs @find
@done:
    lda #>(DrawPlayerTrailReturn6-1)
    pha
    lda #<(DrawPlayerTrailReturn6-1)
    pha
    lda #$00
    jmp $FFCC

.segment "BANK4_GEAR"
DarkTrailTiles:
    .byte TRAIL_TORSO_LEFT, TRAIL_TORSO_RIGHT, TRAIL_TIP, TRAIL_TIP_FAR

.segment "BANK2_CAVE"
DecoyOamSetup2:
    lda ARCADE_DECOY_Y
    clc
    adc ARCADE_DECOY_SINK
    sec
    sbc #$10
    sta $00
    lda ARCADE_DECOY_DIR
    ora #$02
    sta $01
    ldx #$D0
    ldy #$50                ; first native enemy slot, after Barba and fireballs
    lda SHOUT_WORD
    beq :+
    ldy #$58                ; give early villager glyphs their normal priority
:
    rts
