; Gooma screen-edge ball-and-chain OAM clipping (BANK11 / BOSS_BANK).
; Replaces vanilla $B62D (wind-up) and $B656 (throw) $C9/carry aborts with per-sprite
; 16-bit screen-X clipping so Gooma's ball, chain, and arm never vanish at screen edges.

.export GoomaWindup11, GoomaThrow11

.segment "BANK11"

; Compute Gooma's 16-bit screen X = ($4E,x + $3C,x*256) - ($FD + $072A*256).
; Clobbers A. Leaves lo in $03, hi in $04.
GoomaScreenX11:
    lda $4E,x
    sec
    sbc $072C
    sta $03
    lda $3C,x
    sbc $072A
    sta $04
    rts

; Add signed 8-bit offset A to 16-bit screen X ($03/$04).
; Returns C=0 if on-screen (hi == 0, A = screen X), C=1 if off-screen.
GoomaOffsetX11:
    bpl @pos
    clc
    adc $03
    pha
    lda $04
    adc #$FF
    jmp @chk
@pos:
    clc
    adc $03
    pha
    lda $04
    adc #$00
@chk:
    bne @off
    pla
    clc
    rts
@off:
    pla
    sec
    rts

; Wind-up phase (vanilla $B62D..$B652): Y = phase 0..7, X = enemy slot ($10).
GoomaWindup11:
    jsr GoomaScreenX11
    lda $2A,x
    clc
    adc GoomaWindupY11,y
    sta $07                 ; ball Y
    lda GoomaWindupX11,y
    jsr GoomaOffsetX11
    bcs @hide_left
    sta $02A3
    lda $07
    sta $02A0
    lda GoomaWindupX11,y
    clc
    adc #$08
    jsr GoomaOffsetX11
    bcs @hide_right
    sta $02A7
    lda $07
    sta $02A4
    jmp GoomaSetBallTiles11
@hide_left:
    lda #$F8
    sta $02A0
    lda GoomaWindupX11,y
    clc
    adc #$08
    jsr GoomaOffsetX11
    bcs @hide_right
    sta $02A7
    lda $07
    sta $02A4
    jmp GoomaSetBallTiles11
@hide_right:
    lda #$F8
    sta $02A4
GoomaSetBallTiles11:
    lda $0262
    ora #$03
    sta $02A2
    sta $02A6
    cmp #$40
    ldy #$BA
    lda #$BC
    sty $02A1
    sta $02A5
    bcc @ret4
    sta $02A1
    sty $02A5
@ret4:
    lda #>($B728 - 1)
    pha
    lda #<($B728 - 1)
    pha
    lda #$04
    jmp $FFCC

; Extended throw phase (vanilla $B656..$B708): Y = OAM slot ($60), X = enemy slot ($10).
GoomaThrow11:
    sty $05
    jsr GoomaScreenX11
    ; Extended arm ($0200,y / $0204,y)
    ldy $60,x
    lda GoomaArmOff11,y
    jsr GoomaOffsetX11
    bcs @hide_arm
    ldy $05
    sta $0203,y
    sta $0207,y
    lda $01FE,y
    sta $0202,y
    sta $0206,y
    lda $2A,x
    sta $0200,y
    clc
    adc #$10
    sta $0204,y
    lda #$27
    sta $0201,y
    lda #$2F
    sta $0205,y
    jmp @ball
@hide_arm:
    ldy $05
    lda #$F8
    sta $0200,y
    sta $0204,y
@ball:
    lda $12
    lsr
    and #$07
    tay
    lda $60,x
    cmp #$02
    bne :+
    tya
    clc
    adc #$08
    tay
:
    lda $2A,x
    clc
    adc #$12
    sta $07                 ; ball/chain Y
    lda GoomaBallOff11,y
    sta $08                 ; ball left X offset
    jsr GoomaOffsetX11
    bcs @ball_left_off
    sta $02A3
    lda $07
    sta $02A0
    jmp @ball_right
@ball_left_off:
    lda #$F8
    sta $02A0
@ball_right:
    lda $08
    clc
    adc #$08
    jsr GoomaOffsetX11
    bcs @ball_right_off
    sta $02A7
    lda $07
    sta $02A4
    jmp @chain
@ball_right_off:
    lda #$F8
    sta $02A4
@chain:
    ldy $60,x
    lda $12
    and #$01
    asl
    asl
    asl
    clc
    adc $08
    clc
    adc GoomaChainOff11,y
    sta $08
    jsr GoomaOffsetX11
    bcs @chain_left_off
    sta $02AB
    lda $07
    sta $02A8
    jmp @chain_right
@chain_left_off:
    lda #$F8
    sta $02A8
@chain_right:
    lda $08
    clc
    adc #$10
    jsr GoomaOffsetX11
    bcs @chain_right_off
    sta $02AF
    lda $07
    sta $02AC
    jmp @chain_attrs
@chain_right_off:
    lda #$F8
    sta $02AC
@chain_attrs:
    lda #$BE
    sta $02A9
    sta $02AD
    lda $0262
    ora #$03
    sta $02AA
    sta $02AE
    jmp GoomaSetBallTiles11

GoomaArmOff11:
    .byte $80, $18, $F8
GoomaBallOff11:
    .byte $24, $28, $2C, $30, $34, $38, $2C, $20
    .byte $E4, $E0, $DC, $D8, $D4, $D0, $DC, $E0
GoomaChainOff11:
    .byte $E8, $E8, $10
GoomaWindupY11:
    .byte $08, $0C, $14, $1C, $20, $1C, $14, $0C
GoomaWindupX11:
    .byte $04, $FC, $F8, $FC, $04, $0C, $10, $0C
