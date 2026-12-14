; Bank-8 town/sign/Error dialogue strings copied into ARCADE_DLG_BUF ($63C0-$63FF).
; Max 14 chars per line and 4 lines, so a blank tile pads every border; $FD newline, $FF end.
.macro TownLine text, terminator
    .assert .strlen(text) <= 14, error, "Town dialogue line is too wide"
    .repeat .strlen(text), character
        .if .strat(text, character) = ' '
            .byte $F4
        .elseif .strat(text, character) = '.'
            .byte $CF
        .elseif .strat(text, character) = '/'
            .byte $CE
        .elseif .strat(text, character) = ','   ; comma (TEXT_GLYPHS, bank-7 tile $33)
            .byte $33
        .elseif .strat(text, character) = '!'
            .byte $36
        .elseif .strat(text, character) = $3F   ; '?' (vanilla font, bank-7 tile $34)
            .byte $34
        .elseif .strat(text, character) = $27   ; apostrophe (TEXT_GLYPHS, bank-7 tile $35)
            .byte $35
        .elseif .strat(text, character) >= 'A' .and .strat(text, character) <= 'Z'
            .byte .strat(text, character) - 'A' + $DA
        .elseif .strat(text, character) >= '0' .and .strat(text, character) <= '9'
            .byte .strat(text, character) - '0' + $D0
        .else
            .error "Unsupported town dialogue character"
        .endif
    .endrepeat
    .byte terminator
.endmacro

.segment "PORTAL_BANK"
.ifndef WALDO_PORTAL
ARCADE_DLG_BUF = $63C0
CopyDlgBuf8:
    sta $00
    sty $01
    ldy #$00
@loop:
    lda ($00),y
    sta ARCADE_DLG_BUF,y
    cmp #$FF
    beq @done
    iny
    cpy #$3F
    bcc @loop
    lda #$FF
    sta ARCADE_DLG_BUF,y
@done:
    rts
.endif

CopyTownDlg8:
    pla
    asl
    tax
    lda TownDlgPtr8,x
    pha
    lda TownDlgPtr8+1,x
    tay
    pla
    jsr CopyDlgBuf8
    lda #$03
    jmp $FFCC

TownDlgPtr8:
    .word TownFearText, TownFearHide, TownFearLeaving, TownFearPlea
    .word TownFearBarbaAlert, TownFearBarbaLoose, TownFearBarbaSight, TownFearBarbaBurn
    .word TownWiseManRauru, TownHealerOut, TownMagicOut
    .word SignChar, SignBurned, SignAshPile, SignWhatLeft, SignDidThat, SignWasSign
    .word ErrorAshText, SecretBarServe, SecretBarMore
    .word TownWiseManRauru, TownWiseManRuto, TownWiseManSaria, TownWiseManMido
    .word TownWiseManNabooru, TownWiseManDarunia, TownWiseManNewKasuto, TownWiseManOldKasuto
    .word TownHealerIn, TownMagicIn

TownFearText:
    TownLine "OH SHIT!", $FD
    TownLine "BARBA'S IN", $FD
    TownLine "TOWN! RUN", $FD
    TownLine "FOR YOUR LIFE!", $FF
TownFearHide:
    TownLine "IT'S BARBA!", $FD
    TownLine "QUICK! GET", $FD
    TownLine "INSIDE A", $FD
    TownLine "HOUSE NOW!", $FF
TownFearLeaving:
    TownLine "FUCK THAT!", $FD
    TownLine "I'M GETTING", $FD
    TownLine "OUT OF HERE!", $FF
TownFearPlea:
    TownLine "PLEASE DON'T", $FD
    TownLine "EAT ME! I", $FD
    TownLine "TASTE LIKE OLD", $FD
    TownLine "MAN!", $FF
TownFearBarbaAlert:
    TownLine "IT'S BARBA!", $FD
    TownLine "EVERYONE", $FD
    TownLine "GET INSIDE!", $FF
TownFearBarbaLoose:
    TownLine "BARBA IS LOOSE", $FD
    TownLine "IN THE TOWN!", $FD
    TownLine "SOMEBODY HELP!", $FF
TownFearBarbaSight:
    TownLine "NO WAY! IS", $FD
    TownLine "THAT REALLY", $FD
    TownLine "BARBA?!", $FF
TownFearBarbaBurn:
    TownLine "BARBA WILL", $FD
    TownLine "BURN THE WHOLE", $FD
    TownLine "TOWN DOWN!", $FD
    TownLine "RUN AWAY!", $FF
TownWiseManRauru:
    TownLine "THIS MAGIC", $FD
    TownLine "MAKES YOU", $FD
    TownLine "HARD. I USE IT", $FD
    TownLine "ALL THE TIME.", $FF
TownWiseManRuto:
    TownLine "BRO, I'M SO", $FD
    TownLine "HIGH RIGHT", $FD
    TownLine "NOW. HERE,", $FD
    TownLine "TRY SOME.", $FF
TownWiseManSaria:
    TownLine "DIRTY MOUTH?", $FD
    TownLine "CLEAN IT UP", $FD
    TownLine "WITH THIS", $FD
    TownLine "SPELL.", $FF
TownWiseManMido:
    TownLine "THIS SPELL", $FD
    TownLine "MAKES YOU", $FD
    TownLine "FUN SIZED!", $FF
TownWiseManNabooru:
    TownLine "WANT METEORS?", $FD
    TownLine "JUMP, THEN", $FD
    TownLine "HIT DOWN AND B", $FD
    TownLine "IN MIDAIR!", $FF
TownWiseManDarunia:
    TownLine "REFLECT THAT", $FD
    TownLine "SHIT RIGHT", $FD
    TownLine "BACK AT THEM,", $FD
    TownLine "BARBA.", $FF
TownWiseManNewKasuto:
    TownLine "I NAMED A", $FD
    TownLine "SPELL AFTER", $FD
    TownLine "ITSELF.", $FF
TownWiseManOldKasuto:
    TownLine "HONESTLY, I", $FD
    TownLine "FORGOT WHAT", $FD
    TownLine "THIS DOES.", $FD
    TownLine "WELL, HERE.", $FF
TownHealerOut:
    TownLine "MY RUB DOWNS", $FD
    TownLine "RESTORE HEALTH", $FD
    TownLine "AND VITALITY.", $FF
TownHealerIn:
    TownLine "YOU LIKE THAT?", $FD
    TownLine "IS THAT GOOD,", $FD
    TownLine "BARBA?", $FF
TownMagicOut:
    TownLine "YEAH I DEAL.", $FD
    TownLine "COME IN. WAIT,", $FD
    TownLine "YOU A COP?", $FF
TownMagicIn:
    TownLine "HERE, LET ME", $FD
    TownLine "FIND A GOOD", $FD
    TownLine "VEIN.", $FF
SignChar:
    TownLine "COMPLETELY", $FD
    TownLine "CHARRED. YOU", $FD
    TownLine "CAN'T READ", $FD
    TownLine "A SINGLE WORD.", $FF
SignBurned:
    TownLine "WELL... YOU", $FD
    TownLine "BURNED THE", $FD
    TownLine "SIGN TO ASH.", $FF
SignAshPile:
    TownLine "WELCOME TO", $FD
    TownLine "THIS SMOKING", $FD
    TownLine "PILE OF ASH.", $FF
SignWhatLeft:
    TownLine "WELCOME TO", $FD
    TownLine "WHATEVER THIS", $FD
    TownLine "IS.", $FF
SignDidThat:
    TownLine "THE SIGN IS", $FD
    TownLine "ASH NOW.", $FD
    TownLine "YOU DID THAT.", $FF
SignWasSign:
    TownLine "THIS USED TO", $FD
    TownLine "BE A SIGN.", $FF
ErrorAshText:
    TownLine "I AM ASH PILE.", $FF
SecretBarServe:
    TownLine "SECRET BAR!", $FD
    TownLine "HAVE A COLD", $FD
    TownLine "DRAGON BREW,", $FD
    TownLine "BARBA!", $FF
SecretBarMore:
    TownLine "WHOA, EASY", $FD
    TownLine "THERE BARBA!", $FD
    TownLine "ANOTHER ROUND", $FD
    TownLine "ON THE HOUSE!", $FF

; Dispatched from Bank 3 via SignGo8: Y = 0 -> advance to next centered line,
; Y != 0 -> initialize horizontal & vertical centering if $0569/$056A is a town sign.
SignDispatch8:
    tya
    bne @init
    jsr SignEndLine8
    beq @ret3
@init:
    jsr SignCenterInit8
@ret3:
    lda #$03
    jmp $FFCC

SignCenterInit8:
    lda #$00
    sta SIGN_CENTER
    ldx #12
@chk:
    lda $0569
    cmp SignTextPtrs8,x
    bne @next_ptr
    lda $056A
    cmp SignTextPtrs8+1,x
    beq @matched
@next_ptr:
    dex
    dex
    bpl @chk
    rts
@matched:
    txa
    lsr
    tax                     ; X = sign index 0..6
    lda SignMetaPtrLo8,x
    sta $00
    lda SignMetaPtrHi8,x
    sta $01
    ldy #$00
    lda ($00),y             ; num_lines (1..4)
    eor #$FF
    sec
    adc #$04                ; 4 - num_lines
    bcs :+
    lda #$00
:
    asl
    asl
    asl
    asl
    asl
    sta $048A
    ldx #$00
@copy_meta:
    iny
    lda ($00),y
    sta SIGN_LINE_X,x
    inx
    cpx #$08
    bcc @copy_meta
    lda SIGN_LINE_X
    sta $0489
    lda SIGN_LINE_SKIP
    clc
    adc $0569
    sta $0569
    bcc :+
    inc $056A
:
    lda #$01
    sta SIGN_LINE_IDX
    sta SIGN_CENTER
    rts

SignEndLine8:
    ldx SIGN_LINE_IDX
    cpx #$04
    bcs @done
    lda SIGN_LINE_X,x
    sta $0489
    lda SIGN_LINE_SKIP,x
    clc
    adc $0569
    sta $0569
    bcc :+
    inc $056A
:
    inc SIGN_LINE_IDX
@done:
    lda #$00
    rts

SignTextPtrs8:
    .word $A4CD, $A614, SariaSignText, $A8C8, $AB24, $ACE6, $AE1F

SignMetaPtrLo8:
    .byte <SignMetaRauru, <SignMetaRuto, <SignMetaSaria, <SignMetaMido
    .byte <SignMetaNabooru, <SignMetaDarunia, <SignMetaKasuto
SignMetaPtrHi8:
    .byte >SignMetaRauru, >SignMetaRuto, >SignMetaSaria, >SignMetaMido
    .byte >SignMetaNabooru, >SignMetaDarunia, >SignMetaKasuto

; Format: num_lines, x0..x3, skip0..skip3
SignMetaRauru:   .byte 3, 3, 6, 4, 0,  0, 2, 1, 0
SignMetaRuto:    .byte 3, 5, 6, 5, 0,  0, 1, 0, 0
SignMetaSaria:   .byte 4, 2, 1, 1, 2,  0, 0, 0, 0
SignMetaMido:    .byte 4, 4, 5, 6, 5,  0, 1, 2, 1
SignMetaNabooru: .byte 3, 3, 6, 3, 0,  0, 2, 0, 0
SignMetaDarunia: .byte 3, 3, 3, 3, 0,  0, 1, 1, 0
SignMetaKasuto:  .byte 4, 4, 5, 6, 4,  0, 1, 2, 0

.segment "TOWN"
