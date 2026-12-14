; Unified modal/overlay dirty-row tracker (BANK9 / UI_BANK).
; Tracks the union of screen rows [MODAL_DIRTY_TOP..MODAL_DIRTY_BOT] across nested overlays.

.export ModalInit9, ModalPush9, ModalPop9

.segment "BANK12"

ModalInit9:
    lda #$00
    sta MODAL_DEPTH
    sta MODAL_DIRTY_BOT
    sta MODAL_FLAGS
    lda #$FF
    sta MODAL_DIRTY_TOP
    rts

; Push a modal/overlay covering screen rows A (top) .. Y (bottom).
ModalPush9:
    inc MODAL_DEPTH
    cmp MODAL_DIRTY_TOP
    bcs @chk_bot
    sta MODAL_DIRTY_TOP
@chk_bot:
    tya
    cmp MODAL_DIRTY_BOT
    bcc @done
    sta MODAL_DIRTY_BOT
@done:
    rts

; Pop a modal/overlay. When MODAL_DEPTH reaches 0, returns Z=1 with
; A = MODAL_DIRTY_TOP, Y = MODAL_DIRTY_BOT, and resets the dirty span.
ModalPop9:
    lda MODAL_DEPTH
    beq @empty
    dec MODAL_DEPTH
    bne @still_open
    lda MODAL_DIRTY_TOP
    ldy MODAL_DIRTY_BOT
    pha
    lda #$FF
    sta MODAL_DIRTY_TOP
    lda #$00
    sta MODAL_DIRTY_BOT
    pla
    ldx #$00            ; Z=1: caller should restore rows A..Y
    rts
@still_open:
    ldx #$01            ; Z=0: outer modal still open
    rts
@empty:
    lda #$00
    tay
    rts
