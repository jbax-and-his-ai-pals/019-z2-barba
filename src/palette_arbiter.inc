; Centralized layered Palette Arbiter (BANK9 / UI_BANK).
; Manages PAL_BASE ($6910..$692F), PAL_DIRTY ($6930), and PAL_LAYER_FLAGS ($6931).

.export PalArbInit9, PalArbCapture9, PalArbSetLayer9, PalArbClearLayer9

.segment "BANK12"

PalArbInit9:
    lda #$00
    sta PAL_DIRTY
    sta PAL_LAYER_FLAGS
    rts

; Snapshot 32-byte base palette from $69C0-$69DF into PAL_BASE ($6910-$692F).
PalArbCapture9:
    ldx #$1F
@loop:
    lda $69C0,x
    sta PAL_BASE,x
    dex
    bpl @loop
    rts

; Set override layer bitmask in A and mark PAL_DIRTY.
PalArbSetLayer9:
    ora PAL_LAYER_FLAGS
    sta PAL_LAYER_FLAGS
    lda #$01
    sta PAL_DIRTY
    rts

; Clear override layer bitmask in A (pass inverted mask) and mark PAL_DIRTY.
PalArbClearLayer9:
    and PAL_LAYER_FLAGS
    sta PAL_LAYER_FLAGS
    lda #$01
    sta PAL_DIRTY
    rts
