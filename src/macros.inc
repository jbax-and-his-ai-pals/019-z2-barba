; Shared ca65 macros for Barba Edition.

; Stack-safe cross-bank call via SwapPRG ($FFCC).
; Never JSR $FFCC directly from a bank that is being swapped out.
.macro FAR_CALL_STACK bank_id, target
    lda #>(target - 1)
    pha
    lda #<(target - 1)
    pha
    lda #bank_id
    jmp $FFCC
.endmacro
