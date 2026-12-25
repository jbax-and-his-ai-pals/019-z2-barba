; Barba Snake - Original 2D Grid Snake for NES MMC3 / Mapper 176
; Features:
;   - 4-stage Quest Mode (Hyrule Field -> Death Mountain -> Palace Halls -> Great Palace Lava Lair)
;   - Endless Mode with progressive speed-up, bonus Golden Fairies, and session Best tracking
;   - 2-deep orthogonal turn buffer (impossible to 180-reverse into neck)
;   - Connected Barba dragon head (open-mouth lunge near food), curved scale body, spiked tail
;   - Animated MMC3 CHR lava/torches/sparkles + sampled Barba roar (roar.dmc) on victory
;   - Combined-ROM portal support ($7800-$7BFF WRAM hooks, $7FF0-$7FF7 RNG seed)

.setcpu "6502"

; ---------------------------------------------------------------------------
; Hardware & MMC3 Registers
; ---------------------------------------------------------------------------
PPUCTRL   = $2000
PPUMASK   = $2001
PPUSTATUS = $2002
OAMADDR   = $2003
OAMDMA    = $4014
PPUSCROLL = $2005
PPUADDR   = $2006
PPUDATA   = $2007

SQ1_VOL   = $4000
SQ1_SWEEP = $4001
SQ1_LO    = $4002
SQ1_HI    = $4003
SQ2_VOL   = $4004
SQ2_SWEEP = $4005
SQ2_LO    = $4006
SQ2_HI    = $4007
TRI_CTRL  = $4008
TRI_LO    = $400A
TRI_HI    = $400B
NOISE_VOL = $400C
NOISE_LO  = $400E
NOISE_HI  = $400F
DMC_FREQ  = $4010
DMC_RAW   = $4011
DMC_ADDR  = $4012
DMC_LEN   = $4013
APU_STAT  = $4015
JOY1      = $4016
APU_FC    = $4017

MMC3_SEL  = $8000
MMC3_DATA = $8001
MMC3_MIRR = $A000
MMC3_WRAM = $A001
MMC3_IRQL = $C000
MMC3_IRQR = $C001
MMC3_IRQD = $E000
MMC3_IRQE = $E001

; ---------------------------------------------------------------------------
; Portal WRAM Entry Points & Reserved State ($7800-$7BFF, $7FD0-$7FFF)
; ---------------------------------------------------------------------------
SNAKE_NMI_HOOK   = $7840
SNAKE_WIN_HOOK   = $7870
SNAKE_BOOT       = $7AE0

PORTAL_RNG_SEED  = $7FF0   ; 8 bytes seeded by Zelda II PortalTramp8
PORTAL_WIN_FLAG  = $7FFE
PORTAL_DEBOUNCE  = $7FFF

; ---------------------------------------------------------------------------
; CHR Tile Constants (must match tools/snake_art.py)
; ---------------------------------------------------------------------------
TILE_EMPTY      = $00
TILE_BOX_TL     = $01
TILE_BOX_T      = $02
TILE_BOX_TR     = $03
TILE_BOX_L      = $04
TILE_BOX_R      = $05
TILE_BOX_BL     = $06
TILE_BOX_B      = $07
TILE_BOX_BR     = $08
TILE_DIVIDER    = $09
TILE_CURSOR     = $0A
TILE_HEART      = $0B
TILE_SOLID      = $0C
TILE_DOT        = $0D
TILE_COLON      = $0E
TILE_DASH       = $0F
TILE_SLASH      = $10
TILE_BANG       = $11
TILE_QMARK      = $12
TILE_DIGIT_0    = $13
TILE_ALPHA_A    = $1D

TILE_BORDER_BRK = $37

META_HEAD_BASE  = $38      ; +dir*4 (0=U, 1=R, 2=D, 3=L)
META_OPEN_BASE  = $48      ; +dir*4
META_BODY_H     = $58
META_BODY_V     = $5C
META_CORNER_UL  = $60
META_CORNER_UR  = $64
META_CORNER_DL  = $68
META_CORNER_DR  = $6C
META_TAIL_BASE  = $70      ; +dir*4

META_LAVA       = $80
META_TORCH      = $84
META_SPARKLE    = $88
TILE_TRIM_LAVA  = $8C
TILE_FLOOR_DOT  = $8D
META_LOGO_BARBA = $90
META_WALL_GRASS = $94
META_WALL_ROCK  = $98
META_WALL_PAL   = $9C
META_WALL_OBSID = $A0
META_FOOD_JAR   = $A4
META_FOOD_FAIRY = $A8
META_FOOD_GEM   = $AC
META_FLOOR_GRASS = $B0
META_FLOOR_PATH  = $B4
META_FLOOR_ROCK  = $B8
META_FLOOR_TILE  = $BC
META_WALL_WATER  = $C0
META_TITLE_WATER = $C4
META_FLOOR_GP    = $C8
META_FLOOR_BRIDGE = $CC
META_WALL_PAL_BLK = $D0
META_WALL_GP_ORB  = $D4

; Title-only R1 banks (banks 14..21, phases 0..3)
TILE_TITLE_STAR_A = $8E
TILE_TITLE_STAR_B = $8F
TILE_TITLE_STAR_C = $98
TILE_TITLE_STAR_D = $99
TILE_TITLE_PAL_T  = $9A
TILE_TITLE_PAL_B  = $9B
TILE_TITLE_PAL_L  = $9C
TILE_TITLE_PAL_R  = $9D
TILE_TITLE_PAL_CAP = $9E
TILE_TITLE_TRIM_L = $9F
TILE_TITLE_TRIM_M = $A0
TILE_TITLE_TRIM_R = $A1
TILE_TITLE_GEM    = $A2
TILE_TITLE_CREST  = $A3

SPR_EMPTY       = $00
SPR_SPARKLE_0   = $03
SPR_SPARKLE_1   = $05
SPR_CRASH_0     = $07
SPR_CRASH_1     = $09
SPR_CURSOR_FB   = $0B
SPR_WYRMLING    = $11
SPR_FOOD_JAR    = $21
SPR_FOOD_FAIRY  = $25
SPR_FOOD_GEM    = $29
SPR_SNAKE_BASE  = $40

; ---------------------------------------------------------------------------
; Playfield & Modes (14x10 grid of 16x16 metatiles -> 28x20 NES tiles)
; ---------------------------------------------------------------------------
GRID_W = 14
GRID_H = 10
DEMO_H = 5
GRID_X0 = 2
GRID_Y0 = 6
TITLE_GRID_Y0 = 8
GRID_BYTES = GRID_W * GRID_H ; 140 bytes ($6000-$608B)

MODE_TITLE       = 0
MODE_STAGE_INTRO = 1
MODE_PLAYING     = 2
MODE_PAUSED      = 3
MODE_CRASH       = 4
MODE_STAGE_CLEAR = 5
MODE_GAME_OVER   = 6
MODE_VICTORY     = 7

DIR_UP    = 0
DIR_RIGHT = 1
DIR_DOWN  = 2
DIR_LEFT  = 3

CELL_EMPTY = 0
CELL_WALL  = 1
CELL_LAVA  = 2
CELL_FOOD  = 3
CELL_BONUS = 4
CELL_WATER = 5
CELL_WALL2 = 6
CELL_SNAKE = $80           ; $80 | exit_dir

BTN_A      = $80
BTN_B      = $40
BTN_SELECT = $20
BTN_START  = $10
BTN_UP     = $08
BTN_DOWN   = $04
BTN_LEFT   = $02
BTN_RIGHT  = $01

; ---------------------------------------------------------------------------
; WRAM Buffers ($6000-$65FF, $7E00-$7E0F)
; ---------------------------------------------------------------------------
GRID_BUF   = $6000         ; 14 * 10 = 140 bytes ($6000-$608B)
FLOOR_BUF  = $6100         ; 14 * 10 = 140 bytes ($6100-$618B, GRID_BUF + $100)
ATTR_SHADOW = $6200        ; 64-byte PPU attribute table shadow ($23C0-$23FF)
SNAKE_X    = $6300         ; 256-entry ring buffer
SNAKE_Y    = $6400         ; 256-entry ring buffer
SNAKE_DIR  = $6500         ; 256-entry ring buffer (exit dir of each cell)

BEST_SCORE = $7E00         ; 5 digits (BCD unpacked 0..9)
BEST_LEN   = $7E05         ; 1 byte
BEST_MAGIC = $7E0E         ; 'S','N' ($53, $4E)

OAM_BUF    = $0200
VRAM_Q_BUF = $0400         ; up to 60 triplets (hi, lo, tile)

; ---------------------------------------------------------------------------
; Zero Page ($00-$FF)
; ---------------------------------------------------------------------------
.segment "ZEROPAGE"
tmp0:        .res 1        ; $00
tmp1:        .res 1        ; $01
tmp2:        .res 1        ; $02
tmp3:        .res 1        ; $03
ptr0:        .res 2        ; $04..$05
ptr1:        .res 2        ; $06..$07
ppu_ctrl_sh: .res 1        ; $08 (shared with wavy transition)
ppu_mask_sh: .res 1        ; $09 (shared with wavy transition)
nmi_flag:    .res 1        ; $0A
frame_lo:    .res 1        ; $0B
frame_hi:    .res 1        ; $0C
pad_cur:     .res 1        ; $0D
pad_prev:    .res 1        ; $0E
pad_edge:    .res 1        ; $0F
tmp4:        .res 1        ; $10
tmp5:        .res 1        ; $11
nmi_tmp0:    .res 1        ; $12
pad1_zp:     .res 1        ; $13: read by SNAKE_NMI_HOOK for Start+Select ($30)
nmi_tmp1:    .res 1        ; $14
game_mode:   .res 1
play_mode:   .res 1        ; 0 = Quest, 1 = Endless
stage_idx:   .res 1        ; 0..3
lives:       .res 1
cur_dir:     .res 1
next_dir:    .res 1
queued_dir:  .res 1
step_timer:  .res 1
step_delay:  .res 1
head_idx:    .res 1
tail_idx:    .res 1
snake_len:   .res 1
eaten_cnt:   .res 1
eaten_goal:  .res 1
head_x:      .res 1
head_y:      .res 1
food_x:      .res 1
food_y:      .res 1
bonus_on:    .res 1
bonus_x:     .res 1
bonus_y:     .res 1
bonus_tmr:   .res 1
rng0:        .res 1
rng1:        .res 1
rng2:        .res 1
rng3:        .res 1
score0:      .res 1        ; ten-thousands
score1:      .res 1        ; thousands
score2:      .res 1        ; hundreds
score3:      .res 1        ; tens
score4:      .res 1        ; ones
mode_tmr:    .res 1
title_sel:   .res 1        ; 0=Quest, 1=Endless
roar_tmr:    .res 1
sfx_id:      .res 1
sfx_tmr:     .res 1
hud_dirty:   .res 1
chr_r1_cur:  .res 1
vram_q_len:  .res 1        ; number of bytes in VRAM_Q_BUF (multiple of 3)
portal_mode: .res 1        ; 0=standalone, 1=combined portal
endless_cnt: .res 1
crash_flash: .res 1
tail_erase:  .res 1        ; temp flag in StepSnake
food_kind:   .res 1        ; META_FOOD_JAR / META_FOOD_GEM
mus_on:      .res 1        ; 1 = title chiptune active
mus_enabled: .res 1        ; 1 = user music toggle ON (persists across modes)
mus_step:    .res 1        ; 0..63
mus_tick:    .res 1        ; 0..8
mus_sq1_vol: .res 1
mus_sq2_vol: .res 1
mus_nse_vol: .res 1
mus_sq1_lo:  .res 1
footer_dirty: .res 1
footer_ptr:  .res 2
oam_phase:   .res 1
snake_oam_off: .res 1

.assert pad1_zp = $13, error, "pad1_zp must sit at $13 for SNAKE_NMI_HOOK"
.assert ppu_ctrl_sh = $08, error, "ppu_ctrl_sh must sit at $08 for wavy transitions"
.assert ppu_mask_sh = $09, error, "ppu_mask_sh must sit at $09 for wavy transitions"

; ---------------------------------------------------------------------------
; Bank 0 ($8000-$9FFF): Portal / Standalone Boot Loader + WRAM Code Image
; ---------------------------------------------------------------------------
.segment "BANK0"
Bank0Entry:
    ; Entered via PortalTramp8 (R6=0, WRAM=$A3) or ResetStandalone
    sei
    cld
    lda #$A3
    sta MMC3_WRAM          ; WRAM bank 3 + lock $5FF0-$5FF3
    lda #$00
    sta ptr0
    sta ptr1
    lda #$81
    sta ptr0+1
    lda #$78
    sta ptr1+1
    ldx #$04
    ldy #$00
@cp:
    lda (ptr0),y
    sta (ptr1),y
    iny
    bne @cp
    inc ptr0+1
    inc ptr1+1
    dex
    bne @cp
    jmp SNAKE_BOOT

; $8100-$84FF: overwritten by tools/pack_snake.py with WRAM trampoline/hooks
.res ($0100 - (* - Bank0Entry)), $FF
.res $0400, $FF

; ---------------------------------------------------------------------------
; Bank 30 ($C000-$DFFF): Sampled Roar DMC ($C000) + Stage Maps & Strings
; ---------------------------------------------------------------------------
.segment "BANK30"
ROAR_DMC_ADDR = RoarDmcData
RoarDmcData:
    ; Filled by tools/pack_snake.py from assets/roar.wav (max 2304 bytes -> $C000-$C8FF)
    .res $0900, $55

; Quest Stage Definitions (4 stages)
StageGoalTbl:
    .byte 10, 12, 14, 16
StageSpeedTbl:
    .byte 14, 12, 10, 8
StageObsTileTbl:
    .byte META_WALL_ROCK, META_WALL_ROCK, META_WALL_PAL, META_WALL_OBSID
StageObs2TileTbl:
    .byte META_WALL_PAL_BLK, META_WALL_PAL_BLK, META_WALL_PAL_BLK, META_WALL_GP_ORB
StageFloorTbl:
    .byte META_FLOOR_GRASS, META_FLOOR_ROCK, META_FLOOR_TILE, META_FLOOR_GP
StagePathTbl:
    .byte META_FLOOR_PATH, META_FLOOR_PATH, META_FLOOR_PATH, META_FLOOR_BRIDGE

; 4 Stage BG Palette 1 sets (cols 1..3; color 0 is $0F)
StagePal1Tbl:
    .byte $19, $29, $30    ; Stage 0: Hyrule Field (Z2 Overworld Grass & Forest)
    .byte $07, $17, $27    ; Stage 1: Death Mountain (Volcanic rust & amber gravel)
    .byte $00, $10, $30    ; Stage 2: Palace Halls (Z2 Parapa Palace gray & white stone)
    .byte $07, $27, $37    ; Stage 3: Great Palace (Z2 Bank 5 $8022 gold/bronze bricks)

; 4 Stage BG Palette 3 sets (cols 1..3; color 0 is $0F)
StagePal3Tbl:
    .byte $17, $28, $30    ; Stage 0: Hyrule Field (Mountains, Road, Outer Border)
    .byte $17, $28, $30    ; Stage 1: Death Mountain (Mountains, Trail, Outer Border)
    .byte $17, $28, $30    ; Stage 2: Palace Halls (Outer Border)
    .byte $0C, $1C, $3C    ; Stage 3: Great Palace (Z2 Bank 5 $8026 teal/cyan blocks & border)

; Shared base BG palettes (16 bytes; Pal 1 bytes 5..7 overwritten per stage)
BasePalettes:
    ; BG Pal 0: Snake, HUD, Red Jar (Palace 6 Barba: crimson, fiery amber, cream)
    .byte $0F, $16, $27, $30
    ; BG Pal 1: Overworld Grass (dark green, lime green, white)
    .byte $0F, $19, $29, $30
    ; BG Pal 2: Gameplay HUD & Water (white, Z2 overworld blue, crimson)
    .byte $0F, $30, $21, $16
    ; BG Pal 3: Mountains, Road/Path & Outer Border (brown, olive/tan, white)
    .byte $0F, $17, $28, $30
    ; SPR Pal 0: Wyrmling / Tongue / Fireball
    .byte $0F, $16, $27, $30
    ; SPR Pal 1: Sparkle / Fairy
    .byte $0F, $12, $21, $30
    ; SPR Pal 2: Crash Burst
    .byte $0F, $16, $27, $38
    ; SPR Pal 3: Accent
    .byte $0F, $0A, $2A, $30

; Title Screen palettes (BG Pal 2 = Zelda II deep teal / bright cyan / pure white for DRAGON)
TitlePalettes:
    .byte $0F, $16, $27, $30 ; BG Pal 0: Snake, Jar, BARBA EDITION, Braziers, Menu Box
    .byte $0F, $19, $29, $30 ; BG Pal 1: Z2 Overworld Grass & Forest
    .byte $0F, $1C, $2C, $30 ; BG Pal 2: Zelda II 3D DRAGON Logo & Title Water
    .byte $0F, $10, $30, $00 ; BG Pal 3: Carved Palace Borders, Crisp White Subtitle & Footer
    .byte $0F, $16, $27, $30 ; SPR Pal 0: Wyrmling Cursor
    .byte $0F, $12, $21, $30 ; SPR Pal 1: Logo Glint & Jar Sparkle
    .byte $0F, $16, $27, $38 ; SPR Pal 2: Crash Burst
    .byte $0F, $0A, $2A, $30 ; SPR Pal 3: Accent

; 24x4 Zelda II-style DRAGON tilemap (patched by pack_snake.py from snake_art.py)
DRAGON_TITLE_MAP:
    .res 96, $00

TitleStarPpuHi:
    .byte $20, $20, $20, $20, $20, $20, $20, $20, $20, $20, $20, $20, $20, $20
TitleStarPpuLo:
    .byte $02, $07, $0D, $13, $19, $1D, $21, $3E, $41, $42, $5D, $5E, $62, $7D
TitleStarTiles:
    .byte TILE_TITLE_STAR_A, TILE_TITLE_STAR_B, TILE_TITLE_STAR_C, TILE_TITLE_STAR_D
    .byte TILE_TITLE_STAR_B, TILE_TITLE_STAR_A, TILE_TITLE_STAR_C, TILE_TITLE_STAR_D
    .byte TILE_TITLE_STAR_B, TILE_TITLE_STAR_A, TILE_TITLE_STAR_D, TILE_TITLE_STAR_C
    .byte TILE_TITLE_STAR_A, TILE_TITLE_STAR_B

TitleGlintX: .byte 33, 118, 213
TitleGlintY: .byte 12,  12,  12

; 4x140 Zelda II overworld stage maps (patched by pack_snake.py from snake_art.py)
; Cell values: 0 = region floor, 1 = path/road, 2 = wall, 3 = lava, 4 = water, 5 = forest (walkable)
StageMapPtrLo:
    .byte <(STAGE_MAPS + 0*140), <(STAGE_MAPS + 1*140), <(STAGE_MAPS + 2*140), <(STAGE_MAPS + 3*140)
StageMapPtrHi:
    .byte >(STAGE_MAPS + 0*140), >(STAGE_MAPS + 1*140), >(STAGE_MAPS + 2*140), >(STAGE_MAPS + 3*140)
STAGE_MAPS:
    .res 560, $00

; PPU top-left start addresses for 16x16 grid rows cy = 0..9 (screen rows 6,8,10..24, col 2)
CellRowPpuHi:
    .repeat GRID_H, r
        .byte >($2000 + (GRID_Y0 + r * 2) * 32 + GRID_X0)
    .endrepeat
CellRowPpuLo:
    .repeat GRID_H, r
        .byte <($2000 + (GRID_Y0 + r * 2) * 32 + GRID_X0)
    .endrepeat

; Grid row start offsets: cy * 14 + GRID_BUF
Mul14Lo:
    .repeat GRID_H, r
        .byte <(GRID_BUF + r * GRID_W)
    .endrepeat
Mul14Hi:
    .repeat GRID_H, r
        .byte >(GRID_BUF + r * GRID_W)
    .endrepeat

; BodyCornerTbl[old_dir * 4 + new_dir]
; Directions: 0=U, 1=R, 2=D, 3=L
BodyCornerTbl:
    ; old_dir = 0 (entered from Bottom)
    .byte META_BODY_V, META_CORNER_DR, META_BODY_V, META_CORNER_DL
    ; old_dir = 1 (entered from Left)
    .byte META_CORNER_UL, META_BODY_H, META_CORNER_DL, META_BODY_H
    ; old_dir = 2 (entered from Top)
    .byte META_BODY_V, META_CORNER_UR, META_BODY_V, META_CORNER_UL
    ; old_dir = 3 (entered from Right)
    .byte META_CORNER_UR, META_BODY_H, META_CORNER_DR, META_BODY_H

DirDx: .byte $00, $01, $00, $FF
DirDy: .byte $FF, $00, $01, $00
OppDir: .byte DIR_DOWN, DIR_LEFT, DIR_UP, DIR_RIGHT

; Compact text macro using snake_art.py tile indices
.macro SText str
    .repeat .strlen(str), i
        .if .strat(str, i) = ' '
            .byte TILE_EMPTY
        .elseif .strat(str, i) >= '0' .and .strat(str, i) <= '9'
            .byte TILE_DIGIT_0 + (.strat(str, i) - '0')
        .elseif .strat(str, i) >= 'A' .and .strat(str, i) <= 'Z'
            .byte TILE_ALPHA_A + (.strat(str, i) - 'A')
        .elseif .strat(str, i) = '.'
            .byte TILE_DOT
        .elseif .strat(str, i) = ':'
            .byte TILE_COLON
        .elseif .strat(str, i) = '-'
            .byte TILE_DASH
        .elseif .strat(str, i) = '/'
            .byte TILE_SLASH
        .elseif .strat(str, i) = '!'
            .byte TILE_BANG
        .elseif .strat(str, i) = '?'
            .byte TILE_QMARK
        .elseif .strat(str, i) = '*'
            .byte TILE_HEART
        .else
            .error "Unsupported SText character"
        .endif
    .endrepeat
    .byte $FF
.endmacro

StrTitle2:      SText "PALACE 6 SERPENT EDITION"
StrOptQuest:    SText "QUEST MODE   -4 STAGES-"
StrOptEndless:  SText "ENDLESS MODE"
StrBestLbl:     SText "BEST:"
StrCtrl1:       SText "D-PAD: STEER  START: PAUSE"
StrCtrl2:       SText "A OR START TO BEGIN"
StrCtrlExit:    SText "START AND SELECT: EXIT"

StrHudQuest:    SText "QUEST   STG:1   LEN:03/10  *3"
StrHudEndless:  SText "ENDLESS         LEN:03   BEST"
StrHudScore:    SText "SCORE:00000"
StrFooterPlay:  SText "D-PAD:STEER      START:PAUSE"
StrPausedOn:    SText "PAUSED B:MUSIC ON  START:GO "
StrPausedOff:   SText "PAUSED B:MUSIC OFF START:GO "
StrReady:       SText "         GET READY!         "
StrClear:       SText "        STAGE CLEAR!        "
StrMusOn:       SText "MUSIC: ON "
StrMusOff:      SText "MUSIC: OFF"
StrGameOver:    SText "GAME OVER!"
StrRetry:       SText "PRESS START FOR TITLE"
StrVictory1:    SText "BARBA REIGNS!"
StrVictory2:    SText "ALL 4 STAGES CLEARED!"
StrVictoryPort: SText "RETURNING TO HYRULE..."
StrVictoryStnd: SText "PRESS START FOR MENU"

StageNamePtrLo: .byte <StrStg0, <StrStg1, <StrStg2, <StrStg3
StageNamePtrHi: .byte >StrStg0, >StrStg1, >StrStg2, >StrStg3
StrStg0:        SText "HYRULE FIELD   "
StrStg1:        SText "DEATH MOUNTAIN "
StrStg2:        SText "PALACE HALLS   "
StrStg3:        SText "GREAT PALACE   "

; ---------------------------------------------------------------------------
; Title Chiptune Data (64 eighth-note steps x 9 frames = 9.6s seamless loop)
; ---------------------------------------------------------------------------
N_SUS = 0
N_E2  = 1
N_FS2 = 2
N_G2  = 3
N_A2  = 4
N_B2  = 5
N_C3  = 6
N_D3  = 7
N_DS3 = 8
N_E3  = 9
N_FS3 = 10
N_G3  = 11
N_A3  = 12
N_B3  = 13
N_C4  = 14
N_D4  = 15
N_DS4 = 16
N_E4  = 17
N_FS4 = 18
N_G4  = 19
N_GS4 = 20
N_A4  = 21
N_B4  = 22
N_C5  = 23
N_D5  = 24
N_DS5 = 25
N_E5  = 26
N_RST = $FF

NotePerLo:
    .byte $00                                               ; 0 unused
    .byte $4C, $B8, $74, $F8, $89                           ; E2..B2
    .byte $56, $F9, $CE, $A6, $5C, $3A, $FB, $C4            ; C3..B3
    .byte $AB, $7C, $67, $52, $2D, $1C, $0C, $FD, $E1       ; C4..B4
    .byte $D5, $BD, $B3, $A9                                ; C5..E5
NotePerHi:
    .byte $00
    .byte $05, $04, $04, $03, $03
    .byte $03, $02, $02, $02, $02, $02, $01, $01
    .byte $01, $01, $01, $01, $01, $01, $01, $00, $00
    .byte $00, $00, $00, $00

; SQ1: Heroic Palace 6 Dragon Lead (64 steps, E minor)
TitleSq1Notes:
    .byte N_E4,  N_SUS, N_B4,  N_G4,  N_FS4, N_E4,  N_D4,  N_E4   ; Bar 1 (Em)
    .byte N_G4,  N_SUS, N_A4,  N_B4,  N_C5,  N_B4,  N_A4,  N_FS4  ; Bar 2 (C->D)
    .byte N_E4,  N_SUS, N_G4,  N_B4,  N_E5,  N_SUS, N_D5,  N_B4   ; Bar 3 (Em->G)
    .byte N_A4,  N_G4,  N_FS4, N_G4,  N_FS4, N_DS4, N_B3,  N_DS4  ; Bar 4 (B7)
    .byte N_E4,  N_G4,  N_A4,  N_C5,  N_B4,  N_A4,  N_G4,  N_E4   ; Bar 5 (Am)
    .byte N_C5,  N_SUS, N_B4,  N_A4,  N_D5,  N_SUS, N_C5,  N_A4   ; Bar 6 (C->D)
    .byte N_B4,  N_E5,  N_D5,  N_B4,  N_C5,  N_A4,  N_G4,  N_FS4  ; Bar 7 (Em->Am)
    .byte N_G4,  N_FS4, N_E4,  N_DS4, N_FS4, N_A4,  N_B4,  N_DS4  ; Bar 8 (B7 turnaround)

; SQ2: 12.5% Duty Arpeggio Harmony (64 steps)
TitleSq2Notes:
    .byte N_B3,  N_E4,  N_G4,  N_E4,  N_B3,  N_E4,  N_G4,  N_B3   ; Bar 1
    .byte N_G3,  N_C4,  N_E4,  N_C4,  N_A3,  N_D4,  N_FS4, N_D4   ; Bar 2
    .byte N_G3,  N_B3,  N_E4,  N_B3,  N_G3,  N_B3,  N_D4,  N_G4   ; Bar 3
    .byte N_FS3, N_B3,  N_DS4, N_B3,  N_FS3, N_B3,  N_DS4, N_FS3  ; Bar 4
    .byte N_E3,  N_A3,  N_C4,  N_A3,  N_E3,  N_A3,  N_C4,  N_E4   ; Bar 5
    .byte N_G3,  N_C4,  N_E4,  N_C4,  N_A3,  N_D4,  N_FS4, N_D4   ; Bar 6
    .byte N_G3,  N_B3,  N_E4,  N_B3,  N_A3,  N_C4,  N_E4,  N_C4   ; Bar 7
    .byte N_FS3, N_B3,  N_DS4, N_B3,  N_FS3, N_A3,  N_B3,  N_DS4  ; Bar 8

; TRI: Driving Octave Bass (note indices +1 octave because NES Triangle plays 1 octave down)
TitleTriNotes:
    .byte N_E3,  N_E4,  N_B3,  N_E4,  N_E3,  N_E4,  N_G3,  N_B3   ; Bar 1 (E2/E3)
    .byte N_C4,  N_C5,  N_G3,  N_C4,  N_D4,  N_D5,  N_A3,  N_D4   ; Bar 2 (C3/D3)
    .byte N_E3,  N_E4,  N_B3,  N_E4,  N_G3,  N_G4,  N_D4,  N_G4   ; Bar 3 (E2/G2)
    .byte N_B3,  N_B4,  N_FS3, N_B3,  N_B3,  N_FS3, N_B3,  N_RST  ; Bar 4 (B2)
    .byte N_A3,  N_A4,  N_E4,  N_A4,  N_A3,  N_A4,  N_E4,  N_A4   ; Bar 5 (A2)
    .byte N_C4,  N_C5,  N_G3,  N_C4,  N_D4,  N_D5,  N_A3,  N_D4   ; Bar 6 (C3/D3)
    .byte N_E3,  N_E4,  N_B3,  N_E4,  N_A3,  N_A4,  N_E4,  N_A4   ; Bar 7 (E2/A2)
    .byte N_B3,  N_B4,  N_FS3, N_B3,  N_B3,  N_DS4, N_FS4, N_B3   ; Bar 8 (B2 turnaround)

; NOISE: 2-bar (16-step) drum groove (0=kick, 1=hat, 2=snare)
TitleNoisePat:
    .byte 0, 1, 2, 1, 0, 1, 2, 1
    .byte 0, 1, 2, 1, 0, 0, 2, 2
NoiseVolTbl: .byte $08, $03, $07
NoiseLoTbl:  .byte $0E, $03, $07

; Zelda II Title Screen Envelope Table (prg6.asm $8017): 50% duty ($9x), 24 steps
Z2EnvTbl:
    .byte $90, $90, $91, $91, $92, $92, $93, $93
    .byte $94, $94, $95, $95, $96, $96, $97, $97
    .byte $98, $98, $99, $99, $9A, $9A, $9B, $9C

; ---------------------------------------------------------------------------
; Bank 31 ($E000-$FFFF): Fixed Game Engine + Vectors
; ---------------------------------------------------------------------------
.segment "BANK31"

.export SNAKE_ORIG_NMI, SNAKE_START, SNAKE_TRANS_SLOT, ROAR_LEN_PATCH, ROAR_DMC_ADDR, DRAGON_TITLE_MAP, STAGE_MAPS

; $E000: NmiBody (SNAKE_ORIG_NMI) - jumped to by SNAKE_NMI_HOOK ($7840)
SNAKE_ORIG_NMI:
NmiBody:
    pha
    txa
    pha
    tya
    pha

    ; OAM DMA
    lda #$00
    sta OAMADDR
    lda #>OAM_BUF
    sta OAMDMA

    ; Flush queued grid/tile updates if rendering active and queue non-empty
    lda ppu_mask_sh
    beq @skip_ppu
    bit PPUSTATUS
    ldx vram_q_len
    beq @chk_hud
    jsr NmiFlushVramQueue

@chk_hud:
    lda hud_dirty
    beq @chk_footer
    jsr WriteHudDigitsVblank
@chk_footer:
    lda footer_dirty
    beq @chk_flash
    jsr WriteFooterVblank
@chk_flash:
    lda crash_flash
    beq @no_flash
    dec crash_flash
    lda #$3F
    sta PPUADDR
    lda #$00
    sta PPUADDR
    lda crash_flash
    and #$02
    beq @norm_bg0
    lda #$16                ; brief red flash
    bne @set_bg0
@norm_bg0:
    lda #$0F
@set_bg0:
    sta PPUDATA
@no_flash:
    ; Animate R1 CHR bank every 16 frames (Title: 14,16,18,20; Gameplay: 2,4,6,8)
    lda frame_lo
    and #$30
    lsr a
    lsr a
    lsr a
    ldx game_mode
    bne @anim_game
    clc
    adc #14
    bne @set_r1
@anim_game:
    clc
    adc #$02
@set_r1:
    ldx game_mode
    beq @force_r1           ; Title IRQ switches R1 mid-frame; always restore Title R1 at top
    cmp chr_r1_cur
    beq @r1_ok
@force_r1:
    sta chr_r1_cur
    ldx #$01
    stx MMC3_SEL
    sta MMC3_DATA
@r1_ok:
    sta MMC3_IRQD
    lda game_mode
    bne @scroll_ok
    lda #62                 ; Split right after row 7 (before 14x6 Hyrule demo at row 8)
    sta MMC3_IRQL
    sta MMC3_IRQR
    sta MMC3_IRQE
@scroll_ok:
    bit PPUSTATUS
    lda #$00
    sta PPUSCROLL
    sta PPUSCROLL
@skip_ppu:
    lda ppu_ctrl_sh
    sta PPUCTRL
    lda ppu_mask_sh
    sta PPUMASK

    ; Read joypad 1 (DMC-safe double-read)
    lda pad_cur
    sta pad_prev
    jsr ReadPadSafe
    sta pad_cur
    sta pad1_zp
    eor pad_prev
    and pad_cur
    sta pad_edge

    ; Advance frame counter & tick SFX/roar timers
    inc frame_lo
    bne :+
    inc frame_hi
:
    jsr SoundTick

    lda #$01
    sta nmi_flag

    pla
    tay
    pla
    tax
    pla
    rti

NmiFlushVramQueue:
    ldy #$00
@vq_loop:
    lda VRAM_Q_BUF,y
    sta nmi_tmp0            ; ppu_hi
    cmp #$23
    bne @vq_2x2
    lda VRAM_Q_BUF+1,y
    cmp #$20
    bcc @vq_2x2
    ; Single 8x8 tile write (row 25+ / footer $2320+)
    lda nmi_tmp0
    sta PPUADDR
    lda VRAM_Q_BUF+1,y
    sta PPUADDR
    lda VRAM_Q_BUF+2,y
    sta PPUDATA
    jmp @vq_next
@vq_2x2:
    lda nmi_tmp0
    sta PPUADDR
    lda VRAM_Q_BUF+1,y
    sta nmi_tmp1            ; top-left lo (hi is nmi_tmp0)
    sta PPUADDR
    lda VRAM_Q_BUF+2,y
    beq @vq_empty
    sta PPUDATA             ; TL
    clc
    adc #$01
    sta PPUDATA             ; TR
    lda nmi_tmp0
    sta PPUADDR
    lda nmi_tmp1
    clc
    adc #$20                ; bottom row (+32 tiles, never carries for rows 6..24)
    sta PPUADDR
    lda VRAM_Q_BUF+2,y
    clc
    adc #$02
    sta PPUDATA             ; BL
    clc
    adc #$01
    sta PPUDATA             ; BR
    jmp @vq_next
@vq_empty:
    sta PPUDATA
    sta PPUDATA
    lda nmi_tmp0
    sta PPUADDR
    lda nmi_tmp1
    clc
    adc #$20
    sta PPUADDR
    lda #$00
    sta PPUDATA
    sta PPUDATA
@vq_next:
    iny
    iny
    iny
    dex
    dex
    dex
    beq @vq_done
    jmp @vq_loop
@vq_done:
    stx vram_q_len
    rts

; ---------------------------------------------------------------------------
; Reset & Main Entry
; ---------------------------------------------------------------------------
ResetStandalone:
    sei
    cld
    lda #$00
    sta PPUCTRL
    sta PPUMASK
    sta APU_STAT
    sta MMC3_IRQD
    lda #$40
    sta APU_FC
    ldx #$FF
    txs
    ; Wait 2 vblanks
    bit PPUSTATUS
@v1:
    bit PPUSTATUS
    bpl @v1
@v2:
    bit PPUSTATUS
    bpl @v2
    ; Unlock FK23C if present (harmless on MMC3), set R6=0, jump to Bank 0 loader
    lda #$80
    sta MMC3_WRAM
    lda #$01
    sta $5FF0
    lda #$00
    sta $5FF1
    sta $5FF2
    lda #$06
    sta MMC3_SEL
    lda #$00
    sta MMC3_DATA
    jmp $8000

; Entered from SNAKE_BOOT ($7AE0) with $7FFC = portal_mode (0=standalone, 1=portal)
SNAKE_START:
SnakeStart:
    sta portal_mode
    sei
    cld
    lda #$00
    sta PPUCTRL
    sta PPUMASK
    sta MMC3_IRQD
    sta APU_STAT
    lda #$40
    sta APU_FC
    ldx #$FF
    txs

    ; Clear RAM $0000-$07FF (preserving portal ZP if any; re-init all our ZP)
    lda #$00
    tax
@clr_ram:
    sta $0000,x
    sta $0200,x
    sta $0300,x
    sta $0400,x
    sta $0500,x
    sta $0600,x
    sta $0700,x
    inx
    bne @clr_ram

    ; Re-store portal_mode if passed via $7FFD? Better: pack_snake sets PORTAL_MODE_VAL or passes A
    ; Wait: clear loop zeroed A and ZP, so reload portal_mode from $7FFC (set by SNAKE_BOOT)!
    lda $7FFC
    sta portal_mode

    ; Initialize session best score if WRAM cold
    lda BEST_MAGIC
    cmp #$53
    bne @init_best
    lda BEST_MAGIC+1
    cmp #$4E
    beq @best_ok
@init_best:
    lda #$00
    ldx #$05
@zb:
    sta BEST_SCORE,x
    dex
    bpl @zb
    lda #$53
    sta BEST_MAGIC
    lda #$4E
    sta BEST_MAGIC+1
@best_ok:
    ; Seed 32-bit RNG from $7FF0-$7FF3 (nonzero fallback for standalone)
    lda PORTAL_RNG_SEED
    sta rng0
    lda PORTAL_RNG_SEED+1
    sta rng1
    lda PORTAL_RNG_SEED+2
    sta rng2
    lda PORTAL_RNG_SEED+3
    sta rng3
    ora rng0
    ora rng1
    ora rng2
    bne @rng_ok
    lda #$A5
    sta rng0
    lda #$5A
    sta rng1
    lda #$3C
    sta rng2
    lda #$C3
    sta rng3
@rng_ok:
    ; Init MMC3 CHR banks: R0=0, R1=2, R2..R5=10..13
    lda #$00
    sta MMC3_MIRR           ; Vertical mirroring
    ldx #$00
    stx MMC3_SEL
    stx MMC3_DATA
    inx
    stx MMC3_SEL
    lda #$02
    sta MMC3_DATA
    sta chr_r1_cur
    lda #$02
    sta MMC3_SEL
    lda #10
    sta MMC3_DATA
    lda #$03
    sta MMC3_SEL
    lda #11
    sta MMC3_DATA
    lda #$04
    sta MMC3_SEL
    lda #12
    sta MMC3_DATA
    lda #$05
    sta MMC3_SEL
    lda #13
    sta MMC3_DATA

    lda #$A8                ; NMI enabled, 8x16 sprites, BG=$0000, Spr=$1000
    sta ppu_ctrl_sh
    lda #$00
    sta ppu_mask_sh

    jsr HideAllSprites
    bit PPUSTATUS
@vb_init:
    bit PPUSTATUS
    bpl @vb_init
    lda ppu_ctrl_sh
    sta PPUCTRL
    lda #$01
    sta mus_enabled
    jsr EnterTitleScreen
    cli

MainLoop:
    jsr WaitVblank
    lda game_mode
    cmp #MODE_TITLE
    beq @do_title
    cmp #MODE_STAGE_INTRO
    beq @do_intro
    cmp #MODE_PLAYING
    beq @do_play
    cmp #MODE_PAUSED
    beq @do_pause
    cmp #MODE_CRASH
    beq @do_crash
    cmp #MODE_STAGE_CLEAR
    beq @do_clear
    cmp #MODE_GAME_OVER
    beq @do_gameover
    jmp @do_victory

@do_title:
    jsr TickTitle
    jmp MainLoop
@do_intro:
    jsr TickIntro
    jmp MainLoop
@do_play:
    jsr TickPlaying
    jmp MainLoop
@do_pause:
    jsr TickPaused
    jmp MainLoop
@do_crash:
    jsr TickCrash
    jmp MainLoop
@do_clear:
    jsr TickStageClear
    jmp MainLoop
@do_gameover:
    jsr TickGameOver
    jmp MainLoop
@do_victory:
    jsr TickVictory
    jmp MainLoop

WaitVblank:
    lda #$00
    sta nmi_flag
@wait:
    lda nmi_flag
    beq @wait
    rts

; ---------------------------------------------------------------------------
; Joypad (DMC-safe)
; ---------------------------------------------------------------------------
ReadPadSafe:
    jsr @read_once
    sta nmi_tmp0
    jsr @read_once
    cmp nmi_tmp0
    beq @done
    lda pad_cur             ; if DMC glitched bit, keep previous steady state
@done:
    rts
@read_once:
    lda #$01
    sta JOY1
    lda #$00
    sta JOY1
    ldx #$08
@bit:
    lda JOY1
    lsr a
    rol nmi_tmp1
    dex
    bne @bit
    lda nmi_tmp1
    rts

; ---------------------------------------------------------------------------
; 32-bit Galois LFSR RNG (returns random byte in A, preserves X/Y)
; ---------------------------------------------------------------------------
NextRng:
    txa
    pha
    ldx #$08
@loop:
    lsr rng3
    ror rng2
    ror rng1
    ror rng0
    bcc @no_tap
    lda rng3
    eor #$D0
    sta rng3
@no_tap:
    dex
    bne @loop
    pla
    tax
    lda rng0
    rts

; ---------------------------------------------------------------------------
; Rendering / Nametable Helpers (called with rendering off!)
; ---------------------------------------------------------------------------
RenderOff:
    lda #$00
    sta ppu_mask_sh
    sta PPUMASK
    rts

RenderOn:
    bit PPUSTATUS
    lda #$00
    sta PPUSCROLL
    sta PPUSCROLL
    lda #$1E
    sta ppu_mask_sh
    sta PPUMASK
    lda ppu_ctrl_sh
    sta PPUCTRL
    rts

ClearNametable:
    bit PPUSTATUS
    lda #$20
    sta PPUADDR
    lda #$00
    sta PPUADDR
    ldy #$04
    ldx #$00
    lda #TILE_EMPTY
@loop:
    sta PPUDATA
    inx
    bne @loop
    dey
    bne @loop
    rts

LoadPalettes:
    bit PPUSTATUS
    lda #$3F
    sta PPUADDR
    lda #$00
    sta PPUADDR
    ldx #$00
@loop:
    lda BasePalettes,x
    sta PPUDATA
    inx
    cpx #$20
    bne @loop
    rts

LoadTitlePalettes:
    bit PPUSTATUS
    lda #$3F
    sta PPUADDR
    lda #$00
    sta PPUADDR
    ldx #$00
@loop:
    lda TitlePalettes,x
    sta PPUDATA
    inx
    cpx #$20
    bne @loop
    rts

; Patch BG Palette 1 ($3F05-$3F07) and BG Palette 3 ($3F0D-$3F0F) for stage A (0..3)
ApplyStagePal:
    lda stage_idx
    and #$03
    sta tmp0
    asl a
    adc tmp0                ; * 3
    tax
    bit PPUSTATUS
    lda #$3F
    sta PPUADDR
    lda #$05
    sta PPUADDR
    lda StagePal1Tbl,x
    sta PPUDATA
    lda StagePal1Tbl+1,x
    sta PPUDATA
    lda StagePal1Tbl+2,x
    sta PPUDATA
    lda #$3F
    sta PPUADDR
    lda #$0D
    sta PPUADDR
    lda StagePal3Tbl,x
    sta PPUDATA
    lda StagePal3Tbl+1,x
    sta PPUDATA
    lda StagePal3Tbl+2,x
    sta PPUDATA
    rts

; Write $FF-terminated string ptr0 at PPU address (X=hi, Y=lo)
DrawTextAt:
    bit PPUSTATUS
    stx PPUADDR
    sty PPUADDR
    ldy #$00
@loop:
    lda (ptr0),y
    cmp #$FF
    beq @done
    sta PPUDATA
    iny
    bne @loop
@done:
    rts

; Draw framed box: X=col, Y=row, tmp0=inner_w, tmp1=inner_h
DrawBox:
    stx tmp2                ; start col
    sty tmp3                ; start row
    ; Top row
    jsr SetPpuRowCol
    lda #TILE_BOX_TL
    sta PPUDATA
    ldx tmp0
    lda #TILE_BOX_T
@top_l:
    sta PPUDATA
    dex
    bne @top_l
    lda #TILE_BOX_TR
    sta PPUDATA
    ; Middle rows
    lda tmp1
    sta tmp4
@mid_r:
    inc tmp3
    ldx tmp2
    ldy tmp3
    jsr SetPpuRowCol
    lda #TILE_BOX_L
    sta PPUDATA
    ldx tmp0
    lda #TILE_EMPTY
@mid_c:
    sta PPUDATA
    dex
    bne @mid_c
    lda #TILE_BOX_R
    sta PPUDATA
    dec tmp4
    bne @mid_r
    ; Bottom row
    inc tmp3
    ldx tmp2
    ldy tmp3
    jsr SetPpuRowCol
    lda #TILE_BOX_BL
    sta PPUDATA
    ldx tmp0
    lda #TILE_BOX_B
@bot_l:
    sta PPUDATA
    dex
    bne @bot_l
    lda #TILE_BOX_BR
    sta PPUDATA
    rts

; Set PPUADDR for col X (0..31), row Y (0..29)
SetPpuRowCol:
    txa
    pha
    tya
    lsr a
    lsr a
    lsr a
    ora #$20
    sta PPUADDR
    tya
    and #$07
    asl a
    asl a
    asl a
    asl a
    asl a
    sta tmp5
    pla
    ora tmp5
    sta PPUADDR
    rts

HideAllSprites:
    ldx #$00
    lda #$F8
@loop:
    sta OAM_BUF,x
    inx
    inx
    inx
    inx
    bne @loop
    rts

; Queue 16x16 grid metatile: tmp0=cx (0..13), tmp1=cy (0..9), A=metatile base (0=empty)
QueueCellTile:
    pha
    ldy vram_q_len
    cpy #180
    bcc :+
    pla
    rts
:
    ldx tmp1
    lda game_mode
    bne :+
    inx
:   lda CellRowPpuHi,x
    sta VRAM_Q_BUF,y
    lda tmp0
    asl a                   ; cx * 2
    clc
    adc CellRowPpuLo,x
    sta VRAM_Q_BUF+1,y
    pla
    sta VRAM_Q_BUF+2,y
    iny
    iny
    iny
    sty vram_q_len

    ; Update attribute quadrant in ATTR_SHADOW and queue byte if changed
    ; Input: A = metatile base, X = cy (or cy+1 on Title), tmp0 = cx
    pha
    lda tmp4
    pha
    lda tmp5
    pha
    tsx
    lda $0103,x             ; metatile base
    cmp #META_FLOOR_GRASS
    beq @qa_p1
    cmp #META_WALL_GRASS
    beq @qa_p1
    cmp #META_FLOOR_PATH
    beq @qa_p3
    cmp #META_WALL_ROCK
    beq @qa_p3
    cmp #META_WALL_WATER
    beq @qa_p2
    lda #$00                ; Snake / Food / Lava / Empty -> Pal 0
    beq @qa_pal_ok
@qa_p1:
    lda #$04                ; Pal 1 * 4
    bne @qa_pal_ok
@qa_p2:
    lda #$08                ; Pal 2 * 4
    bne @qa_pal_ok
@qa_p3:
    lda #$0C                ; Pal 3 * 4
@qa_pal_ok:
    sta tmp5                ; tmp5 = pal * 4
    ldx tmp1
    lda game_mode
    bne :+
    inx
:   txa
    clc
    adc #$03
    lsr a                   ; ar = (cy_adj + 3) >> 1
    asl a
    asl a
    asl a                   ; ar * 8
    sta tmp4
    lda tmp0
    clc
    adc #$01
    lsr a                   ; ac = (cx + 1) >> 1
    ora tmp4                ; attr_idx (0..63)
    tay                     ; Y = attr_idx
    txa
    clc
    adc #$03
    and #$01
    asl a                   ; qy * 2
    sta tmp4
    lda tmp0
    clc
    adc #$01
    and #$01
    ora tmp4                ; quad (0..3)
    tax                     ; X = quad
    lda ATTR_SHADOW,y
    and AttrClearMask,x
    sta tmp4                ; tmp4 = masked old attr
    txa
    ora tmp5                ; A = pal*4 | quad
    tax
    lda tmp4
    ora AttrSetBits,x
    cmp ATTR_SHADOW,y
    beq @qa_done
    sta ATTR_SHADOW,y
    sta tmp4
    ldx vram_q_len
    cpx #180
    bcs @qa_done
    lda #$23
    sta VRAM_Q_BUF,x
    tya
    clc
    adc #$C0
    sta VRAM_Q_BUF+1,x
    lda tmp4
    sta VRAM_Q_BUF+2,x
    inx
    inx
    inx
    stx vram_q_len
@qa_done:
    pla
    sta tmp5
    pla
    sta tmp4
    pla
    rts

AttrClearMask:
    .byte $FC, $F3, $CF, $3F
AttrSetBits:
    .byte $00, $00, $00, $00 ; Pal 0
    .byte $01, $04, $10, $40 ; Pal 1
    .byte $02, $08, $20, $80 ; Pal 2
    .byte $03, $0C, $30, $C0 ; Pal 3

; ---------------------------------------------------------------------------
; Title Screen (Live 14x6 Barba Attract Demo + Menu)
; ---------------------------------------------------------------------------
EnterTitleScreen:
    lda #MODE_TITLE
    sta game_mode
    lda #$00
    sta stage_idx
    sta play_mode
    sta eaten_cnt
    sta bonus_on
    sta vram_q_len
    sta hud_dirty
    sta footer_dirty
    sta roar_tmr
    lda #META_FOOD_JAR
    sta food_kind
    ; Clear FLOOR_BUF so Title Demo arena stays pure black
    lda #$00
    ldx #GRID_BYTES
@clr_title_fl:
    sta FLOOR_BUF-1,x
    dex
    bne @clr_title_fl
    jsr WaitVblank
    jsr RenderOff
    jsr HideAllSprites
    jsr ClearNametable
    jsr LoadTitlePalettes

    ; Night sky twinkling stars (rows 0..3)
    ldx #13
@star_l:
    bit PPUSTATUS
    lda TitleStarPpuHi,x
    sta PPUADDR
    lda TitleStarPpuLo,x
    sta PPUADDR
    lda TitleStarTiles,x
    sta PPUDATA
    dex
    bpl @star_l

    ; Rows 1..4 cols 4..27: 24x4 Zelda II-style DRAGON logo
    ldx #$00
    ldy #$00
@dlogo_row:
    bit PPUSTATUS
    lda DragonRowPpuHi,x
    sta PPUADDR
    lda DragonRowPpuLo,x
    sta PPUADDR
    lda #24
    sta tmp0
@dlogo_col:
    lda DRAGON_TITLE_MAP,y
    sta PPUDATA
    iny
    dec tmp0
    bne @dlogo_col
    inx
    cpx #$04
    bcc @dlogo_row

    ; Flanking animated Palace Braziers at (col 1, row 4) and (col 29, row 4)
    bit PPUSTATUS
    lda #$20
    sta PPUADDR
    lda #$81
    sta PPUADDR
    lda #META_TORCH
    sta PPUDATA
    lda #(META_TORCH+1)
    sta PPUDATA
    lda #$20
    sta PPUADDR
    lda #$A1
    sta PPUADDR
    lda #(META_TORCH+2)
    sta PPUDATA
    lda #(META_TORCH+3)
    sta PPUDATA

    lda #$20
    sta PPUADDR
    lda #$9D
    sta PPUADDR
    lda #META_TORCH
    sta PPUDATA
    lda #(META_TORCH+1)
    sta PPUDATA
    lda #$20
    sta PPUADDR
    lda #$BD
    sta PPUADDR
    lda #(META_TORCH+2)
    sta PPUDATA
    lda #(META_TORCH+3)
    sta PPUDATA

    ; Row 6: Pedestal caps + pulsing Gems + PALACE 6 SERPENT EDITION (cols 1..30)
    bit PPUSTATUS
    lda #$20
    sta PPUADDR
    lda #$C1
    sta PPUADDR
    lda #TILE_TITLE_PAL_CAP
    sta PPUDATA
    sta PPUDATA
    lda #TILE_TITLE_GEM
    sta PPUDATA
    ldx #$00
@sub_txt:
    lda StrTitle2,x
    cmp #$FF
    beq @sub_right
    sta PPUDATA
    inx
    bne @sub_txt
@sub_right:
    lda #TILE_TITLE_GEM
    sta PPUDATA
    lda #TILE_TITLE_PAL_CAP
    sta PPUDATA
    sta PPUDATA

    ; Initialize 14x5 Demo grid with 2 corner bushes, 3-seg Barba, and first Red Jar
    jsr InitTitleDemoGrid

    ; Draw Carved Palace Arena (top row 7, 5 Demo 16x16 rows 8..17, bottom row 18)
    jsr DrawTitleBorders
    ldx #$00
@demo_row:
    lda #$00
    sta tmp2
    jsr EmitArenaSubrow
    lda #$02
    sta tmp2
    jsr EmitArenaSubrow
    inx
    cpx #DEMO_H
    bcc @demo_row
    jsr DrawInitialSnakePpu

    ; Zelda II bevel menu window (rows 20..24, cols 1..30)
    ldx #1
    ldy #20
    lda #28
    sta tmp0
    lda #3
    sta tmp1
    jsr DrawBox

    lda #<StrOptQuest
    sta ptr0
    lda #>StrOptQuest
    sta ptr0+1
    ldx #$22
    ldy #$A5                ; row 21 col 5
    jsr DrawTextAt

    lda #<StrOptEndless
    sta ptr0
    lda #>StrOptEndless
    sta ptr0+1
    ldx #$22
    ldy #$EA                ; row 23 col 10 (centered)
    jsr DrawTextAt

    ; Row 25: col 4 BEST:00000 and col 17 MUSIC: ON/OFF
    lda #<StrBestLbl
    sta ptr0
    lda #>StrBestLbl
    sta ptr0+1
    ldx #$23
    ldy #$24                ; row 25 col 4
    jsr DrawTextAt
    ldx #$00
@best_d:
    lda BEST_SCORE,x
    clc
    adc #TILE_DIGIT_0
    sta PPUDATA
    inx
    cpx #$05
    bne @best_d

    lda mus_enabled
    beq @title_mus_off
    lda #<StrMusOn
    sta ptr0
    lda #>StrMusOn
    sta ptr0+1
    bne @draw_title_mus
@title_mus_off:
    lda #<StrMusOff
    sta ptr0
    lda #>StrMusOff
    sta ptr0+1
@draw_title_mus:
    ldx #$23
    ldy #$31                ; row 25 col 17
    jsr DrawTextAt

    lda #<StrCtrl1
    sta ptr0
    lda #>StrCtrl1
    sta ptr0+1
    ldx #$23
    ldy #$43                ; row 26 col 3
    jsr DrawTextAt

    lda portal_mode
    bne @portal_hint
    lda #<StrCtrl2
    sta ptr0
    lda #>StrCtrl2
    sta ptr0+1
    ldx #$23
    ldy #$86                ; row 28 col 6
    jsr DrawTextAt
    jmp @title_attrs
@portal_hint:
    lda #<StrCtrlExit
    sta ptr0
    lda #>StrCtrlExit
    sta ptr0+1
    ldx #$23
    ldy #$85                ; row 28 col 5
    jsr DrawTextAt
@title_attrs:
    jsr WriteArenaAttributes
    lda #14
    sta chr_r1_cur
    ldx #$01
    stx MMC3_SEL
    sta MMC3_DATA
    lda mus_enabled
    beq @skip_tmus
    lda mus_on
    bne @mus_ready
    jsr TitleMusicInit
    jmp @mus_ready
@skip_tmus:
    jsr TitleMusicStop
@mus_ready:
    jsr RenderOn
    rts

DragonRowPpuHi: .byte $20, $20, $20, $20
DragonRowPpuLo: .byte $24, $44, $64, $84

DrawTitleBorders:
    bit PPUSTATUS
    lda #$20
    sta PPUADDR
    lda #$E1                ; row 7 cols 1..30
    sta PPUADDR
    lda #TILE_TITLE_PAL_CAP
    sta PPUDATA
    ldx #28
    lda #TILE_TITLE_PAL_T
@tb:
    sta PPUDATA
    dex
    bne @tb
    lda #TILE_TITLE_PAL_CAP
    sta PPUDATA

    lda #$22
    sta PPUADDR
    lda #$41                ; row 18 cols 1..30 (below Title split -> R0 stone border)
    sta PPUADDR
    ldx #30
    lda #TILE_BORDER_BRK
@bb:
    sta PPUDATA
    dex
    bne @bb
    rts

InitTitleDemoGrid:
    ldx #GRID_BYTES
@clr:
    lda #$00
    sta GRID_BUF-1,x
    lda #META_FLOOR_GRASS
    sta FLOOR_BUF-1,x
    dex
    bne @clr
    ; Decorative Hyrule Overworld Forest (Pal 1) & Water (Pal 2) 2x2 corners (no 1-tile pockets!)
    lda #CELL_WATER
    sta GRID_BUF + 0*GRID_W + 0
    sta GRID_BUF + 0*GRID_W + 1
    sta GRID_BUF + 1*GRID_W + 0
    sta GRID_BUF + 1*GRID_W + 1
    sta GRID_BUF + 4*GRID_W + 12
    sta GRID_BUF + 4*GRID_W + 13
    sta GRID_BUF + 5*GRID_W + 12
    sta GRID_BUF + 5*GRID_W + 13
    lda #CELL_WALL
    sta GRID_BUF + 0*GRID_W + 12
    sta GRID_BUF + 0*GRID_W + 13
    sta GRID_BUF + 1*GRID_W + 12
    sta GRID_BUF + 1*GRID_W + 13
    sta GRID_BUF + 4*GRID_W + 0
    sta GRID_BUF + 4*GRID_W + 1
    sta GRID_BUF + 5*GRID_W + 0
    sta GRID_BUF + 5*GRID_W + 1
    ; Spawn 3-segment Barba at (2,3)->(3,3)->(4,3) facing Right
    lda #$00
    sta tail_idx
    lda #$02
    sta head_idx
    lda #$03
    sta snake_len
    lda #DIR_RIGHT
    sta cur_dir
    sta next_dir
    lda #10
    sta step_delay
    sta step_timer
    lda #2
    sta SNAKE_X
    lda #3
    sta SNAKE_X+1
    lda #4
    sta SNAKE_X+2
    sta head_x
    lda #3
    sta SNAKE_Y
    sta SNAKE_Y+1
    sta SNAKE_Y+2
    sta head_y
    lda #DIR_RIGHT
    sta SNAKE_DIR
    sta SNAKE_DIR+1
    sta SNAKE_DIR+2
    lda #(CELL_SNAKE | DIR_RIGHT)
    sta GRID_BUF + 3*GRID_W + 2
    sta GRID_BUF + 3*GRID_W + 3
    sta GRID_BUF + 3*GRID_W + 4
    ; Initial demo Red Jar ahead at (9, 2)
    lda #9
    sta food_x
    lda #2
    sta food_y
    lda #CELL_FOOD
    sta GRID_BUF + 2*GRID_W + 9
    rts

TickTitle:
    ; Ignore Start+Select combo so portal-exit press never toggles mode
    lda pad_cur
    and #$30
    cmp #$30
    beq @tick_demo
    lda pad_edge
    and #(BTN_DOWN | BTN_SELECT)
    beq @chk_up
    inc title_sel
    lda title_sel
    cmp #$03
    bcc :+
    lda #$00
:   sta title_sel
    lda #$01
    jsr PlaySfx
    jmp @chk_b
@chk_up:
    lda pad_edge
    and #BTN_UP
    beq @chk_b
    dec title_sel
    bpl :+
    lda #$02
:   sta title_sel
    lda #$01
    jsr PlaySfx
@chk_b:
    lda pad_edge
    and #BTN_B
    beq @chk_lr
    jsr ToggleTitleMusic
    jmp @tick_demo
@chk_lr:
    lda title_sel
    cmp #$02
    bne @chk_start
    lda pad_edge
    and #(BTN_LEFT | BTN_RIGHT | BTN_START | BTN_A)
    beq @tick_demo
    jsr ToggleTitleMusic
    jmp @tick_demo
@chk_start:
    lda pad_edge
    and #(BTN_START | BTN_A)
    beq @tick_demo
    lda pad_cur
    and #$30
    cmp #$30
    beq @tick_demo
    lda #$02
    jsr PlaySfx
    lda title_sel
    sta play_mode
    jmp StartNewRun

@tick_demo:
    dec step_timer
    bne @draw_oam
    lda eaten_cnt
    bne @shrink_cycle
    lda #10
    sta step_timer
    jsr DemoStep
    jmp @draw_oam
@shrink_cycle:
    lda #4
    sta step_timer
    lda snake_len
    cmp #$04
    bcc @resume_hunt
    dec snake_len
    jsr AdvanceTail
    jmp @draw_oam
@resume_hunt:
    lda #$00
    sta eaten_cnt
    lda #10
    sta step_timer

@draw_oam:
    jsr HideAllSprites
    ; Sprites 0..1: 16x16 Barba Wyrmling cursor (8x16 pair), or 8x16 Fireball (Music toggle)
    lda title_sel
    cmp #$02
    bne @wyrm_cursor
    lda #199
    sta OAM_BUF+0
    lda #SPR_CURSOR_FB
    sta OAM_BUF+1
    lda #$00
    sta OAM_BUF+2
    lda #124
    sta OAM_BUF+3
    jmp @draw_jar_sparkle
@wyrm_cursor:
    cmp #$01
    beq @cur_endless
    lda #163
    ldx #20
    bne @cur_pos
@cur_endless:
    lda #179
    ldx #60
@cur_pos:
    sta tmp0                ; Y
    stx tmp3                ; left X
    lda frame_lo
    and #$08
    lsr a                   ; 0 or 4
    clc
    adc #SPR_WYRMLING
    sta tmp2
    ; Left 8x16 column (sprite 0)
    lda tmp0
    sta OAM_BUF+0
    lda tmp2
    sta OAM_BUF+1
    lda #$00
    sta OAM_BUF+2
    lda tmp3
    sta OAM_BUF+3
    ; Right 8x16 column (sprite 1)
    lda tmp0
    sta OAM_BUF+4
    lda tmp2
    clc
    adc #$02
    sta OAM_BUF+5
    lda #$00
    sta OAM_BUF+6
    lda tmp3
    clc
    adc #$08
    sta OAM_BUF+7

@draw_jar_sparkle:
    jsr DrawSnakeAndFoodOam
    ; Sprite 4: Sparkle over Demo food P-Bag (Title GRID_Y0 = 8)
    lda frame_lo
    and #$20
    beq @chk_glint
    lda food_x
    asl a
    asl a
    asl a
    asl a
    clc
    adc #(GRID_X0 * 8 + 4)
    sta OAM_BUF+19
    lda food_y
    asl a
    asl a
    asl a
    asl a
    clc
    adc #(TITLE_GRID_Y0 * 8 - 3)
    sta OAM_BUF+16
    lda frame_lo
    and #$08
    lsr a
    lsr a
    lsr a
    asl a
    clc
    adc #SPR_SPARKLE_0
    sta OAM_BUF+17
    lda #$01
    sta OAM_BUF+18

@chk_glint:
    ; Sprite 5: Glint sparkle cycling along DRAGON logo
    lda frame_lo
    and #$30
    bne @done_oam
    lda frame_lo
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    cmp #$03
    bcc :+
    lda #$00
:   tax
    lda TitleGlintY,x
    sta OAM_BUF+20
    lda frame_lo
    and #$04
    lsr a
    lsr a
    asl a
    clc
    adc #SPR_SPARKLE_0
    sta OAM_BUF+21
    lda #$01
    sta OAM_BUF+22
    lda TitleGlintX,x
    sta OAM_BUF+23
@done_oam:
    rts

ToggleTitleMusic:
    jsr ToggleMusicState
    ; Queue 3-tile "ON " / "OFF" at row 25 col 24 ($2338..$233A)
    ldx vram_q_len
    cpx #172
    bcs @done
    ldy #$00
    lda mus_enabled
    bne :+
    ldy #$03
:   lda #$23
    sta VRAM_Q_BUF,x
    lda #$38
    sta VRAM_Q_BUF+1,x
    lda MusStateTiles,y
    sta VRAM_Q_BUF+2,x
    lda #$23
    sta VRAM_Q_BUF+3,x
    lda #$39
    sta VRAM_Q_BUF+4,x
    lda MusStateTiles+1,y
    sta VRAM_Q_BUF+5,x
    lda #$23
    sta VRAM_Q_BUF+6,x
    lda #$3A
    sta VRAM_Q_BUF+7,x
    lda MusStateTiles+2,y
    sta VRAM_Q_BUF+8,x
    txa
    clc
    adc #$09
    sta vram_q_len
@done:
    rts

MusStateTiles:
    .byte TILE_ALPHA_A + 14, TILE_ALPHA_A + 13, TILE_EMPTY        ; "ON "
    .byte TILE_ALPHA_A + 14, TILE_ALPHA_A + 5,  TILE_ALPHA_A + 5  ; "OFF"

ToggleMusicState:
    lda mus_enabled
    eor #$01
    sta mus_enabled
    beq @mute
    jsr TitleMusicInit
    jmp @blip
@mute:
    jsr TitleMusicStop
@blip:
    lda #$01
    jmp PlaySfx

DemoStep:
    jsr DemoPickSafeDir
    bcc @do_move
    ; Coiled / trapped: shrink smoothly back down to 3 segments
    lda #$01
    sta eaten_cnt
    rts
@do_move:
    sta cur_dir
    ; Target (nx=tmp2, ny=tmp3) computed by DemoIsSafeDir
    ldx tmp3
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    ldy tmp2
    lda (ptr0),y
    cmp #CELL_FOOD
    beq @demo_eat
    lda #$01
    sta tail_erase
    jsr AdvanceTail
    jmp MoveHeadOnly
@demo_eat:
    lda #$00
    sta tail_erase
    inc snake_len
    jsr MoveHeadOnly
    jsr SpawnPrimaryFood
@ok:
    rts

; Pick non-crashing direction toward (food_x, food_y); returns dir in A (C=0) or C=1 if trapped
DemoPickSafeDir:
    lda head_x
    cmp food_x
    beq @try_y
    bcc @want_r
    lda #DIR_LEFT
    bne @chk_x
@want_r:
    lda #DIR_RIGHT
@chk_x:
    jsr DemoIsSafeDir
    bcs @try_y
    rts
@try_y:
    lda head_y
    cmp food_y
    beq @try_fallbacks
    bcc @want_d
    lda #DIR_UP
    beq @chk_y
@want_d:
    lda #DIR_DOWN
@chk_y:
    jsr DemoIsSafeDir
    bcs @try_fallbacks
    rts
@try_fallbacks:
    lda cur_dir
    jsr DemoIsSafeDir
    bcc @found
    lda cur_dir
    clc
    adc #$01
    and #$03
    jsr DemoIsSafeDir
    bcc @found
    lda cur_dir
    clc
    adc #$03
    and #$03
    jsr DemoIsSafeDir
    bcs @trapped
@found:
    clc
    rts
@trapped:
    sec
    rts

; Input A = dir (0..3); preserves A in tmp4; returns C=0 (with nx=tmp2, ny=tmp3) if safe, C=1 if blocked
DemoIsSafeDir:
    sta tmp4
    ldx cur_dir
    cmp OppDir,x
    beq @bad
    tax
    lda head_x
    clc
    adc DirDx,x
    cmp #GRID_W
    bcs @bad
    sta tmp2
    lda head_y
    clc
    adc DirDy,x
    cmp #DEMO_H
    bcs @bad
    sta tmp3
    ldx tmp3
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    ldy tmp2
    lda (ptr0),y
    beq @good
    cmp #CELL_FOOD
    bne @bad
@good:
    lda tmp4
    clc
    rts
@bad:
    sec
    rts

; ---------------------------------------------------------------------------
; Start Run / Stage Setup
; ---------------------------------------------------------------------------
StartNewRun:
    lda #$00
    sta stage_idx
    sta score0
    sta score1
    sta score2
    sta score3
    sta score4
    sta endless_cnt
    lda play_mode
    bne @endless_init
    lda #$03
    sta lives
    jmp BeginStage
@endless_init:
    lda #$01
    sta lives
    jmp BeginStage

BeginStage:
    lda #MODE_STAGE_INTRO
    sta game_mode
    lda #$00
    sta vram_q_len
    sta footer_dirty
    sta bonus_on
    sta bonus_tmr
    sta crash_flash
    ; Set stage speed & goal
    ldx stage_idx
    lda StageGoalTbl,x
    sta eaten_goal
    lda StageSpeedTbl,x
    sta step_delay
    lda play_mode
    beq @q_params
    ; Endless starts at speed 14 and ramps down
    lda #14
    sec
    sbc endless_cnt         ; endless_cnt is speed tier 0..7
    cmp #$07
    bcs :+
    lda #$07
:   sta step_delay
@q_params:
    lda #$00
    sta eaten_cnt
    jsr InitStageGridAndSnake
    jsr DrawFullArena
    lda #45
    sta mode_tmr
    rts

InitStageGridAndSnake:
    ; Load 140-byte Zelda II overworld map into GRID_BUF ($6000) & FLOOR_BUF ($6100)
    ; (Quest uses stage_idx; Endless uses Stage 0 Hyrule Field)
    ldx stage_idx
    lda play_mode
    beq :+
    ldx #$00
:   lda StageFloorTbl,x
    sta tmp4                ; region default floor metatile
    lda StagePathTbl,x
    sta tmp5                ; region path/bridge metatile
    lda StageMapPtrLo,x
    sta ptr0
    lda StageMapPtrHi,x
    sta ptr0+1
    ldy #$00
@map_loop:
    lda (ptr0),y
    beq @m_floor
    cmp #$01
    beq @m_path
    cmp #$02
    beq @m_wall
    cmp #$04
    beq @m_water
    cmp #$05
    beq @m_forest
    cmp #$06
    beq @m_wall2
    ; 3 = lava
    lda #CELL_LAVA
    sta GRID_BUF,y
    lda tmp4
    sta FLOOR_BUF,y
    jmp @m_next
@m_wall2:
    lda #CELL_WALL2
    sta GRID_BUF,y
    lda tmp4
    sta FLOOR_BUF,y
    jmp @m_next
@m_forest:
    lda #CELL_EMPTY
    sta GRID_BUF,y
    lda #META_WALL_GRASS
    sta FLOOR_BUF,y
    jmp @m_next
@m_water:
    lda #CELL_WATER
    sta GRID_BUF,y
    lda tmp4
    sta FLOOR_BUF,y
    jmp @m_next
@m_floor:
    lda #CELL_EMPTY
    sta GRID_BUF,y
    lda tmp4
    sta FLOOR_BUF,y
    jmp @m_next
@m_path:
    lda #CELL_EMPTY
    sta GRID_BUF,y
    lda tmp5
    sta FLOOR_BUF,y
    jmp @m_next
@m_wall:
    lda #CELL_WALL
    sta GRID_BUF,y
    lda tmp4
    sta FLOOR_BUF,y
@m_next:
    iny
    cpy #GRID_BYTES
    bcc @map_loop
    jsr ResetSnakeBody
    jsr SpawnPrimaryFood
    rts

ResetSnakeBody:
    ; Clear any existing snake cells if respawning after crash
    ldx #GRID_BYTES
@clr_s:
    lda GRID_BUF-1,x
    bpl :+
    lda #$00
    sta GRID_BUF-1,x
:   dex
    bne @clr_s

    ; Spawn 3-segment Barba at (x=3,4,5, y=5) facing RIGHT
    lda #$00
    sta tail_idx
    lda #$02
    sta head_idx
    lda #$03
    sta snake_len
    lda #DIR_RIGHT
    sta cur_dir
    sta next_dir
    lda #$FF
    sta queued_dir
    lda step_delay
    sta step_timer

    ; Tail (idx 0): (3, 5)
    lda #3
    sta SNAKE_X
    lda #5
    sta SNAKE_Y
    lda #DIR_RIGHT
    sta SNAKE_DIR
    ; Body (idx 1): (4, 5)
    lda #4
    sta SNAKE_X+1
    lda #5
    sta SNAKE_Y+1
    lda #DIR_RIGHT
    sta SNAKE_DIR+1
    ; Head (idx 2): (5, 5)
    lda #5
    sta SNAKE_X+2
    sta head_x
    lda #5
    sta SNAKE_Y+2
    sta head_y
    lda #DIR_RIGHT
    sta SNAKE_DIR+2

    ; Mark in GRID_BUF
    lda #(CELL_SNAKE | DIR_RIGHT)
    sta GRID_BUF + 5*GRID_W + 3
    sta GRID_BUF + 5*GRID_W + 4
    sta GRID_BUF + 5*GRID_W + 5
    rts

; Find random empty cell (GRID == 0) -> (food_x, food_y), place CELL_FOOD
SpawnPrimaryFood:
    jsr FindEmptyCell
    lda tmp0
    sta food_x
    lda tmp1
    sta food_y
    ldx tmp1
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    ldy tmp0
    lda #CELL_FOOD
    sta (ptr0),y
    ; Choose Jar vs Triforce Gem (final pickup of Quest Stage 3 is Gem!)
    lda #META_FOOD_JAR
    sta food_kind
    lda play_mode
    bne @done
    lda stage_idx
    cmp #$03
    bne @done
    lda eaten_cnt
    clc
    adc #$01
    cmp eaten_goal
    bcc @done
    lda #META_FOOD_GEM
    sta food_kind
@done:
    rts

; Returns random empty cell in tmp0 (x: 0..13) and tmp1 (y: 0..5 on Title or 0..9 in game)
; Prefers cells with >= 2 passable orthogonal neighbors to avoid one-way death traps.
FindEmptyCell:
    lda #GRID_H
    ldx game_mode
    bne :+
    lda #DEMO_H
:   sta tmp2
    ldx #64                 ; 64 random probes before deterministic fallback
@try:
    jsr NextRng
    and #$0F
    cmp #GRID_W
    bcs @try
    sta tmp0
@try_y:
    jsr NextRng
    and #$0F
    cmp tmp2
    bcs @try_y
    sta tmp1
    txa
    pha
    ldx tmp1
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    ldy tmp0
    lda (ptr0),y
    bne @retry_pop
    jsr CountSafeNeighbors
    cmp #$02
    bcs @found_pop
@retry_pop:
    pla
    tax
    dex
    bne @try
    ; Deterministic scan fallback: pass 1 requires >= 2 safe neighbors;
    ; pass 2 accepts any empty cell if the board is nearly full.
    lda #$02
    sta tmp3
@scan_pass:
    ldx #$00
@sy:
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    ldy #$00
@sx:
    lda (ptr0),y
    bne @scan_next
    sty tmp0
    stx tmp1
    lda tmp3
    beq @found_scan
    jsr CountSafeNeighbors
    cmp tmp3
    bcs @found_scan
    ldx tmp1
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    ldy tmp0
@scan_next:
    iny
    cpy #GRID_W
    bcc @sx
    inx
    cpx tmp2
    bcc @sy
    lda tmp3
    beq @none
    lda #$00
    sta tmp3
    beq @scan_pass
@none:
    ; Should never be full
    lda #$00
    sta tmp0
    sta tmp1
    rts
@found_pop:
    pla
@found_scan:
    rts

; Count passable orthogonal neighbors of (tmp0, tmp1) -> A (0..4)
; Clobbers tmp4, ptr0, X, Y; preserves tmp0, tmp1, tmp2.
CountSafeNeighbors:
    lda #$00
    sta tmp4
    ; Left: (tmp0 - 1, tmp1)
    ldy tmp0
    beq @chk_right
    dey
    ldx tmp1
    jsr @chk_cell
@chk_right:
    ldy tmp0
    iny
    cpy #GRID_W
    bcs @chk_up
    ldx tmp1
    jsr @chk_cell
@chk_up:
    ldx tmp1
    beq @chk_down
    dex
    ldy tmp0
    jsr @chk_cell
@chk_down:
    ldx tmp1
    inx
    cpx tmp2
    bcs @done
    ldy tmp0
    jsr @chk_cell
@done:
    lda tmp4
    rts

@chk_cell:
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    lda (ptr0),y
    beq @pass               ; CELL_EMPTY (0)
    cmp #CELL_FOOD
    beq @pass
    cmp #CELL_BONUS
    beq @pass
    rts
@pass:
    inc tmp4
    rts

; Draw full arena screen (PPU off, draws HUD, borders, obstacles, snake, food, attributes)
DrawFullArena:
    jsr WaitVblank
    jsr RenderOff
    jsr HideAllSprites
    jsr ClearNametable
    jsr LoadPalettes
    jsr ApplyStagePal

    ; HUD divider row 3 ($2060)
    bit PPUSTATUS
    lda #$20
    sta PPUADDR
    lda #$60
    sta PPUADDR
    ldx #32
    lda #TILE_DIVIDER
@div:
    sta PPUDATA
    dex
    bne @div

    ; Top & Bottom borders: row 5 ($20A1..$20BE) and row 26 ($2341..$235E)
    lda #$20
    sta PPUADDR
    lda #$A1
    sta PPUADDR
    ldx #30
    lda #TILE_BORDER_BRK
@tb:
    sta PPUDATA
    dex
    bne @tb

    lda #$23
    sta PPUADDR
    lda #$41
    sta PPUADDR
    ldx #30
    lda #TILE_BORDER_BRK
@bb:
    sta PPUDATA
    dex
    bne @bb

    ; Side borders + Playfield rows cy = 0..9 (each 2 PPU rows high: 6..25)
    ldx #$00                ; cy = 0..9
@row_loop:
    lda #$00
    sta tmp2
    jsr EmitArenaSubrow
    lda #$02
    sta tmp2
    jsr EmitArenaSubrow
    inx
    cpx #GRID_H
    bcc @row_loop

    ; Stage 4 outer corner 2x2 braziers with animated META_TORCH
    lda play_mode
    bne @no_torches
    lda stage_idx
    cmp #$03
    bne @no_torches
    ldx #$03
@tl_loop:
    lda Stage3TorchHi,x
    sta PPUADDR
    lda Stage3TorchLo,x
    sta tmp0
    sta PPUADDR
    lda #META_TORCH
    sta PPUDATA
    lda #(META_TORCH+1)
    sta PPUDATA
    lda Stage3TorchHi,x
    sta PPUADDR
    lda tmp0
    clc
    adc #$20
    sta PPUADDR
    lda #(META_TORCH+2)
    sta PPUDATA
    lda #(META_TORCH+3)
    sta PPUDATA
    dex
    bpl @tl_loop
@no_torches:

    ; Draw initial snake segments on PPU
    jsr DrawInitialSnakePpu

    ; Draw HUD & Footer
    jsr WriteHudFull
    jsr WriteHudDigitsVblank
    lda #<StrFooterPlay
    sta ptr0
    lda #>StrFooterPlay
    sta ptr0+1
    ldx #$23
    ldy #$82                ; row 28 col 2
    jsr DrawTextAt

    ; Compute Attribute Table ($23C0-$23FF)
    jsr WriteArenaAttributes
    lda #$02
    sta chr_r1_cur
    ldx #$01
    stx MMC3_SEL
    sta MMC3_DATA
    jsr RenderOn
    rts

Stage3TorchHi: .byte $20, $20, $23, $23
Stage3TorchLo: .byte $80, $9E, $40, $5E

EmitArenaSubrow:
    stx tmp3                ; preserve grid row cy
    lda game_mode
    bne :+
    inx
:   lda CellRowPpuHi,x
    sta PPUADDR
    lda CellRowPpuLo,x
    sec
    sbc #$01                ; col 1 (left border)
    ldy tmp2
    beq :+
    clc
    adc #$20                ; bottom half of 16x16 row (zero carry)
:   sta PPUADDR
    lda #TILE_BORDER_BRK
    sta PPUDATA
    ldx tmp3                ; restore grid row cy for Mul14Lo/Hi

    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    ldy #$00
@col_loop:
    lda (ptr0),y
    beq @c_empty
    cmp #CELL_WALL
    beq @c_wall
    cmp #CELL_LAVA
    beq @c_lava
    cmp #CELL_WATER
    beq @c_water
    cmp #CELL_WALL2
    beq @c_wall2
    ; Snake, Food, Bonus, Empty all draw underlying FLOOR_BUF (transparent OAM sprites sit above!)
@c_empty:
    inc ptr0+1              ; FLOOR_BUF + cy*14
    lda (ptr0),y
    dec ptr0+1              ; restore GRID_BUF + cy*14
    bne @emit_c
    lda #$00
    sta PPUDATA
    sta PPUDATA
    jmp @next_c
@c_wall:
    lda game_mode
    bne :+
    lda #META_WALL_GRASS    ; Title attract demo keeps decorative Hyrule bushes
    bne @emit_c
:   txa
    pha
    ldx stage_idx
    lda play_mode
    beq :+
    ldx #$00
:   lda StageObsTileTbl,x
    sta tmp0
    pla
    tax
    lda tmp0
    bne @emit_c
@c_lava:
    lda #META_LAVA
    bne @emit_c
@c_water:
    lda game_mode
    bne :+
    lda #META_TITLE_WATER
    bne @emit_c
:   lda #META_WALL_WATER
    bne @emit_c
@c_wall2:
    txa
    pha
    ldx stage_idx
    lda play_mode
    beq :+
    ldx #$00
:   lda StageObs2TileTbl,x
    sta tmp0
    pla
    tax
    lda tmp0
@emit_c:
    clc
    adc tmp2                ; +0 (top half) or +2 (bottom half)
    sta PPUDATA
    clc
    adc #$01
    sta PPUDATA
@next_c:
    iny
    cpy #GRID_W
    bcc @col_loop

    lda #TILE_BORDER_BRK
    sta PPUDATA
    rts

DrawInitialSnakePpu:
    rts

; Write 16x16 metatile A (0=empty) directly to PPU with rendering OFF at (tmp0=cx, tmp1=cy)
WriteDirectCell:
    pha
    ldx tmp1
    lda game_mode
    bne :+
    inx
:   lda CellRowPpuHi,x
    sta PPUADDR
    lda tmp0
    asl a
    clc
    adc CellRowPpuLo,x
    sta tmp2
    sta PPUADDR
    pla
    beq @empty
    pha
    sta PPUDATA
    clc
    adc #$01
    sta PPUDATA
    lda CellRowPpuHi,x
    sta PPUADDR
    lda tmp2
    clc
    adc #$20
    sta PPUADDR
    pla
    clc
    adc #$02
    sta PPUDATA
    clc
    adc #$01
    sta PPUDATA
    rts
@empty:
    sta PPUDATA
    sta PPUDATA
    lda CellRowPpuHi,x
    sta PPUADDR
    lda tmp2
    clc
    adc #$20
    sta PPUADDR
    lda #$00
    sta PPUDATA
    sta PPUDATA
    rts

; Compute PPU attributes $23C0-$23FF:
; Each attribute byte covers 4x4 tiles (screen col_base = ac*4, row_base = ar*4):
;   quad 0 (TL): bits 0-1, quad 1 (TR): bits 2-3
;   quad 2 (BL): bits 4-5, quad 3 (BR): bits 6-7
WriteArenaAttributes:
    bit PPUSTATUS
    lda #$23
    sta PPUADDR
    lda #$C0
    sta PPUADDR
    ldx #$00                ; attr row 0..7
@ar_loop:
    stx tmp2
    ldy #$00                ; attr col 0..7
@ac_loop:
    ldx tmp2
    txa
    bne @not_row0
    lda game_mode
    beq @title_a0
    lda #$AA                ; gameplay HUD rows 0..3: Pal 2 (Z2 white-on-blue)
    bne @emit_attr
@title_a0:
    tya
    beq @title_a0_edge
    cmp #$07
    beq @title_a0_edge
    lda #$AA                ; Title rows 0..3 (DRAGON + stars): Pal 2
    bne @emit_attr
@title_a0_edge:
    lda #$00                ; Title outer stars: Pal 0
    beq @emit_attr
@not_row0:
    cmp #$07
    bne @not_row7
    lda game_mode
    beq :+
    lda #$AA                ; gameplay attr row 7 (footer): Pal 2 (white-on-blue)
    bne @emit_attr
:   lda #$FF                ; Title attr row 7 (footer): Pal 3
    bne @emit_attr
@not_row7:
    lda game_mode
    bne @arena_attr
    txa
    cmp #$01
    bne @chk_title_menu
    tya
    beq @title_a1_edge
    cmp #$07
    beq @title_a1_edge
    lda #$FA                ; Title rows 4..5 (DRAGON bot) Pal 2, rows 6..7 Pal 3
    bne @emit_attr
@title_a1_edge:
    lda #$F0                ; Title rows 4..5 (Braziers) Pal 0, rows 6..7 Pal 3
    bne @emit_attr
@chk_title_menu:
    cmp #$05
    bcs @title_menu_attr    ; Title menu rows 20..27: Pal 0
@arena_attr:
    sty tmp3
    jsr ComputeAttrByte
    ldx tmp2
    ldy tmp3
    jmp @emit_attr
@title_menu_attr:
    lda #$00
@emit_attr:
    sta PPUDATA
    pha
    lda tmp2
    asl a
    asl a
    asl a                   ; ar * 8
    sty tmp3
    ora tmp3                ; attr_idx (0..63)
    tax
    pla
    sta ATTR_SHADOW,x
    iny
    cpy #$08
    bcc @ac_loop
    ldx tmp2
    inx
    cpx #$08
    bcc @ar_loop
    rts

; Input: tmp2 = ar (1..6), tmp3 = ac (0..7). Returns A = attribute byte.
ComputeAttrByte:
    lda #$00
    sta tmp4                ; accumulated attr byte
    ; Quad 3 (BR: dx=+2, dy=+2), Quad 2 (BL: dx=0, dy=+2), Quad 1 (TR: dx=+2, dy=0), Quad 0 (TL: dx=0, dy=0)
    lda #$03
    sta tmp5
@q_loop:
    lda tmp3
    asl a
    asl a                   ; ac * 4
    ldx tmp5
    cpx #$01
    beq @add2x
    cpx #$03
    beq @add2x
    bne @x_ok
@add2x:
    clc
    adc #$02
@x_ok:
    sta tmp0                ; screen col (0..30)
    lda tmp2
    asl a
    asl a                   ; ar * 4
    cpx #$02
    bcc @y_ok
    clc
    adc #$02
@y_ok:
    sta tmp1                ; screen row (4..27)
    jsr QuadPaletteForScreenXY
    asl tmp4
    asl tmp4
    ora tmp4
    sta tmp4
    dec tmp5
    bpl @q_loop
    lda tmp4
    rts

; Given screen col tmp0 (even, 0..30) and screen row tmp1 (even, 4..26), return palette 0..3
QuadPaletteForScreenXY:
    lda #GRID_H
    ldx game_mode
    bne :+
    lda #DEMO_H
:   asl a
    clc
    ldx game_mode
    bne :+
    adc #TITLE_GRID_Y0
    bne :++
:   adc #GRID_Y0
:   sta ptr0                ; bottom edge row in tiles (18 on Title, 26 in Gameplay)
    lda #GRID_Y0
    ldx game_mode
    bne :+
    lda #TITLE_GRID_Y0
:   sta ptr1                ; top edge row in tiles (8 on Title, 6 in Gameplay)
    lda tmp1
    cmp ptr1
    bcc @outer_quad
    cmp ptr0
    bcs @outer_quad
    lda tmp0
    cmp #GRID_X0
    bcc @outer_quad
    cmp #(GRID_X0 + GRID_W * 2)
    bcs @outer_quad
    ; Inside playfield: grid_x = (tmp0 - GRID_X0) >> 1, grid_y = (tmp1 - ptr1) >> 1
    sec
    sbc #GRID_X0
    lsr a
    tay
    lda tmp1
    sec
    sbc ptr1
    lsr a
    tax
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    lda (ptr0),y
    cmp #CELL_WALL
    beq @pal_wall
    cmp #CELL_WATER
    beq @pal_water
    cmp #CELL_LAVA
    beq @pal_lava
    cmp #CELL_WALL2
    beq @pal_wall2
@pal_empty:
    inc ptr0+1              ; FLOOR_BUF + grid_y*14
    lda (ptr0),y
    dec ptr0+1
    beq @pal_title_empty    ; 0 = Title demo pure black -> Pal 0
    cmp #META_FLOOR_PATH
    beq @pal_path
    cmp #META_FLOOR_BRIDGE
    beq @pal_path
    lda #$01                ; Stage floors (Grass/Rock/Palace/GP) -> Pal 1
    rts
@pal_title_empty:
    lda #$00
    rts
@pal_wall2:
    lda play_mode
    bne @pal_grass
    lda stage_idx
    cmp #$03
    beq @pal_path           ; Stage 3 Great Palace Orb Pedestal -> Pal 3 (Teal/Cyan)
    bne @pal_grass          ; Stage 2 Palace Stone Block -> Pal 1 (Gray/White)
@pal_grass:
    lda #$01                ; Forest / Palace Brick / GP Obsidian -> Pal 1
    rts
@pal_path:
    lda #$03                ; Overworld Road, Palace Bridge & Mountains -> Pal 3
    rts
@pal_wall:
    lda game_mode
    beq @pal_grass          ; Title decorative bushes -> Pal 1
    ldx stage_idx
    lda play_mode
    beq :+
    ldx #$00
:   lda StageObsTileTbl,x
    cmp #META_WALL_ROCK
    beq @pal_path           ; Death Mountain peaks -> Pal 3 ($17/$28/$30)
    lda #$01                ; Forest / Palace Brick / GP Obsidian -> Pal 1
    rts
@pal_water:
    lda #$02                ; Overworld Water -> Pal 2
    rts
@pal_lava:
    lda #$00                ; Animated lava & corner torches -> Pal 0 ($16/$27/$30)
    rts
@outer_quad:
    ; Stage 3 outer corner torches use Pal 2 (glowing flames)
    lda play_mode
    bne @border_pal
    lda stage_idx
    cmp #$03
    bne @border_pal
    lda tmp0
    beq @chk_ty
    cmp #30
    bne @border_pal
@chk_ty:
    lda tmp1
    cmp #$04
    beq @pal_lava
    cmp #26
    beq @pal_lava
@border_pal:
    lda #$03                ; Stone border -> Pal 3
    rts

; ---------------------------------------------------------------------------
; HUD Drawing: Full labels (rendering off) + fast VBlank digit updates
; ---------------------------------------------------------------------------
WriteHudFull:
    bit PPUSTATUS
    lda #$20
    sta PPUADDR
    lda #$21
    sta PPUADDR
    lda play_mode
    bne @hud_endless

    ldx #$00
@hq:
    lda StrHudQuest,x
    cmp #$FF
    beq @hud_row2
    sta PPUDATA
    inx
    bne @hq

@hud_endless:
    ldx #$00
@he:
    lda StrHudEndless,x
    cmp #$FF
    beq @hud_row2
    sta PPUDATA
    inx
    bne @he

@hud_row2:
    lda #$20
    sta PPUADDR
    lda #$41
    sta PPUADDR
    ldx #$00
@hs:
    lda StrHudScore,x
    cmp #$FF
    beq @hs_done
    sta PPUDATA
    inx
    bne @hs
@hs_done:
    lda play_mode
    bne @done
    lda #$20
    sta PPUADDR
    lda #$4F
    sta PPUADDR
    ldx stage_idx
    lda StageNamePtrLo,x
    sta ptr0
    lda StageNamePtrHi,x
    sta ptr0+1
    ldy #$00
@sn:
    lda (ptr0),y
    cmp #$FF
    beq @done
    sta PPUDATA
    iny
    bne @sn
@done:
    rts

WriteHudDigitsVblank:
    bit PPUSTATUS
    lda play_mode
    bne @d_endless

    ; Quest STG digit ($202D)
    lda #$20
    sta PPUADDR
    lda #$2D
    sta PPUADDR
    lda stage_idx
    clc
    adc #(TILE_DIGIT_0 + 1)
    sta PPUDATA
    ; LEN ($2035..$2039)
    lda #$20
    sta PPUADDR
    lda #$35
    sta PPUADDR
    lda eaten_cnt
    jsr EmitDec2
    lda #TILE_SLASH
    sta PPUDATA
    lda eaten_goal
    jsr EmitDec2
    ; Lives ($203D)
    lda #$20
    sta PPUADDR
    lda #$3D
    sta PPUADDR
    lda lives
    clc
    adc #TILE_DIGIT_0
    sta PPUDATA
    jmp @d_score

@d_endless:
    lda #$20
    sta PPUADDR
    lda #$35
    sta PPUADDR
    lda snake_len
    jsr EmitDec2
    lda #$20
    sta PPUADDR
    lda #$5A
    sta PPUADDR
    ldx #$00
@hb:
    lda BEST_SCORE,x
    clc
    adc #TILE_DIGIT_0
    sta PPUDATA
    inx
    cpx #$05
    bne @hb

@d_score:
    lda #$20
    sta PPUADDR
    lda #$47
    sta PPUADDR
    ldx #$00
@hd:
    lda score0,x
    clc
    adc #TILE_DIGIT_0
    sta PPUDATA
    inx
    cpx #$05
    bne @hd
    lda #$00
    sta hud_dirty
    rts

; Emit 2-digit decimal (0..99) in A to PPUDATA
EmitDec2:
    ldx #$00
@tens:
    cmp #10
    bcc @emit
    sbc #10
    inx
    bne @tens
@emit:
    pha
    txa
    clc
    adc #TILE_DIGIT_0
    sta PPUDATA
    pla
    clc
    adc #TILE_DIGIT_0
    sta PPUDATA
    rts

; ---------------------------------------------------------------------------
; Stage Intro / Paused / Crash / Stage Clear / Game Over / Victory
; ---------------------------------------------------------------------------
TickIntro:
    jsr DrawPlayOam
    dec mode_tmr
    bne @wait
    lda #MODE_PLAYING
    sta game_mode
@wait:
    rts

TickPaused:
    lda pad_edge
    and #BTN_START
    beq @chk_mus_tog
    ; Ignore if Select also held (Start+Select return)
    lda pad_cur
    and #BTN_SELECT
    bne @done
    lda #$01
    jsr PlaySfx
    lda #MODE_PLAYING
    sta game_mode
    jsr ShowFooterPlay
    rts
@chk_mus_tog:
    lda pad_cur
    and #BTN_START
    bne @done
    lda pad_edge
    and #(BTN_B | BTN_SELECT)
    beq @done
    jsr ToggleMusicState
    jsr ShowFooterPaused
@done:
    rts

ShowFooterPaused:
    lda mus_enabled
    beq @off
    lda #<StrPausedOn
    sta ptr0
    lda #>StrPausedOn
    sta ptr0+1
    jmp QueueFooterText
@off:
    lda #<StrPausedOff
    sta ptr0
    lda #>StrPausedOff
    sta ptr0+1
    jmp QueueFooterText

ShowFooterPlay:
    lda #<StrFooterPlay
    sta ptr0
    lda #>StrFooterPlay
    sta ptr0+1
    jmp QueueFooterText

QueueFooterText:
    lda ptr0
    sta footer_ptr
    lda ptr0+1
    sta footer_ptr+1
    lda #$01
    sta footer_dirty
    rts

WriteFooterVblank:
    bit PPUSTATUS
    lda #$23
    sta PPUADDR
    lda #$82                ; row 28 col 2
    sta PPUADDR
    ldy #$00
@loop:
    lda (footer_ptr),y
    cmp #$FF
    beq @done
    sta PPUDATA
    iny
    bne @loop
@done:
    lda #$00
    sta footer_dirty
    rts

TickPlaying:
    ; Pause check
    lda pad_edge
    and #BTN_START
    beq @read_steer
    lda pad_cur
    and #BTN_SELECT
    bne @read_steer
    lda #$01
    jsr PlaySfx
    lda #MODE_PAUSED
    sta game_mode
    jsr ShowFooterPaused
    rts

@read_steer:
    ; Buffer directional turns (up to 2 orthogonal turns queued)
    lda pad_edge
    and #$0F
    beq @tick_bonus
    jsr BufferSteerInput

@tick_bonus:
    lda bonus_on
    beq @step_tmr
    dec bonus_tmr
    bne @step_tmr
    ; Expire bonus fairy
    lda #$00
    sta bonus_on
    ldx bonus_y
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    ldy bonus_x
    lda (ptr0),y
    cmp #CELL_BONUS
    bne @step_tmr
    lda #CELL_EMPTY
    sta (ptr0),y

@step_tmr:
    dec step_timer
    bne @oam
    lda step_delay
    sta step_timer
    jsr StepSnake
@oam:
    lda game_mode
    cmp #MODE_PLAYING
    bne @ret
    jsr DrawPlayOam
@ret:
    rts

; Convert D-pad edge into buffered turn (next_dir / queued_dir)
BufferSteerInput:
    lda pad_edge
    and #BTN_UP
    beq :+
    lda #DIR_UP
    jmp @try_dir
:   lda pad_edge
    and #BTN_RIGHT
    beq :+
    lda #DIR_RIGHT
    jmp @try_dir
:   lda pad_edge
    and #BTN_DOWN
    beq :+
    lda #DIR_DOWN
    jmp @try_dir
:   lda #DIR_LEFT
@try_dir:
    sta tmp0
    ; Compare against next_dir if not yet stepped, or cur_dir
    lda next_dir
    cmp cur_dir
    beq @set_next
    ; Already have 1 buffered turn: check if tmp0 is non-opposite to next_dir -> put in queued_dir
    tax
    lda OppDir,x
    cmp next_dir
    beq @done
    lda tmp0
    cmp next_dir
    beq @done
    sta queued_dir
    rts
@set_next:
    ldx tmp0
    lda OppDir,x
    cmp cur_dir
    beq @done               ; ignore 180-degree self-reverse!
    lda tmp0
    sta next_dir
@done:
    rts

; ---------------------------------------------------------------------------
; Core Snake Movement & Collision Step
; ---------------------------------------------------------------------------
StepSnake:
    ; Consume next_dir -> new_dir, and promote queued_dir if present
    lda next_dir
    sta cur_dir
    lda queued_dir
    cmp #$FF
    beq @no_q
    sta next_dir
    lda #$FF
    sta queued_dir
    jmp @dir_ready
@no_q:
    lda cur_dir
    sta next_dir
@dir_ready:
    ldx cur_dir
    lda head_x
    clc
    adc DirDx,x
    sta tmp2                ; nx
    lda head_y
    clc
    adc DirDy,x
    sta tmp3                ; ny

    ; Check arena bounds first (0 <= nx < 28, 0 <= ny < 20)
    lda tmp2
    cmp #GRID_W
    bcs @hit_crash
    lda tmp3
    cmp #GRID_H
    bcs @hit_crash

    ; Read target cell at (nx, ny)
    ldx tmp3
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    ldy tmp2
    lda (ptr0),y
    cmp #CELL_WALL
    beq @hit_crash
    cmp #CELL_LAVA
    beq @hit_crash
    cmp #CELL_WATER
    beq @hit_crash
    cmp #CELL_WALL2
    beq @hit_crash

    ; Check if eating food or bonus
    cmp #CELL_FOOD
    beq @ate_primary
    cmp #CELL_BONUS
    bne :+
    jmp @ate_bonus
:

    ; Normal move: erase tail FIRST (allows chasing own tail seamlessly!)
    lda #$01
    sta tail_erase
    jsr AdvanceTail
    ; Now re-check target cell for snake body collision!
    ldx tmp3
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    ldy tmp2
    lda (ptr0),y
    bmi @hit_crash
    jmp @move_head

@hit_crash:
    jmp TriggerCrash

@ate_primary:
    lda #$00
    sta tail_erase
    lda #$03                ; eat SFX
    jsr PlaySfx
    ; +10 points (add 1 to score3)
    lda #$01
    ldx #$03
    jsr AddScoreDigit
    inc eaten_cnt
    lda snake_len
    cmp #250
    bcs :+
    inc snake_len
:   jsr UpdateEndlessBest
    lda #$01
    sta hud_dirty

    ; Quest stage goal check
    lda play_mode
    bne @endless_eat
    lda eaten_cnt
    cmp eaten_goal
    bcc @spawn_next
    ; Stage Cleared!
    jmp TriggerStageClear

@endless_eat:
    ; Speed up every 5 pickups (up to tier 7)
    lda eaten_cnt
    cmp #5
    bcc @chk_bonus_spawn
    lda #$00
    sta eaten_cnt
    lda endless_cnt
    cmp #$07
    bcs @chk_bonus_spawn
    inc endless_cnt
    lda #14
    sec
    sbc endless_cnt
    sta step_delay
@chk_bonus_spawn:
    ; Move head first so neither bonus fairy nor primary food lands on head
    ; (and MoveHeadOnly consumes tmp2/tmp3 before FindEmptyCell overwrites them).
    jsr MoveHeadOnly
    ; Every 4th total pickup, spawn bonus fairy if none active
    lda snake_len
    and #$03
    bne @spawn_food
    lda bonus_on
    bne @spawn_food
    jsr SpawnBonusFairy
    jmp @spawn_food
@spawn_next:
    ; Move head first so SpawnPrimaryFood never lands on head!
    jsr MoveHeadOnly
@spawn_food:
    jsr SpawnPrimaryFood
    rts

@ate_bonus:
    lda #$00
    sta tail_erase
    sta bonus_on
    lda #$04                ; bonus chime
    jsr PlaySfx
    lda #$05                ; +50 points
    ldx #$03
    jsr AddScoreDigit
    lda snake_len
    cmp #250
    bcs :+
    inc snake_len
:   jsr UpdateEndlessBest
    lda #$01
    sta hud_dirty
    jsr MoveHeadOnly
    rts

@move_head:
    jsr MoveHeadOnly
    rts

; Replace old head tile with body/corner, advance head_idx
MoveHeadOnly:
    ; Old head at head_idx: record exit direction on old head segment
    ldx head_idx
    lda cur_dir
    sta SNAKE_DIR,x
    lda SNAKE_X,x
    sta tmp0
    lda SNAKE_Y,x
    sta tmp1
    ; Update GRID_BUF at old head with new exit dir
    ldx tmp1
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    ldy tmp0
    lda cur_dir
    ora #CELL_SNAKE
    sta (ptr0),y

    ; Advance head_idx to (nx=tmp2, ny=tmp3)
    inc head_idx
    ldx head_idx
    lda tmp2
    sta SNAKE_X,x
    sta head_x
    lda tmp3
    sta SNAKE_Y,x
    sta head_y
    lda cur_dir
    sta SNAKE_DIR,x

    ldx tmp3
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    ldy tmp2
    lda cur_dir
    ora #CELL_SNAKE
    sta (ptr0),y
    rts

; Returns META_HEAD_BASE+cur_dir*4 or META_OPEN_BASE+cur_dir*4 in A
ComputeHeadTile:
    lda head_x
    sec
    sbc food_x
    bcs :+
    eor #$FF
    adc #$01
:   sta tmp4
    lda head_y
    sec
    sbc food_y
    bcs :+
    eor #$FF
    adc #$01
:   clc
    adc tmp4
    cmp #$03
    bcs @closed
    lda cur_dir
    asl a
    asl a
    clc
    adc #META_OPEN_BASE
    rts
@closed:
    lda cur_dir
    asl a
    asl a
    clc
    adc #META_HEAD_BASE
    rts

AdvanceTail:
    ldx tail_idx
    lda SNAKE_X,x
    sta tmp0
    lda SNAKE_Y,x
    sta tmp1
    ; Clear old tail in GRID_BUF (underlying Grass/Road nametable stays intact!)
    ldx tmp1
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    ldy tmp0
    lda #CELL_EMPTY
    sta (ptr0),y
    inc tail_idx
    rts

SpawnBonusFairy:
    jsr FindEmptyCell
    lda tmp0
    sta bonus_x
    lda tmp1
    sta bonus_y
    ldx tmp1
    lda Mul14Lo,x
    sta ptr0
    lda Mul14Hi,x
    sta ptr0+1
    ldy tmp0
    lda #CELL_BONUS
    sta (ptr0),y
    lda #$01
    sta bonus_on
    lda #240                ; 4 seconds
    sta bonus_tmr
    rts

; Add A (1..9) to score digit at index X (0..4, 4=ones, 3=tens...)
AddScoreDigit:
    clc
    adc score0,x
    cmp #10
    bcc @ok
    sbc #10
    sta score0,x
    dex
    bmi @cap
    lda #$01
    jmp AddScoreDigit
@ok:
    sta score0,x
    rts
@cap:
    lda #$09
    sta score0
    sta score1
    sta score2
    sta score3
    sta score4
    rts

UpdateEndlessBest:
    lda play_mode
    beq @done
    ldx #$00
@cmp_l:
    lda score0,x
    cmp BEST_SCORE,x
    bcc @done
    bne @copy
    inx
    cpx #$05
    bcc @cmp_l
    rts
@copy:
    ldx #$04
@cp:
    lda score0,x
    sta BEST_SCORE,x
    dex
    bpl @cp
    lda snake_len
    cmp BEST_LEN
    bcc @done
    sta BEST_LEN
@done:
    rts

; ---------------------------------------------------------------------------
; Live OAM Accents during Gameplay (Food Sparkle)
; ---------------------------------------------------------------------------
DrawPlayOam:
    jsr HideAllSprites
    jsr DrawSnakeAndFoodOam
    ; Sprite 0: Sparkle over primary food or bonus fairy (16x16 centered)
    lda bonus_on
    beq @sparkle_food
    lda bonus_x
    asl a
    asl a
    asl a
    asl a
    clc
    adc #(GRID_X0 * 8 + 4)
    sta OAM_BUF+3
    lda bonus_y
    asl a
    asl a
    asl a
    asl a
    clc
    adc #(GRID_Y0 * 8 - 3)
    sta OAM_BUF
    jmp @sparkle_tile
@sparkle_food:
    lda frame_lo
    and #$20
    beq @done
    lda food_x
    asl a
    asl a
    asl a
    asl a
    clc
    adc #(GRID_X0 * 8 + 4)
    sta OAM_BUF+3
    lda food_y
    asl a
    asl a
    asl a
    asl a
    clc
    adc #(GRID_Y0 * 8 - 3)
    sta OAM_BUF
@sparkle_tile:
    lda frame_lo
    and #$08
    lsr a
    lsr a
    lsr a
    asl a
    clc
    adc #SPR_SPARKLE_0
    sta OAM_BUF+1
    lda #$01                ; SPR Pal 1 (cyan/white)
    sta OAM_BUF+2
@done:
    rts

; Draw Primary Food (OAM+8..15), Bonus Fairy (OAM+16..23), and Barba Snake (OAM+24..255, rotated)
DrawSnakeAndFoodOam:
    lda #(GRID_Y0 * 8 - 1)
    ldx game_mode
    bne :+
    lda #(TITLE_GRID_Y0 * 8 - 1)
:   sta tmp0                ; py_base (47 in Gameplay, 63 on Title)

    ; Primary Food -> OAM_BUF+8..15
    lda food_y
    asl a
    asl a
    asl a
    asl a
    clc
    adc tmp0
    sta OAM_BUF+8
    sta OAM_BUF+12
    lda food_x
    asl a
    asl a
    asl a
    asl a
    clc
    adc #(GRID_X0 * 8)
    sta OAM_BUF+11
    clc
    adc #$08
    sta OAM_BUF+15
    lda food_kind
    cmp #META_FOOD_GEM
    beq @oam_gem
    lda #SPR_FOOD_JAR
    sta OAM_BUF+9
    lda #(SPR_FOOD_JAR + 2)
    sta OAM_BUF+13
    lda #$00                ; SPR Pal 0 (red/amber/white)
    beq @oam_food_attr
@oam_gem:
    lda #SPR_FOOD_GEM
    sta OAM_BUF+9
    lda #(SPR_FOOD_GEM + 2)
    sta OAM_BUF+13
    lda #$01                ; SPR Pal 1 (cyan/white)
@oam_food_attr:
    sta OAM_BUF+10
    sta OAM_BUF+14

    ; Bonus Fairy -> OAM_BUF+16..23 (Gameplay only when bonus_on != 0)
    lda bonus_on
    bne :+
    jmp @oam_snake
:   lda bonus_y
    asl a
    asl a
    asl a
    asl a
    clc
    adc tmp0
    sta OAM_BUF+16
    sta OAM_BUF+20
    lda bonus_x
    asl a
    asl a
    asl a
    asl a
    clc
    adc #(GRID_X0 * 8)
    sta OAM_BUF+19
    clc
    adc #$08
    sta OAM_BUF+23
    lda #SPR_FOOD_FAIRY
    sta OAM_BUF+17
    lda #(SPR_FOOD_FAIRY + 2)
    sta OAM_BUF+21
    lda #$01
    sta OAM_BUF+18
    sta OAM_BUF+22

@oam_snake:
    lda snake_len
    bne :+
    jmp @snake_done
:
    ; Rotate starting OAM slot by +11 mod 29 each frame, and step by +7*8 (56)
    ; mod 232 per segment so busy rows flicker evenly instead of dropping tiles.
    lda oam_phase
    clc
    adc #11
    cmp #29
    bcc :+
    sbc #29
:   sta oam_phase
    asl a
    asl a
    asl a
    clc
    adc #$18                ; start OAM byte offset: 24 + oam_phase*8
    sta tmp3

    ; Always emit head_idx first (at rotating tmp3), then up to 28 body/tail segments.
    lda head_idx
    sta tmp1
    jsr @draw_one_seg

    lda snake_len
    sec
    sbc #$01                ; body_len = snake_len - 1
    beq @snake_done
    cmp #29
    bcc @body_fits
    sta tmp2                ; tmp2 = body_len (29..139)
    ; Pick interlace stride (2..5) so body segments alternate evenly (no crawling gaps)
    ldx #$02
    cmp #57
    bcc @got_step
    inx
    cmp #85
    bcc @got_step
    inx
    cmp #113
    bcc @got_step
    inx
@got_step:
    stx tmp5                ; tmp5 = interlace step (2..5)
    ldy snake_oam_off
    iny
    tya
    cmp tmp5
    bcc :+
    lda #$00
:   sta snake_oam_off
    clc
    adc tail_idx
    sta tmp1
    lda tmp2
    sec
    sbc snake_oam_off       ; remaining body count from offset
    sta tmp2
@interlace_loop:
    jsr @draw_one_seg
    lda tmp1
    clc
    adc tmp5
    sta tmp1
    lda tmp2
    sec
    sbc tmp5
    sta tmp2
    beq @snake_done
    bcs @interlace_loop
    bcc @snake_done
@body_fits:
    sta tmp2
    lda tail_idx
    sta tmp1
@seg_loop:
    jsr @draw_one_seg
    inc tmp1
    dec tmp2
    bne @seg_loop
@snake_done:
    rts

@draw_one_seg:
    ldx tmp1
    cpx head_idx
    bne @not_head
    jsr ComputeHeadTile
    jmp @got_meta
@not_head:
    cpx tail_idx
    bne @is_body
    ldy SNAKE_DIR,x
    lda OppDir,y
    asl a
    asl a
    clc
    adc #META_TAIL_BASE
    bne @got_meta
@is_body:
    dex
    lda SNAKE_DIR,x
    asl a
    asl a
    inx
    ora SNAKE_DIR,x
    tay
    lda BodyCornerTbl,y
@got_meta:
    clc
    adc #$09                ; bg_meta ($38..$7C) -> 8x16 SPR left tile ($41..$85)
    sta tmp4                ; left tile
    lda SNAKE_Y,x
    asl a
    asl a
    asl a
    asl a
    clc
    adc tmp0                ; Y
    ldy tmp3
    sta OAM_BUF+0,y
    sta OAM_BUF+4,y
    lda tmp4
    sta OAM_BUF+1,y
    clc
    adc #$02
    sta OAM_BUF+5,y
    lda #$00                ; SPR Pal 0
    sta OAM_BUF+2,y
    sta OAM_BUF+6,y
    lda SNAKE_X,x
    asl a
    asl a
    asl a
    asl a
    clc
    adc #(GRID_X0 * 8)
    sta OAM_BUF+3,y
    clc
    adc #$08
    sta OAM_BUF+7,y

    tya
    clc
    adc #56                 ; +7 OAM segment slots (mod 29 slots = 232 bytes)
    bcc :+
    clc
    adc #$18                ; wrap >= 256 back into OAM_BUF+24..248
:   sta tmp3
    rts

; ---------------------------------------------------------------------------
; Crash, Stage Clear, Game Over, Victory
; ---------------------------------------------------------------------------
TriggerCrash:
    lda #$05                ; crash SFX
    jsr PlaySfx
    lda #$00
    sta eaten_cnt
    sta vram_q_len
    lda #$01
    sta hud_dirty
    lda #META_FOOD_JAR
    sta food_kind
    lda #12
    sta crash_flash
    lda #40
    sta mode_tmr
    lda #MODE_CRASH
    sta game_mode
    rts

TickCrash:
    ; Show crash burst centered over 16x16 head_x, head_y (and keep Barba/Food visible!)
    jsr HideAllSprites
    jsr DrawSnakeAndFoodOam
    lda head_x
    asl a
    asl a
    asl a
    asl a
    clc
    adc #(GRID_X0 * 8 + 4)
    sta OAM_BUF+3
    lda head_y
    asl a
    asl a
    asl a
    asl a
    clc
    adc #(GRID_Y0 * 8 + 3)
    sta OAM_BUF
    lda frame_lo
    and #$04
    lsr a
    lsr a
    asl a
    clc
    adc #SPR_CRASH_0
    sta OAM_BUF+1
    lda #$02
    sta OAM_BUF+2

    dec mode_tmr
    bne @wait
    dec lives
    beq @to_gameover
    ; Respawn on current stage
    jsr ResetSnakeBody
    jsr DrawFullArena
    lda #MODE_PLAYING
    sta game_mode
    rts
@to_gameover:
    lda #MODE_GAME_OVER
    sta game_mode
    jsr DrawGameOverScreen
@wait:
    rts

TriggerStageClear:
    lda #$06                ; stage clear chime
    jsr PlaySfx
    ; Move head visually onto last food first
    jsr MoveHeadOnly
    lda stage_idx
    cmp #$03
    bcs @final_win
    lda #65
    sta mode_tmr
    lda #MODE_STAGE_CLEAR
    sta game_mode
    lda #<StrClear
    sta ptr0
    lda #>StrClear
    sta ptr0+1
    jsr QueueFooterText
    rts
@final_win:
    jmp EnterVictoryScreen

TickStageClear:
    dec mode_tmr
    bne @wait
    inc stage_idx
    jmp BeginStage
@wait:
    rts

DrawGameOverScreen:
    jsr WaitVblank
    jsr RenderOff
    jsr HideAllSprites
    ldx #4
    ldy #12
    lda #22
    sta tmp0
    lda #4
    sta tmp1
    jsr DrawBox

    ; Set box attributes (cols 4..27, rows 12..17 -> ac 1..6, ar 3..4) to Pal 0
    bit PPUSTATUS
    lda #$23
    sta PPUADDR
    lda #$D9                ; ar=3, ac=1 ($23C0 + $19)
    sta PPUADDR
    ldx #$19
    lda #$00
@go_attr_r3:
    sta ATTR_SHADOW,x
    sta PPUDATA
    inx
    cpx #$1F
    bne @go_attr_r3

    bit PPUSTATUS
    lda #$23
    sta PPUADDR
    lda #$E1                ; ar=4, ac=1 ($23C0 + $21)
    sta PPUADDR
    ldx #$21
@go_attr_r4:
    lda ATTR_SHADOW,x
    and #$F0                ; preserve rows 18..19, set rows 16..17 to Pal 0
    sta ATTR_SHADOW,x
    sta PPUDATA
    inx
    cpx #$27
    bne @go_attr_r4

    lda #<StrGameOver
    sta ptr0
    lda #>StrGameOver
    sta ptr0+1
    ldx #$21
    ldy #$CB                ; row 14 col 11
    jsr DrawTextAt

    lda #<StrRetry
    sta ptr0
    lda #>StrRetry
    sta ptr0+1
    ldx #$22
    ldy #$05                ; row 16 col 5 (cols 5..25)
    jsr DrawTextAt
    jsr RenderOn
    rts

TickGameOver:
    lda pad_edge
    and #(BTN_START | BTN_A)
    beq @wait
    lda pad_cur
    and #$30
    cmp #$30
    beq @wait
    jmp EnterTitleScreen
@wait:
    rts

EnterVictoryScreen:
    lda #MODE_VICTORY
    sta game_mode
    jsr TitleMusicStop
    lda #$00
    sta vram_q_len
    sta footer_dirty
    jsr WaitVblank
    jsr RenderOff
    jsr HideAllSprites
    jsr ClearNametable
    jsr LoadPalettes

    ldx #3
    ldy #6
    lda #24
    sta tmp0
    lda #10
    sta tmp1
    jsr DrawBox

    ; Barba emblem at row 8 col 15
    bit PPUSTATUS
    lda #$21
    sta PPUADDR
    lda #$0F
    sta PPUADDR
    lda #META_LOGO_BARBA
    sta PPUDATA
    lda #(META_LOGO_BARBA+1)
    sta PPUDATA
    lda #$21
    sta PPUADDR
    lda #$2F
    sta PPUADDR
    lda #(META_LOGO_BARBA+2)
    sta PPUDATA
    lda #(META_LOGO_BARBA+3)
    sta PPUDATA

    lda #<StrVictory1
    sta ptr0
    lda #>StrVictory1
    sta ptr0+1
    ldx #$21
    ldy #$69                ; row 11 col 9
    jsr DrawTextAt

    lda #<StrVictory2
    sta ptr0
    lda #>StrVictory2
    sta ptr0+1
    ldx #$21
    ldy #$A5                ; row 13 col 5
    jsr DrawTextAt

    lda portal_mode
    beq @stnd
    lda #<StrVictoryPort
    sta ptr0
    lda #>StrVictoryPort
    sta ptr0+1
    jmp @draw_sub
@stnd:
    lda #<StrVictoryStnd
    sta ptr0
    lda #>StrVictoryStnd
    sta ptr0+1
@draw_sub:
    ldx #$21
    ldy #$E5                ; row 15 col 5
    jsr DrawTextAt

    lda #$02
    sta chr_r1_cur
    ldx #$01
    stx MMC3_SEL
    sta MMC3_DATA
    jsr RenderOn
    jsr PlayRoar
    lda #130
    sta mode_tmr
    rts

TickVictory:
    lda portal_mode
    beq @standalone
    dec mode_tmr
    bne @wait
    jmp SNAKE_WIN_HOOK      ; sets reward & melts back to Zelda II!
@standalone:
    lda pad_edge
    and #(BTN_START | BTN_A)
    beq @wait
    jmp EnterTitleScreen
@wait:
    rts

; ---------------------------------------------------------------------------
; Audio: APU SFX & Sampled Barba Roar (DMC at $C000)
; ---------------------------------------------------------------------------
PlayRoar:
    lda #$0F
    sta APU_STAT
    lda #$0A                ; rate $0A (~22 kHz)
    sta DMC_FREQ
    lda #$40
    sta DMC_RAW
    lda #$00                ; $C000 + ($00 * 64) = $C000
    sta DMC_ADDR
ROAR_LEN_PATCH = * + 1
    lda #$88                ; overwritten by pack_snake.py with (len-1)>>4
    sta DMC_LEN
    lda #$1F
    sta APU_STAT
    lda #95
    sta roar_tmr
    rts

; A = sfx id (1=blip, 2=start, 3=eat, 4=bonus, 5=crash, 6=clear)
PlaySfx:
    sta sfx_id
    cmp #$01
    beq @s_blip
    cmp #$02
    beq @s_start
    cmp #$03
    beq @s_eat
    cmp #$04
    beq @s_bonus
    cmp #$05
    bne :+
    jmp @s_crash
:
    ; 6 = stage clear arpeggio
    lda #$0F
    sta APU_STAT
    lda #$9B
    sta SQ1_VOL
    lda #$00
    sta SQ1_SWEEP
    lda #$A0
    sta SQ1_LO
    lda #$01
    sta SQ1_HI
    lda #24
    sta sfx_tmr
    rts
@s_blip:
    lda #$0F
    sta APU_STAT
    lda #$96
    sta SQ1_VOL
    lda #$00
    sta SQ1_SWEEP
    lda #$70
    sta SQ1_LO
    lda #$01
    sta SQ1_HI
    lda #4
    sta sfx_tmr
    rts
@s_start:
    lda #$0F
    sta APU_STAT
    lda #$9A
    sta SQ1_VOL
    lda #$82
    sta SQ1_SWEEP
    lda #$90
    sta SQ1_LO
    lda #$01
    sta SQ1_HI
    lda #12
    sta sfx_tmr
    rts
@s_eat:
    lda #$0F
    sta APU_STAT
    lda #$9A
    sta SQ1_VOL
    lda #$8C                ; upward pitch sweep
    sta SQ1_SWEEP
    lda #$80
    sta SQ1_LO
    lda #$01
    sta SQ1_HI
    lda #8
    sta sfx_tmr
    rts
@s_bonus:
    lda #$0F
    sta APU_STAT
    lda #$9C
    sta SQ1_VOL
    lda #$8B
    sta SQ1_SWEEP
    lda #$50
    sta SQ1_LO
    lda #$01
    sta SQ1_HI
    lda #16
    sta sfx_tmr
    rts
@s_crash:
    lda #$0F
    sta APU_STAT
    lda #$9E
    sta NOISE_VOL
    lda #$0C
    sta NOISE_LO
    lda #$18
    sta NOISE_HI
    lda #20
    sta sfx_tmr
    rts

SoundTick:
    lda roar_tmr
    beq @chk_sfx
    dec roar_tmr
    bne @chk_sfx
    lda #$0F
    sta APU_STAT
@chk_sfx:
    lda sfx_tmr
    beq @chk_mus
    dec sfx_tmr
    bne @step_clear
    lda #$00
    sta SQ1_VOL
    sta SQ1_SWEEP
    sta NOISE_VOL
    beq @chk_mus
@step_clear:
    lda sfx_id
    cmp #$06
    bne @chk_mus
    lda sfx_tmr
    cmp #16
    bne :+
    lda #$78
    sta SQ1_LO
    lda #$01
    sta SQ1_HI
    bne @chk_mus
:   cmp #8
    bne @chk_mus
    lda #$55
    sta SQ1_LO
    lda #$01
    sta SQ1_HI
@chk_mus:
    lda mus_on
    beq @done
    jmp TitleMusicTick
@done:
    rts

TitleMusicInit:
    lda #$0F
    sta APU_STAT
    lda #$00
    sta SQ1_SWEEP
    sta SQ2_SWEEP
    sta mus_step
    sta mus_tick
    sta mus_sq1_vol
    sta mus_sq2_vol
    sta mus_nse_vol
    lda #$01
    sta mus_on
    rts

TitleMusicStop:
    lda #$00
    sta mus_on
    sta mus_step
    sta mus_tick
    sta mus_sq1_vol
    sta mus_sq2_vol
    sta mus_nse_vol
    sta SQ2_VOL
    sta TRI_CTRL
    sta NOISE_VOL
    lda sfx_tmr
    bne :+
    sta SQ1_VOL
:   rts

TitleMusicTick:
    lda mus_tick
    beq :+
    jmp @envelopes
:

    ; New 8th-note step (mus_step = 0..63)
    lda sfx_tmr
    bne @do_sq2
    ldx mus_step
    lda TitleSq1Notes,x
    beq @do_sq2
    cmp #N_RST
    bne @sq1_note
    lda #$00
    sta mus_sq1_vol
    sta SQ1_VOL
    beq @do_sq2
@sq1_note:
    tay
    lda #$00
    sta SQ1_SWEEP
    lda #$60                ; 96-frame Zelda II title envelope countdown ($5F>>2 = $17 -> $9C)
    sta mus_sq1_vol
    lda NotePerLo,y
    sta mus_sq1_lo
    sta SQ1_LO
    lda NotePerHi,y
    ora #$08
    sta SQ1_HI

@do_sq2:
    ldx mus_step
    lda TitleSq2Notes,x
    beq @do_tri
    cmp #N_RST
    bne @sq2_note
    lda #$00
    sta mus_sq2_vol
    sta SQ2_VOL
    beq @do_tri
@sq2_note:
    tay
    lda #$40                ; 64-frame Zelda II envelope countdown ($3F>>2 = $0F -> $97)
    sta mus_sq2_vol
    lda NotePerLo,y
    sta SQ2_LO
    lda NotePerHi,y
    ora #$08
    sta SQ2_HI

@do_tri:
    ldx mus_step
    lda TitleTriNotes,x
    beq @do_nse
    cmp #N_RST
    bne @tri_note
    lda #$00
    sta TRI_CTRL
    beq @do_nse
@tri_note:
    tay
    lda #$81
    sta TRI_CTRL
    lda NotePerLo,y
    sta TRI_LO
    lda NotePerHi,y
    ora #$08
    sta TRI_HI

@do_nse:
    lda sfx_tmr
    beq :+
    lda sfx_id
    cmp #$05
    beq @envelopes
:   lda mus_step
    and #$0F
    tax
    lda TitleNoisePat,x
    cmp #N_RST
    bne @nse_hit
    lda #$00
    sta mus_nse_vol
    sta NOISE_VOL
    beq @envelopes
@nse_hit:
    tay
    lda NoiseVolTbl,y
    sta mus_nse_vol
    ora #$30
    sta NOISE_VOL
    lda NoiseLoTbl,y
    sta NOISE_LO
    lda #$08
    sta NOISE_HI

@envelopes:
    lda sfx_tmr
    bne @env_sq2
    lda mus_sq1_vol
    beq @env_sq2
    dec mus_sq1_vol
    lda mus_sq1_vol
    lsr
    lsr
    tay
    lda Z2EnvTbl,y
    sta SQ1_VOL             ; 50% duty, halted length, Zelda II decay curve
    ; Zelda II L815A vibrato: +/-2 period units toggling every 8 frames
    lda mus_sq1_vol
    lsr
    lsr
    lsr
    bcs @vib_hi
    lda mus_sq1_lo
    sec
    sbc #$02
    jmp @vib_wr
@vib_hi:
    lda mus_sq1_lo
    clc
    adc #$02
@vib_wr:
    sta SQ1_LO

@env_sq2:
    lda mus_sq2_vol
    beq @env_tri
    dec mus_sq2_vol
    lda mus_sq2_vol
    lsr
    lsr
    tay
    lda Z2EnvTbl,y
    sta SQ2_VOL             ; 50% duty, halted length, Zelda II decay curve

@env_tri:
    lda mus_tick
    cmp #$06                ; cut off 3 frames before next step (Zelda II L8490 staccato)
    bne @env_nse
    lda mus_step
    clc
    adc #$01
    and #$3F
    tax
    lda TitleTriNotes,x
    beq @env_nse
    lda #$00
    sta TRI_CTRL

@env_nse:
    lda sfx_tmr
    beq :+
    lda sfx_id
    cmp #$05
    beq @step_clk
:   lda mus_nse_vol
    beq @step_clk
    sec
    sbc #$02
    bcs :+
    lda #$00
:   sta mus_nse_vol
    ora #$30
    sta NOISE_VOL

@step_clk:
    inc mus_tick
    lda mus_tick
    cmp #$09
    bcc @mus_ret
    lda #$00
    sta mus_tick
    lda mus_step
    clc
    adc #$01
    and #$3F
    sta mus_step
@mus_ret:
    rts

IrqHandler:
    pha
    sta MMC3_IRQD
    lda #$01
    sta MMC3_SEL
    lda chr_r1_cur
    sec
    sbc #12                 ; Title R1 (14..20) -> Gameplay R1 (2..8) for Hyrule demo
    sta MMC3_DATA
    pla
    rti

; 384-byte reserved slot for wavy enter/exit transitions patched by pack_snake.py
SNAKE_TRANS_SLOT:
    .res $0180, $FF

; ---------------------------------------------------------------------------
; Vectors ($FFFA-$FFFF)
; ---------------------------------------------------------------------------
.segment "VECTORS"
    .word SNAKE_NMI_HOOK    ; $FFFA NMI -> $7840 WRAM hook -> $E000 NmiBody
    .word ResetStandalone   ; $FFFC RESET
    .word IrqHandler        ; $FFFE IRQ
