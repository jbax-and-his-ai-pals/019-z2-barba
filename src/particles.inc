; Unified 8-slot ambient/FX particle pool (BANK10).
; Uses parallel 8-byte WRAM arrays defined in src/wram_layout.inc.

.export ParticleClear10, ParticleSpawn10, ParticleTick10, ParticleTickFrom6_10, LowMpFizzle10, Phase1FxTick10

.segment "BANK10"

; Clear all 8 particle slots.
ParticleClear10:
    lda #$00
    sta PTCL_ACTIVE
    sta FX_PREV_AIR
    sta FX_AIR_FRAMES
    sta FX_FALSE_NEAR
    sta FX_CLOUD_POOF
    sta FX_AMB_TMR
    ldx #PTCL_COUNT - 1
@loop:
    sta PTCL_KIND,x
    sta PTCL_TMR,x
    dex
    bmi :+
    jmp @loop
:
    lda $9F
    sta FX_PREV_DIR
    rts

; Spawn a particle in the first free slot (kind != 0).
; Inputs: A = kind (nonzero), Y = lifetime frames, $00 = x_lo, $01 = x_hi, $02 = y, $03 = vx (signed), $04 = vy (signed), $05 = attr_tile
ParticleSpawn10:
    pha
    ldx #PTCL_COUNT - 1
@find:
    lda PTCL_KIND,x
    beq @found
    dex
    bpl @find
    pla
    rts
@found:
    pla
    sta PTCL_KIND,x
    inc PTCL_ACTIVE
    tya
    sta PTCL_TMR,x
    lda $00
    sta PTCL_X_LO,x
    lda $01
    sta PTCL_X_HI,x
    lda $02
    sta PTCL_Y,x
    lda $03
    sta PTCL_VX,x
    lda $04
    sta PTCL_VY,x
    lda $05
    sta PTCL_ATTR_TILE,x
    rts

; Tick all active particles (16-bit X, 8-bit Y, lifetime countdown).
ParticleTick10:
    ldx #PTCL_COUNT - 1
@loop:
    lda PTCL_KIND,x
    bne :+
    jmp @next
:
    dec PTCL_TMR,x
    bne @move
    lda #$00
    sta PTCL_KIND,x
    dec PTCL_ACTIVE
    jmp @next
@move:
    ; Foot dust (kind == 2, tile == $7B): air-drag decel when tmr < 14
    lda PTCL_KIND,x
    cmp #$02
    bne @chk_wind_x
    lda PTCL_ATTR_TILE,x
    cmp #$7B
    bne @move_x
    lda PTCL_TMR,x
    cmp #14
    bcs @move_x
    lda PTCL_VX,x
    cmp #$02
    bne :+
    lda #$01
    sta PTCL_VX,x
    bne @move_x
:
    cmp #$FE
    bne @move_x
    lda #$FF
    sta PTCL_VX,x
    bne @move_x
@chk_wind_x:
    ; Wind motes (kind == 4): step 1 px every 8 frames (7.5 px/s, 2x cloud drift)
    cmp #$04
    bne @chk_lava_x
    lda PTCL_TMR,x
    and #$07
    bne @move_y
    beq @move_x
@chk_lava_x:
    ; Lava embers (kind == 6): wobble +/-1 px horizontally every 4 frames (like title lava)
    cmp #$06
    bne @move_x
    lda PTCL_TMR,x
    and #$03
    bne @move_y
    txa
    asl
    asl
    eor PTCL_TMR,x
    and #$04
    beq :+
    lda #$01
    .byte $2C
:   lda #$FF
    sta PTCL_VX,x
@move_x:
    ; X += (signed) VX
    lda PTCL_VX,x
    bpl @vx_pos
    clc
    adc PTCL_X_LO,x
    sta PTCL_X_LO,x
    bcs @move_y
    dec PTCL_X_HI,x
    jmp @move_y
@vx_pos:
    clc
    adc PTCL_X_LO,x
    sta PTCL_X_LO,x
    bcc @move_y
    inc PTCL_X_HI,x
@move_y:
    lda PTCL_VY,x
    beq @next
    bpl @add_y
    ; Foot dust rising: 1 px every 4 frames for a gentle upward billow
    lda PTCL_KIND,x
    cmp #$02
    bne @chk_lava_y
    lda PTCL_ATTR_TILE,x
    cmp #$7B
    bne @add_y_load
    lda PTCL_TMR,x
    and #$03
    bne @next
    beq @add_y_load
@chk_lava_y:
    ; Lava embers rising: 1 px every 2 frames (matches title screen)
    cmp #$06
    bne @add_y_load
    lda PTCL_TMR,x
    and #$01
    bne @next
@add_y_load:
    lda PTCL_VY,x
@add_y:
    clc
    adc PTCL_Y,x
    sta PTCL_Y,x
@next:
    dex
    bmi :+
    jmp @loop
:
    rts

ParticleTickFrom6_10:
    jsr ParticleTick10
    lda #$06
    jmp $FFCC

; Low-MP cast fizzle: spawn 2 small smoke/spark particles at Barba's mouth + dry cough SFX,
; then return to Bank 1.
LowMpFizzle10:
    lda #$08
    sta $EF                 ; dry cough SFX
    lda $4D                 ; Barba X lo
    clc
    adc #$08
    sta $00
    lda $3B                 ; Barba X page
    adc #$00
    sta $01
    lda $29                 ; Barba Y
    clc
    adc #$04
    sta $02
    lda #$01
    sta $03                 ; vx = +1
    lda #$FF
    sta $04                 ; vy = -1
    lda #$7B                ; lower-half crumbly bridge dust (A12=1)
    sta $05
    lda #$01
    ldy #18
    jsr ParticleSpawn10
    lda #$FF
    sta $03                 ; vx = -1
    lda #$01
    ldy #14
    jsr ParticleSpawn10
    lda #$01
    jmp $FFCC

; Main-frame Phase 1 FX dispatcher (called from BarbaUpdate via Phase1FxHop0).
; Covers: #2 jump landing dust, #3 bridge crumbs, #4 turn/walk/wind dust,
; #5 fireball cloud poof, #6 fireball water steam (wading steam parked), #7 lava embers, #8 false-wall shimmer, #10 pedestal aura.
Phase1FxTick10:
    lda $0736
    cmp #$0B
    bne @fx_ret_near
    lda $0524
    ora $0726
    beq :+
@fx_ret_near:
    jmp @fx_ret
:
    lda SD_ACTIVE
    beq @no_sd_tick
    lda #>(@sd_tick_ret - 1)
    pha
    lda #<(@sd_tick_ret - 1)
    pha
    lda #>(SdFrameTick13 - 1)
    pha
    lda #<(SdFrameTick13 - 1)
    pha
    lda #$0D
    jmp $FFCC
@sd_tick_ret:
@no_sd_tick:
    inc FX_AMB_TMR
.ifndef LINK_MODE
    jsr CloudPoofTick10
.endif
    lda SD_ACTIVE
    beq :+
    lda $0728
    bne @fx_ret_near        ; skip decorative particles during Superdungeon boss fights
:
.ifndef LINK_MODE
    lda EXTRA_LIVE
    bne @fx_ret_near
.endif
    lda $12
    and #$02
    bne @fx_ret_near
    lda $0707
    beq :+
    cmp #$03
    bcc :++
:
    lda $B6
    and $B7
    and $B8
    bne @fx_ret_near
:

.ifndef LINK_MODE
    ; --- #2 Jump landing dust (silent, symmetric left/right) ---
    lda $0479
    beq @land_check
    ldx FX_AIR_FRAMES
    inx
    beq :+
    stx FX_AIR_FRAMES
:
    sta FX_PREV_AIR
    jmp @after_land
@land_check:
    lda FX_PREV_AIR
    bne :+
    jmp @after_land
:
    lda #$00
    sta FX_PREV_AIR
    lda $0707
    cmp #$01
    beq @land_clear_near
    cmp #$02
    beq @land_clear_near
    lda $0752
    ora LAVA_CONTACT
    ora $0754
    ora $13
    bne @land_clear_near
    lda FX_AIR_FRAMES
    cmp #2
    bcs @do_land_dust
@land_clear_near:
    jmp @land_clear
@do_land_dust:
    ; Two symmetric inner puffs around Barba's center ($4D + 15.5)
    lda #$FF
    sta $04                 ; vy = -1 (gentle upward billow)
    lda #$7B                ; lower-half crumbly bridge dust (A12=1)
    sta $05
    lda $29
    clc
    adc #$0F
    sta $02
    lda $4D
    clc
    adc #$04
    sta $00
    lda $3B
    adc #$00
    sta $01
    lda #$FF
    sta $03                 ; vx = -1 (left inner puff)
    lda #$02
    ldy #22
    jsr ParticleSpawn10
    lda $4D
    clc
    adc #$14
    sta $00
    lda $3B
    adc #$00
    sta $01
    lda #$01
    sta $03                 ; vx = +1 (right inner puff)
    lda #$02
    ldy #22
    jsr ParticleSpawn10
@land_clear:
    lda #$00
    sta FX_AIR_FRAMES
@after_land:

    ; --- #4 Ground turn dust (skip in towns so villager scanlines never drop) ---
    lda $0707
    cmp #$01
    beq @turn_skip_near
    cmp #$02
    beq @turn_skip_near
    lda $0479
    ora $0752
    ora LAVA_CONTACT
    bne @turn_skip_near
    lda FX_PREV_DIR
    bne @turn_chk
    lda $9F
    sta FX_PREV_DIR
@turn_skip_near:
    jmp @skip_walk
@turn_chk:
    lda $9F
    cmp FX_PREV_DIR
    bne @do_turn
    jmp @walk_dust
@do_turn:
    sta FX_PREV_DIR
    lda #$FF
    sta $04                 ; vy = -1 (gentle upward billow)
    lda #$7B
    sta $05
    lda $29
    clc
    adc #$0F
    sta $02
    lda $9F
    cmp #$01
    bne @turn_kick_right
    ; Turning right ($9F == 1): kick 1 inner puff left from Barba's left side
    lda $4D
    clc
    adc #$04
    sta $00
    lda $3B
    adc #$00
    sta $01
    lda #$FF
    sta $03
    jmp @turn_spawn
@turn_kick_right:
    ; Turning left ($9F != 1): kick 1 inner puff right from Barba's right side
    lda $4D
    clc
    adc #$14
    sta $00
    lda $3B
    adc #$00
    sta $01
    lda #$01
    sta $03
@turn_spawn:
    lda #$02
    ldy #22
    jsr ParticleSpawn10
    jmp @skip_walk

@walk_dust:
    ; --- #4b Random trailing walk dust (~10% per 8-frame step) ---
    lda $0754               ; skip on elevators
    ora $13                 ; skip in Fairy / Wyrmling form
    bne @skip_walk
    lda $17                 ; skip while crouching
    beq @skip_walk
    lda $A7                 ; skip when blocked against left/right wall
    and #$03
    bne @skip_walk
    lda $12                 ; 8-frame cadence (~1 footstep, 7.5 Hz)
    and #$07
    bne @skip_walk
    lda PTCL_ACTIVE         ; yield when >= 4 particles are already active
    cmp #$04
    bcs @skip_walk
    lda $051A               ; Z2 72-bit LFSR PRNG (8 fresh bits every 8 frames)
    eor $051D
    cmp #26                 ; 26 / 256 = 10.16% chance per 8-frame step
    bcs @skip_walk
    lda $70                 ; Link/Barba signed horizontal velocity ($E8..$18)
    beq @skip_walk
    bmi @walk_left
    cmp #$08                ; require >= 0.5 px/frame rightward
    bcc @skip_walk
    ; Walking right: trail 1 puff left from Barba's back edge ($4D + $04)
    lda $4D
    clc
    adc #$04
    sta $00
    lda $3B
    adc #$00
    sta $01
    lda #$FF                ; vx = -1 (leftward)
    bne @walk_spawn
@walk_left:
    cmp #$F9                ; require <= -0.5 px/frame leftward ($E8..$F8)
    bcs @skip_walk
    ; Walking left: trail 1 puff right from Barba's back edge ($4D + $14)
    lda $4D
    clc
    adc #$14
    sta $00
    lda $3B
    adc #$00
    sta $01
    lda #$01                ; vx = +1 (rightward, auto H-flipped in OAM)
@walk_spawn:
    sta $03
    lda #$FF
    sta $04                 ; vy = -1 (gentle upward billow, 1 px / 4 frames)
    lda #$7B                ; lower-half crumbly bridge dust (A12=1)
    sta $05
    lda $29
    clc
    adc #$11                ; ground level, matching landing/turn bottom puffs
    sta $02
    lda $051C
    and #$03
    clc
    adc #16                 ; 16..19 frames (~0.27-0.32 s)
    tay
    lda #$02                ; kind = 2 (foot dust, Pal 1, silent)
    jsr ParticleSpawn10
@skip_walk:

    ; --- #6 Fireball hitting water/swamp ---
    lda OW_HAS_WATER
    ora $0752
    beq @skip_fb_water
    lda $87
    beq @skip_fb_water
    lda $8D
    cmp #$B8
    bcc @skip_fb_water
    lda $93
    sta $00
    lda $99
    sta $01
    lda #$B6
    sta $02
    lda #$00
    sta $03
    lda #$FF
    sta $04
    lda #$7B
    sta $05
    lda #$05
    ldy #14
    jsr ParticleSpawn10
@skip_fb_water:
.endif

    ; --- #3 Palace bridge falling dust (every 4th frame) ---
    lda $0707
    cmp #$03
    bcc @skip_bridge
    lda $12
    and #$03
    bne @skip_bridge
    ldx #$04
@br_loop:
    lda $041A,x
    bpl @br_next
    stx FX_TMP0
    lda $0424,x
    clc
    adc #$08
    sta $00
    lda $041F,x
    adc #$00
    sta $01
    lda $0429,x
    clc
    adc #$0E
    sta $02
    lda #$00
    sta $03
    lda #$01
    sta $04
    lda #$7B
    sta $05
    lda #$03
    ldy #16
    jsr ParticleSpawn10
    ldx FX_TMP0
@br_next:
    dex
    bpl @br_loop
@skip_bridge:

    ; --- #4 Air wind motes (every 128 frames; outdoor cloud rooms or OW encounters) ---
    lda $0707
    beq @wind_ow
    cmp #$03
    bcc @skip_wind_near     ; skip towns ($0707 = 1/2)
    lda IS_CLOUD_ROOM
    beq @wind_ok            ; 0 = outdoor palace cloud room
    bne @skip_wind_near
@wind_ow:
    lda OW_PARALLAX_LINE
    bne @wind_ok
@skip_wind_near:
    jmp @skip_wind          ; skip North Palace / caves without sky clouds
@wind_ok:
    lda $12
    and #$7F
    bne @skip_wind
    lda PTCL_ACTIVE
    cmp #$03
    bcs @skip_wind
    ; Select tile by active CHR bank (guard against unpatched banks)
    lda $0707
    beq @wind_enc_tile
    lda #$C7                ; 1x1 wind mote in bank 228 (PALACE_CLOUDS)
    bne @wind_have_tile
@wind_enc_tile:
    lda $076E
    and #$FE
    cmp #$02
    bne :+
    lda #$E5                ; 1x1 wind mote in CHR 02 ($E4/$E5, West Hyrule / DM)
    bne @wind_have_tile
:
    cmp #$04
    bne @skip_wind
    lda #$63                ; 1x1 wind mote in CHR 04 ($62/$63, East Hyrule / Maze)
@wind_have_tile:
    sta $05
    ; Match AdvanceCloudDrift6 direction: East Hyrule ($0706=2) or Palace 4 ($0706=1, $0707!=0) drift right
    lda $0706
    cmp #$02
    beq @wind_right
    cmp #$01
    bne @wind_left
    lda $0707
    bne @wind_right
@wind_left:
    lda #$FF                ; vx = -1
    .byte $2C
@wind_right:
    lda #$01                ; vx = +1
    sta $03
    lda #$00
    sta $04                 ; vy = 0
    ; Random screen X across viewport ($08..$EF) -> 16-bit world X
    lda $051A               ; Z2 72-bit LFSR PRNG byte 0
    eor $12
    cmp #$08
    bcs :+
    ora #$18
:
    cmp #$F0
    bcc :+
    and #$DF
:
    clc
    adc $072C
    sta $00
    lda $072A
    adc #$00
    sta $01
    ; Random Y strictly below HUD (scanline 31) and above grass ($24..$93)
    lda $051E               ; uncorrelated PRNG byte
    and #$7F
    cmp #$70
    bcc :+
    sbc #$20                ; fold 112..127 -> 80..95 (C=1 here)
:
    clc
    adc #$24                ; $24..$93 (visible pixel Y = 39..150)
    sta $02
    ; Calm breezy lifetime: 80..111 frames (~1.3-1.85s, 10..14 px glide)
    lda $051C
    and #$1F
    clc
    adc #80
    tay
    lda #$04                ; kind = 4 (wind wisp, Pal 3)
    jsr ParticleSpawn10
@skip_wind:

    ; --- #7 Lava ambience specks (every 16 frames, title-screen style) ---
    lda $0707
    cmp #$03
    bcc @lava_skip_near
    lda $12
    and #$0F
    bne @lava_skip_near
    lda PTCL_ACTIVE
    cmp #$05
    bcc :+
@lava_skip_near:
    jmp @skip_lava_fx
:
    ; Random screen X across viewport ($08..$EF) -> 16-bit world X ($00/$01)
    lda $051A
    eor $12
    cmp #$08
    bcs :+
    ora #$18
:
    cmp #$F0
    bcc :+
    and #$DF
:
    clc
    adc $072C
    sta $00
    lda $072A
    adc #$00
    sta $01
    jsr LavaSurfaceYAtX10
    bcc @skip_lava_fx
    ; Tile $AB draws pixels at PTCL_X + 3..4, and +/-1 px wobble gives an envelope
    ; of [PTCL_X + 2 .. PTCL_X + 5]. When x_in_col >= 11, PTCL_X + 5 crosses into
    ; col+1, so require col+1 to be open lava at the same surface row too.
    pha
    lda $00
    and #$0F
    cmp #$0B
    bcc @lava_col_ok
    lda $00
    sta FX_TMP0
    lda $01
    sta FX_TMP1
    lda $00
    clc
    adc #$05
    sta $00
    bcc :+
    inc $01
:
    jsr LavaSurfaceYAtX10
    bcc @lava_right_bad
    sta $02
    lda FX_TMP0
    sta $00
    lda FX_TMP1
    sta $01
    pla
    cmp $02
    bne @skip_lava_fx
    beq @spawn_lava_fx
@lava_right_bad:
    pla
    jmp @skip_lava_fx
@lava_col_ok:
    pla
@spawn_lava_fx:
    sta $02
    lda $051D
    and #$01
    clc
    adc $02                 ; 0..1 px spawn Y jitter (like title $8C/$8D)
    sta $02
    lda #$00
    sta $03
    lda #$FF
    sta $04
    lda #$AB                ; $AA/$AB 2-px lava ambience ember (unused R4 pair in all SV banks)
    sta $05
    lda $051C
    and #$07
    clc
    adc #14                 ; 14..21 frames -> rises 7..10 px (like title 5..12 px)
    tay
    lda #$06
    jsr ParticleSpawn10
@skip_lava_fx:

    ; --- #8 False-wall & fake-floor proximity detector (every 8 frames, phase $00) ---
    lda $0707
    cmp #$03
    bcc @shm_ret_near
    lda $12
    and #$07
    beq :+
@shm_ret_near:
    jmp @skip_shimmer
:
    lda #$47                ; Palaces 1-6 pass-through false bricks
    ldx $0707
    cpx #$05
    bne :+
    lda #$49                ; Great Palace pass-through false bricks
:
    sta FX_TMP1
    ; Compute barbaCol (0..63) = (($3B << 8 | $4D) + 12) >> 4
    lda $4D
    clc
    adc #$0C
    sta $02
    lda $3B
    adc #$00
    lsr
    ror $02
    lsr
    ror $02
    lsr
    ror $02
    lsr
    ror $02
    lda $02                 ; barbaCol (0..63)
    sec
    sbc #$04
    bcs :+
    lda #$00
:
    sta FX_TMP0             ; colMin
    lda $02
    clc
    adc #$04
    cmp #64
    bcc :+
    lda #63
:
    sta $03                 ; colMax
    ; Compute barbaRow (0..12) = ($29 - $20) >> 4, clamped
    lda $29
    sec
    sbc #$20
    bcs :+
    lda #$00
:
    lsr
    lsr
    lsr
    lsr
    cmp #13
    bcc :+
    lda #12
:
    sta $04                 ; barbaRow
    sec
    sbc #$04
    bcs :+
    lda #$00
:
    asl
    asl
    asl
    asl
    sta $05                 ; rowMin * 16
    lda $04
    clc
    adc #$04
    cmp #13
    bcc :+
    lda #12
:
    asl
    asl
    asl
    asl
    sta $04                 ; rowMax * 16
    ldx FX_TMP0             ; col = colMin .. colMax
@shm_col_loop:
    txa
    lsr
    lsr
    lsr
    lsr
    tay                     ; page = col >> 4 (0..3)
    txa
    and #$0F
    clc
    adc ShmPageLo10,y
    sta $00
    lda ShmPageHi10,y
    adc #$00
    sta $01
    ldy $05                 ; row * 16 = rowMin * 16 .. rowMax * 16
@shm_row_loop:
    lda ($00),y
    cmp FX_TMP1
    beq @shm_near_yes
    cpy $04
    bcs @shm_next_col
    tya
    clc
    adc #$10
    tay
    bcc @shm_row_loop
@shm_next_col:
    cpx $03
    bcs @shm_near_no
    inx
    bne @shm_col_loop
@shm_near_no:
    lda #$00
    .byte $2C
@shm_near_yes:
    lda #$01
    sta FX_FALSE_NEAR
@skip_shimmer:

    ; --- #10 Treasure-pedestal aura (every 16 frames, phase $0C) ---
    lda $0707
    cmp #$03
    bcc @fx_ret
    lda $12
    and #$0F
    cmp #$0C
    bne @fx_ret
    ldx #$05
@ped_loop:
    lda $B6,x
    cmp #$01
    bne @ped_next
    lda $A1,x
    cmp #$03                ; key item / treasure pickup slot
    bne @ped_next
    lda $4E,x
    clc
    adc #$04
    sta $00
    lda $3C,x
    adc #$00
    sta $01
    lda $2A,x
    clc
    adc #$08
    sta $02
    lda #$00
    sta $03
    lda #$FF
    sta $04
    lda #$7B
    sta $05
    lda #$08
    ldy #16
    jsr ParticleSpawn10
    jmp @fx_ret
@ped_next:
    dex
    bpl @ped_loop

@fx_ret:
    lda #$00
    jmp $FFCC

.ifndef LINK_MODE
; --- #5 Fireball cloud poof ---
; Checks all 5 player fireball slots (native $8D/$8E + backed EXTRA_BASE) against
; the 4 parallax clouds in outdoor towns ($0707=1,2), outdoor palaces ($0707>=3,
; IS_CLOUD_ROOM==0), and overworld encounters ($0707==0, OW_PARALLAX_LINE!=0).
CloudPoofTick10:
    lda $0707
    beq @cp_enc_chk
    lda IS_CLOUD_ROOM
    bne @cp_ret_fast
    beq @cp_mode_ok
@cp_enc_chk:
    lda OW_PARALLAX_LINE
    bne @cp_mode_ok
@cp_ret_fast:
    rts
@cp_mode_ok:
    lda FX_CLOUD_POOF
    and #$F0
    beq @cp_check_fb
    lda FX_AMB_TMR
    and #$03
    bne @cp_check_fb
    ; Finish destabilizing clouds (bits 4..7 -> bits 0..3)
    lda $06
    pha
    lda $07
    pha
    lda $08
    pha
    lda $09
    pha
    jsr @cp_calc_skyscroll
    ldy #$00
@cp_fin_loop:
    lda CloudPoofBit10+4,y
    and FX_CLOUD_POOF
    beq @cp_fin_next
    lda $0707
    bne @cp_fin_pop
    lda $0301
    bne @cp_fin_next
    lda $0362
    cmp #$20
    bcs @cp_fin_next
    jsr @cp_erase_bg_cloud
@cp_fin_pop:
    lda CloudPoofBit10+4,y
    eor #$FF
    and FX_CLOUD_POOF
    ora CloudPoofBit10,y
    sta FX_CLOUD_POOF
    jsr @cp_cloud_world_xy
    jsr @cp_spawn_poof4
@cp_fin_next:
    iny
    cpy #$04
    bcc @cp_fin_loop
    pla
    sta $09
    pla
    sta $08
    pla
    sta $07
    pla
    sta $06
@cp_check_fb:
    lda $8D
    ora $8E
    ora EXTRA_LIVE
    beq @cp_ret_fast
    lda FX_CLOUD_POOF
    and #$0F
    cmp #$0F
    beq @cp_ret_fast
    lda $06
    pha
    lda $07
    pha
    lda $08
    pha
    lda $09
    pha
    jsr @cp_calc_skyscroll

    lda #$00
    sta $09                 ; fireball slot index 0..4
@cp_fb_loop:
    ldx $09
    cpx #$02
    bcs @cp_extra_fb
    lda $8D,x
    beq @cp_fb_next_near
    bmi @cp_fb_next_near
    lda $36,x               ; fb_Y
    sta FX_TMP1
    lda $5A,x               ; fb_Xlo
    sta $00
    lda $48,x               ; fb_Xhi
    sta $01
    jmp @cp_fb_have
@cp_fb_next_near:
    jmp @cp_fb_next
@cp_extra_fb:
    lda @cp_extra_off - 2,x
    tay
    lda EXTRA_BASE,y
    beq @cp_fb_next_near
    bmi @cp_fb_next_near
    lda EXTRA_BASE + 1,y
    sta FX_TMP1
    lda EXTRA_BASE + 2,y
    sta $00
    lda EXTRA_BASE + 3,y
    sta $01
@cp_fb_have:
    lda $0707
    beq :+
    lda #$6C                ; sprite clouds sit at Y = 39..89
    .byte $2C
:
    lda #$48                ; encounter BG clouds sit at Y = 32..48
    cmp FX_TMP1
    bcc @cp_fb_next_near
    beq @cp_fb_next_near
    lda $00
    sec
    sbc $072C
    sta $08                 ; fb_scrX
    lda $01
    sbc $072A
    bne @cp_fb_next_near

    ldy #$00                ; cloud index 0..3
@cp_cloud_loop:
    lda CloudPoofBit10,y
    ora CloudPoofBit10+4,y
    and FX_CLOUD_POOF
    bne @cp_cloud_next_near
    jsr @cp_get_cloud_y
    sta FX_TMP0             ; cloud_Y
    lda FX_TMP1             ; fb_Y
    sec
    sbc FX_TMP0
    clc
    adc #$0A
    cmp #$1A
    bcc @cp_x_chk
@cp_cloud_next_near:
    jmp @cp_cloud_next
@cp_x_chk:
    lda $0707
    beq @cp_enc_x
    lda @cp_spr_xlo,y
    sec
    sbc $06
    sta $02
    lda @cp_spr_xhi,y
    sbc $07
    jmp @cp_got_scrx
@cp_enc_x:
    lda @cp_enc_xlo,y
    sec
    sbc $06
    sta $02
    lda @cp_enc_xhi,y
    sbc $07
@cp_got_scrx:
    and #$01
    sta $03                 ; cloud_scrX_hi
    lda $08                 ; fb_scrX
    clc
    adc #$07
    sta $04
    lda #$00
    adc #$00
    sta $05
    lda $04
    sec
    sbc $02
    sta $04
    lda $05
    sbc $03
    and #$01
    bne @cp_cloud_next_near
    lda $0707
    beq :+
    lda #$1F                ; 24px sprite cloud + 7px fireball margin
    .byte $2C
:
    lda #$27                ; 32px encounter BG cloud + 7px fireball margin
    cmp $04
    bcc @cp_cloud_next_near
    beq @cp_cloud_next_near

    ; Hit unpopped, non-destabilizing cloud Y!
    lda FX_CLOUD_POOF
    and #$F0
    bne :+
    lda FX_AMB_TMR
    and #$FC
    ora #$01
    sta FX_AMB_TMR
:
    lda CloudPoofBit10+4,y
    ora FX_CLOUD_POOF
    sta FX_CLOUD_POOF
    jsr @cp_cloud_world_xy_from_scr
    jsr @cp_spawn_destab2
    jmp @cp_fb_next

@cp_cloud_next:
    iny
    cpy #$04
    bcs :+
    jmp @cp_cloud_loop
:
@cp_fb_next:
    inc $09
    lda $09
    cmp #$05
    bcs :+
    jmp @cp_fb_loop
:

    pla
    sta $09
    pla
    sta $08
    pla
    sta $07
    pla
    sta $06
    rts

; Erase encounter BG cloud Y (0..3) from $6000-$633F and queue two 4-tile $F5 rows to PPU buffer 1.
; Preserves Y, $00, $01, $06..$09.
@cp_erase_bg_cloud:
    tya
    pha
    lda @cp_enc_map_off,y
    cmp #$0A
    bcc :+
    ldx OW_PARALLAX_LINE
    cpx #63
    bcc :+
    clc
    adc #$10
:
    tax                     ; X = metatile offset within page
    lda #$40
    cpy #$02
    bcs @cp_erase_odd
    sta $6000,x
    sta $6001,x
    sta $61A0,x
    sta $61A1,x
    lda #$20
    bne @cp_ppu_hi
@cp_erase_odd:
    sta $60D0,x
    sta $60D1,x
    sta $6270,x
    sta $6271,x
    lda #$24
@cp_ppu_hi:
    sta $04                 ; PPU nametable hi ($20 or $24)
    txa
    and #$0F
    asl
    sta $02
    txa
    and #$F0
    cmp #$10
    beq :+
    lda #$80
    .byte $2C
:
    lda #$C0
    ora $02
    sta $05                 ; PPU nametable lo (top row of metatile)
    ldx $0362
    lda $04
    sta $0363,x
    sta $036A,x
    lda $05
    sta $0364,x
    clc
    adc #$20
    sta $036B,x
    lda #$04
    sta $0365,x
    sta $036C,x
    lda #$F5
    sta $0366,x
    sta $0367,x
    sta $0368,x
    sta $0369,x
    sta $036D,x
    sta $036E,x
    sta $036F,x
    sta $0370,x
    lda #$FF
    sta $0371,x
    txa
    clc
    adc #$0E
    sta $0362
    lda $0301
    bne :+
    lda #$01
    sta $0725
:
    pla
    tay
    rts

; Compute skyScroll = ((($072A << 8) | $072C) >> 1) + ((CLOUD_DRIFT_NT << 8) | CLOUD_DRIFT_X) mod 512 into $06/$07.
@cp_calc_skyscroll:
    lda $072A
    lsr
    sta $07
    lda $072C
    ror
    clc
    adc CLOUD_DRIFT_X
    sta $06
    lda $07
    adc CLOUD_DRIFT_NT
    and #$01
    sta $07
    rts

; Return cloud Y for index Y in A. Preserves X, Y.
@cp_get_cloud_y:
    lda $0707
    beq @cp_gy_enc
    lda @cp_spr_y,y
    rts
@cp_gy_enc:
    lda #$20
    cpy #$01
    beq @cp_gy_enc1
    cpy #$03
    bne @cp_gy_ret
@cp_gy_enc1:
    lda OW_PARALLAX_LINE
    cmp #63
    bcc @cp_gy_ret
    lda #$30
@cp_gy_ret:
    rts

; Compute cloud Y (FX_TMP0) and cloud_worldX ($00/$01) for cloud index Y using $06/$07 skyScroll.
@cp_cloud_world_xy:
    jsr @cp_get_cloud_y
    sta FX_TMP0
    lda $0707
    beq @cp_cwx_enc
    lda @cp_spr_xlo,y
    sec
    sbc $06
    sta $02
    lda @cp_spr_xhi,y
    sbc $07
    jmp @cp_cwx_got
@cp_cwx_enc:
    lda @cp_enc_xlo,y
    sec
    sbc $06
    sta $02
    lda @cp_enc_xhi,y
    sbc $07
@cp_cwx_got:
    and #$01
    sta $03
@cp_cloud_world_xy_from_scr:
    lda $02
    clc
    adc $072C
    sta $00
    lda $03
    beq :+
    lda #$FF                ; sign-extend 9th screen-X bit
:
    adc $072A
    sta $01
    rts

; Set $05 = dust tile ($7B or $B5), $03/$04 = 0, and FX_TMP1 = base Y offset.
@cp_prep_dust:
    lda #$00
    sta $03
    sta $04
    lda #$7B
    ldx $0707
    beq @cp_pd_7b
    cpx #$03
    bcs @cp_pd_7b
    lda #$B5
    sta $05
    lda #$00
    sta FX_TMP1
    rts
@cp_pd_7b:
    sta $05
    lda #$F6                ; -10px so bottom-4-row $7B aligns with cloud top
    sta FX_TMP1
    rts

; Spawn 2 initial stationary white dust flecks during destabilize. Preserves Y, $06..$09.
@cp_spawn_destab2:
    tya
    pha
    jsr @cp_prep_dust
    lda $00
    clc
    adc #$04
    sta $00
    bcc :+
    inc $01
:
    lda FX_TMP0
    clc
    adc FX_TMP1
    sta $02
    lda #$07
    ldy #$08
    jsr ParticleSpawn10
    lda $00
    clc
    adc #$0C
    sta $00
    bcc :+
    inc $01
:
    lda $02
    clc
    adc #$08
    sta $02
    lda #$07
    ldy #$08
    jsr ParticleSpawn10
    pla
    tay
    rts

; Spawn 4 evenly-distributed stationary white dust particles across the cloud footprint.
; Preserves Y, $06..$09.
@cp_spawn_poof4:
    tya
    pha
    jsr @cp_prep_dust
    ; #1: (cloud_X + 2, Y_mid = base + 4), life 14
    lda $00
    clc
    adc #$02
    sta $00
    bcc :+
    inc $01
:
    lda FX_TMP0
    clc
    adc FX_TMP1
    clc
    adc #$04
    sta $02
    lda #$07
    ldy #14
    jsr ParticleSpawn10
    ; #2: (cloud_X + 10, Y_top = base + 0), life 16
    lda $00
    clc
    adc #$08
    sta $00
    bcc :+
    inc $01
:
    lda $02
    sec
    sbc #$04
    sta $02
    lda #$07
    ldy #16
    jsr ParticleSpawn10
    ; #3: (cloud_X + 14, Y_bot = base + 8), life 10
    lda $00
    clc
    adc #$04
    sta $00
    bcc :+
    inc $01
:
    lda $02
    clc
    adc #$08
    sta $02
    lda #$07
    ldy #10
    jsr ParticleSpawn10
    ; #4: (cloud_X + 20, Y_mid = base + 4), life 12
    lda $00
    clc
    adc #$06
    sta $00
    bcc :+
    inc $01
:
    lda $02
    sec
    sbc #$04
    sta $02
    lda #$07
    ldy #12
    jsr ParticleSpawn10
    pla
    tay
    rts

@cp_extra_off:
    .byte $00, $10, $20
@cp_spr_y:
    .byte 56, 39, 89, 72
@cp_spr_xlo:
    .byte 24, 128, 224, 80
@cp_spr_xhi:
    .byte 0, 0, 0, 1
@cp_enc_xlo:
    .byte $20, $B0, $30, $A0
@cp_enc_xhi:
    .byte 0, 0, 1, 1
@cp_enc_map_off:
    .byte $02, $0B, $03, $0A
.endif ; !LINK_MODE
; Return C=1 and A=base spawn Y ($BC/$CC/$DC) if world X ($00/$01) is open palace lava.
; Clobbers A, X, Y, $02-$04.
LavaSurfaceYAtX10:
    lda $01
    cmp #$04
    bcs @miss
    tay                     ; page = 0..3
    lda $00
    lsr
    lsr
    lsr
    lsr                     ; col = 0..15
    clc
    adc ShmPageLo10,y
    sta $02
    lda ShmPageHi10,y
    adc #$00
    sta $03
    lda #$83                ; Palaces 1-6 & Great Palace lava surface metatile
    sta $04
    ldy #$B0                ; row 11 (Y = $D0..$DF): W3/W4 palace lava surface
    ldx $0707
    cpx #$05
    bne :+
    ldy #$A0                ; row 10 (Y = $C0..$CF): Great Palace lava surface
:
    lda ($02),y
    cmp $04
    bne @chk_row12
    cpy #$A0
    beq @w5_y
    ldy #$A0                ; row 10: skip if solid block/pedestal covers the surface
    lda ($02),y
    bmi @miss
    lda #$CC                ; row 3 pixel aligns with row 11 lava surface ($D0)
    sec
    rts
@w5_y:
    ldy #$90                ; row 9: skip if solid block/pedestal covers W5 surface
    lda ($02),y
    bmi @miss
    lda #$BC                ; row 3 pixel aligns with row 10 lava surface ($C0)
    sec
    rts
@chk_row12:
    cmp #$40                ; row 11 must be open air if lava surface is at row 12
    bne @miss
    ldy #$C0                ; row 12 (Y = $E0..$EF)
    lda ($02),y
    cmp $04
    bne @miss
    lda #$DC                ; row 3 pixel aligns with row 12 lava surface ($E0)
    sec
    rts
@miss:
    clc
    rts

CloudPoofBit10:
    .byte $01, $02, $04, $08, $10, $20, $40, $80
ShmPageLo10:
    .byte $00, $D0, $A0, $70
ShmPageHi10:
    .byte $60, $60, $61, $62
