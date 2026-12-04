; Vanilla room tile buffer guard. The area buffer is $6000-$633F (four screens of
; $D0 bytes). Hook $DEE7 (bank7_Set_tile_and_move_right_1_column) keeps every store
; inline unless it may land at $6340 or above: a fifth screen ($0F >= $63) or a row
; past the bottom of the fourth screen ($0F = $62, Y >= $D0). Vanilla bases are
; always $6000/$60D0/$61A0/$6270/$6340, so that pre-check is exact. Those stores,
; and the screen step every 16 columns, reach RoomTile3 through FarCall0 and
; RoomTileHop0. Overflow stores are dropped; Barba WRAM starts at $6340.
; Caller P.C on entry: 1 = store not yet done, 0 = store/INY done, step only.
.export RoomTileHop0, RoomTile3

.segment "BANK0"
RoomTileHop0:
    lda #>(RoomTile3-1)
    pha
    lda #<(RoomTile3-1)
    pha
    lda #$03
    jmp $FFCC

.segment "BANK3_PAD"
RoomTile3:
    ; FarCall0 frame: $0107 X, $0108 A (tile), $0109 P (past FarCall0Finish-1).
    tsx
    lda $0109,x
    lsr                     ; C = caller carry
    lda $0107,x
    pha                     ; caller X
    lda $0108,x
    bcc @step
    pha
    tya
    clc
    adc $0E
    lda $0F
    adc #$00                ; high byte of ($0E)+Y
    cmp #$63
    bcc @store
    bne @skip
    tya
    clc
    adc $0E
    cmp #$40
    bcs @skip               ; $6340 or above: Barba WRAM
@store:
    pla
    sta ($0E),y
    pha
@skip:
    pla
    iny
    tya
    and #$0F
    bne @done
@step:
    lda $0E
    clc
    adc #$D0
    sta $0E
    bcc :+
    inc $0F
:   lda $0730
    and #$F0
    tay
@done:
    pla
    tax
    lda #$00
    jmp $FFCC               ; RTS into FarCall0Finish (bank 0)
