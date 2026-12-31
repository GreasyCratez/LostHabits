# Lost Habits for MPC

![Lost Habits](docs/screenshots/lost-habits.png)

An echo with a memory that forgets, as an insert effect for standalone MPCs. It is a GreasyCratez merge: Old Habits'
idea of an echo that remembers, The Lost Hertz's spectral loss engine eating that memory, Minicosm's hall at the end,
and an XY pad for playing it by hand.

* **The memory:** Lost Habits records everything that goes through it, about three minutes (2^23 frames, roughly 174 s
  at 48 kHz). Three read heads play it back.
* **The habits:** each head plays a **slice**, then decides what to do next. It may **Skip** somewhere else in the
  memory, play the next slice backwards (**Reverse**), play the same slice again (**Stick**: stutters, and ratchets
  that halve each time), or change speed (**Warp**: half, double, a fifth down or up).
* **Loss:** The Lost Hertz's engine sits in the feedback loop and goes deeper the older the memory being read. Every
  repeat loses a little more, and the oldest memories sound like worn postcards.
* **Modes:** **Echo** gives fixed taps at TIME x1, x2 and x3; left alone it is a plain, clean delay line. **Wander**
  lets the heads drift up to REACH into the past. **Scatter** plays short slices from anywhere in the memory.
* **XY pad** with three modes. **Drift**: X sends the heads further back, Y adds chaos. **Scrub**: X sets where head 1
  reads, Y sets its speed from 2x backwards to 2x forwards; the centre is a frozen loop. **Tangle**: X sets slice
  size, Y sets the direction of every slice. **Orbit** circles the point on its own; **Depth** sets how hard the pad
  pushes.
* **Hold** stops recording, so everything plays from what is already in the memory. **Sync** snaps Time and Slice to
  note values at the MPC's tempo. **Engage** is the footswitch: when it is off, the input passes through bit for bit
  and the memory keeps listening.
* **BENT page:** circuit bends on the board, which do nothing while Bend is down.
  * **Bit Rot:** bits flip in the memory and the crackle stays.
  * **Addr Jump:** slices land a power-of-two block away; turned high, it buzzes.
  * **Wow:** the heads' speed wanders.
  * **Ghost:** new memories do not fully erase old ones.
  * **Starve:** the echoes sag with their own level and drop out.
  * **Cross:** heads land on each other and left/right swap.
  * **RAM:** 16, 12 or 8 bit memory.
  * **Bend:** down is the stock pedal, bit for bit.
* **Twisted (new in 0.2.0):** the other side of the pedal, where the growth has taken over. Eight knobs that work on
  the **wet only**, and a footswitch; with Twisted off the pedal is the 0.1.0 pedal, bit for bit.
  * **The Return** is a filter on the reverb's return, so it shapes the hall and leaves the echoes alone:
    **Lo Cut** (20 Hz to 2 kHz), **Hi Cut** (400 Hz to 20 kHz), **Reso** (both corners ring, from flat to a whistle)
    and **Sway** (two slow, unrelated drifts lean the corners toward each other and back: wind in the hall).
  * **Codec:** a second lossy-codec stage on the wet at full depth, which LOSS never reaches (see "Why Codec" below).
    One knob: starved and watery, then packets that repeat (from 45 %), then packets that drop out (from 75 %).
  * **Crush:** one knob lowers the sample rate (48 kHz down to about 2 kHz, held samples, no smoothing) and the bit
    depth (16 down to 4) together.
  * **Sharp:** the modern, texturally sharp edge. Three things at once, in fixed proportions: the top of the wet is
    lifted, every attack is pushed forward, and a rectified octave-up layer is added on top (a hard, glassy fizz).
    Past half way a set of four tuned resonators begins to ring in the wet.
  * **Glass:** the note those resonators ring at (C4 to C8; its fifth rings quietly with it). Tune it to the song.
  * **Twisted:** the footswitch. The knobs' defaults are a patch of their own, so stepping on it does something.

![TWISTED](docs/skin-preview/Lost%20Habits%20-%20TWISTED%20(clean).png)

0.3.0 is a new skin; sound, parameters and Q-Links are unchanged. It is tested on an MPC Key 61 (MPC OS 3.11), 2026-12-22. 0.3.1 changes only what a preset pick does to the MPC (same sound and skin); tested on an MPC Key 61 (MPC OS 3.11.0.12), 2026-12-28.

## Install

Needs MPC OS 3.10.1 or later. On the MPC:

1. Go to **Menu > Preferences > Enhancements**.
2. Tick **Enable Enhancements** and **External Plugin Support**, and accept the warning.
3. Restart the MPC.

Unzip `lost-habits-<version>-mpc.zip` from `dist/`. Copy the folder `GreasyCratez - VST - Lost Habits` into a folder
named `VST2 Plugins` at the root of an MPC drive (a USB stick, an SD card or the internal drive), then restart the MPC.
The same folder works on every model, 32-bit and 64-bit.

To use it, add an insert effect on an audio, drum or plugin track: **External VST Plugins > GreasyCratez > Lost
Habits**. To remove it, delete the folder.

**MPC Sample:** Lost Habits also runs as Knob FX. This needs firmware v1.4.0 or later, with **MIDI Config > Dev
Enhancements (Beta) > Custom Plug-In Support** turned on. Install it through the microSD card in SD Card Access mode.
The knobs are:

* Time, Repeats, Mix.
* With Shift: Skip, Reverse, Loss.

The memory holds about 32 MB of samples. That is fine on every MPC, but it is the largest buffer of any GreasyCratez
plugin.

## The screen

LOST, XY and TWISTED are laid out in vertical columns of four, read top to bottom like the MPC's column of Q-Link
knobs. Since 0.2.0 the pink page is in columns too (0.1.0 had rows).

**The look (0.3.0): yin and yang.** The two sides are the same unit in two states, drawn in 3D as a full-size pedal with a
panel beside it on a wooden desk. The pink side is a rose enamel box with cream knobs, painted cherry blossom, chrome toggles
and round chrome footswitches; its panel shows how many heads run and what the MODE does. The Twisted side is that pedal
long after: the enamel flaked down to rust, dark vines with lit buds, hazard tape, and a green terminal that lists what the
knobs do and the signal path. Every control has its name and value beside it. A yin-yang badge marks both sides, and it is
the puck of the XY pad, where the two sides meet. Layout, Q-Link map, parameters and sound are the same as 0.2.4.

| Tab | What | Q-Links |
|---|---|---|
| LOST | The pink side: the rose enamel pedal on a wooden desk, with the ivory hidden panel to its right. Cherry-blossom branches are printed on the face. On the face: two knob columns, the MODE lever (ECHO / WANDER / SCATTER, tap a legend), HOLD and ENGAGE footswitches with LEDs. On the hidden panel: two more columns and a screen that maps the memory. | Column 1: Time, Repeats, Reach, Mix. Column 2: Skip, Reverse, Stick, Loss. Column 3: Slice, Warp, Space, Tone. Column 4: Level, Heads, Spread, Sync |
| XY | The pad on the left (rose in the calm corner, cold light in the far one, a yin-yang puck); its axis captions change with the XY mode. On the right: the X, Y, Orbit and Depth column, the XY mode and memory mode legends, HOLD and ENGAGE. | One column: X, Y, Orbit, Depth |
| TWISTED | The dark side: the same enclosure rusted and flaking, grown over. Two knob columns (cyan for The Return, magenta for The Growth), the TWISTED and ENGAGE footswitches. To the right, a panel with a terminal that lists what the knobs do and the signal path. | Column 1 (The Return): Lo Cut, Hi Cut, Reso, Sway. Column 2 (The Growth): Codec, Crush, Sharp, Glass |
| BENT | The rose circuit board (goldfish, REV GC-40). Still two rows, as in 0.1.0. | Row 1: Starve, Wow, Bit Rot, Addr Jump. Row 2: Ghost, Cross, RAM, Bend |

With the plugin screen closed (Program mode), the Q-Links are the LOST page's first three columns and the XY column.

Touch:

* Drag a knob; double-tap it for the big editor.
* Tap a legend to choose an option.
* Drag the puck on the XY pad.

There are 23 built-in programs: four are BENT ("Bent: Rotten Chips", "Bent: Dying Battery" and so on) and the six
new ones at the end are Twisted ("Twisted: Overgrown", "Glass Garden", "Dial-Up Ivy", "Wind In The Wall", "Crushed
Petals", "Thorns"). The plugin has 41 parameters; the nine Twisted ones were appended after the 32 of 0.1.0, so
nothing saved with 0.1.0 changes.

## Signal flow

```
in ─┬──────────────────────────────────────────────────────────────── dry ──┐
    └─> memory (always recording unless HOLD; repeats come back in here)    │
          │                                                                 mix ─> level ─> out
          └─> 3 heads (slices: skip / reverse / stick / warp, XY) ─> TONE ─> LOSS ─> SPACE ─> wet
                     └──────────── REPEATS (back into the memory) ────────────┘

With TWISTED on, the part after the feedback tap becomes (the repeats in the memory are never touched):

    ... LOSS ─┬─> CRUSH ─> CODEC ─┬───────────────────────────────── echoes ──┐
              │                   └─> SPACE (hall) ─> LO CUT / HI CUT (RESO,  ├─> SHARP (+ GLASS) ─> wet
              └─ REPEATS                              SWAY) ───── return ─────┘
```

Read `src/habits_engine.h` for the details. In Echo mode an idle tap is a plain delay line: the echo arrives exactly at
TIME and is not crossfaded. Loss depth is `loss × (0.45 + 0.55 × age)`, where age is how far back the head reads.

### Why Codec, and what it is

LOSS in 0.1.0 is The Lost Hertz's spectral engine, scaled by age: at the default (30 %, a short echo) it runs at about
14 % of its depth, which is why the codec sound was hard to hear. **Codec** on the Twisted side is a second copy of
that engine on the wet alone, at full depth and not scaled by age, so it is plainly audible from about 15 %. It is a
spectral model of a starved codec (bands thrown away, frames repeated and dropped), not a real Opus encoder: The Lost
Hertz's real-Opus path was left out to keep the plugin small and its CPU steady. While Codec is above 0 the wet is one
codec frame (1024 frames, 21 ms at 48 kHz) late; the dry signal and the spacing of the repeats are not affected.

### Why Sharp is built that way

"Texturally sharp" in current electronic production is mostly three things: a hyped, hard top end, transients pushed
in front of the body of the sound, and an octave-up harmonic layer that sounds like glass or foil. Sharp does those
three with one knob and fixed proportions, and from half way adds resonators tuned by Glass, so the wet can ring at a
note of the song. Everything is cheap per sample (three one-pole / state-variable filters, a rectifier, four short
delay lines). Source: `src/twisted.h`.

## CPU

On the desktop the heaviest setting uses about 2 to 2.5 % of one core: 3 heads, Loss, Space, Bend up and everything
on the Twisted side in (0.1.0 without Twisted: about 1.2 %). The second spectral engine (Codec) is most of the
difference; it only runs while Twisted is on and Codec is above 0. The ARM CPU in the MPC is several times slower, so
expect several percent of one core per instance with Twisted on. It has not been measured on an MPC yet.

## Not yet verified

* 0.3.0 is tested on the MPC Key 61 (MPC OS 3.11), 2026-12-22. Still open: the XY pad's feel and its Y direction, the CPU
  on an MPC, and loading on the MPC Sample.
* On the MPC Sample the Twisted side cannot be reached (Knob FX has six knobs: Time, Repeats, Mix; Skip, Reverse,
  Loss), except through the built-in programs.
* Old Habits' own source was not available when this was built. The memory heads are new code written in its spirit,
  not lifted from it.

## Build

The project lives in the Akai MPC Plugin SDK's `plugins/` folder. You need a Python with Pillow and numpy.

```
python tools/build_all.py        # DSP tests, skin + previews, native + arm32 + arm64, validation, host_sim, dist/ zip
python tools/build_all.py test   # DSP tests only
```

`tests/dsp_test.cpp` checks:

* echo timing and level;
* Reverse, Stick and Skip;
* Loss growing with age;
* Hold;
* Engage off is bit-exact;
* Bend down is bit-identical to stock;
* Scrub;
* a stress test at three sample rates;
* Twisted: off is bit-identical to stock, on with everything out of the way is within -20 dB of stock, Codec's
  latency and depth, Crush's levels and held samples, the Return's cuts, Reso and Sway (measured on the reverb alone),
  the echoes untouched with Space at 0, Sharp's top end, Glass in tune, the tail gone 13 s after the sound stops, and
  the default Twisted patch within 3 dB of the stock level.

The skin previews are in `docs/skin-preview/`.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence and credits

MIT ([LICENSE](LICENSE)). GreasyCratez code borrowed here, all MIT:

* `src/lh/`: The Lost Hertz's spectral loss engine and FFT, with a `retune()` added so it never allocates after
  construction.
* `src/mz/`: Minicosm's FDN reverb, also with a `retune()` added, and (0.2.0) an optional separate wet output so the
  Twisted side can filter the hall alone.
* From MoodRing: Orbit's ramp shapes and `tools/bent_board.py` (byte-identical to MoodRing's master).

Everything else is original, including the Twisted DSP (`src/twisted.h`) and the whole skin: the lit hardware
(`tools/hardware.py`), the blossoms and vines (`tools/garden.py`) and the Twisted side's city, rust and terminal
(`tools/wasteland.py`) are drawn from code: no photographs, nothing traced. Since 0.3.0 LOST and TWISTED are 3D pages: `tools/sakura.py`
(painted blossoms, vines, lettering) and `tools/face3d.py` (the two scenes) are baked once with Blender by
`python tools/stomp3d/bake.py --page=lost` and `--page=twisted` into `tools/chassis_lost/` and `tools/chassis_twisted/`; the normal
build needs only Pillow and numpy. The 0.2.0 skin code is kept in
`tools/legacy/skin-0.2.0/`. Skin fonts: Montserrat (SIL Open Font License,
[tools/fonts/OFL-Montserrat.txt](tools/fonts/OFL-Montserrat.txt)) and Barlow Semi Condensed (SIL Open Font License,
[tools/fonts/OFL.txt](tools/fonts/OFL.txt)). BENT page notes: Sedgwick Ave (SIL Open Font License,
[tools/fonts/OFL-SedgwickAve.txt](tools/fonts/OFL-SedgwickAve.txt)). Built with Akai's MPC Plugin SDK. Not
affiliated with or endorsed by Akai Professional or inMusic.

## Changes

* **0.3.1** (2026-12-28): switching presets quickly is much lighter on the MPC. A pick no longer clears the long sound memories in one go, and only the knobs that changed are sent to the screen, once you stop on a preset. The sound, the parameters and the presets are the same. Tested on the MPC Key 61.
* **0.3.0** (2026-12-22): LOST and TWISTED redrawn in 3D as a full-size pedal and panel on a desk, before and after the rot; every
  control now has its name and value right beside it, and the panel's screen shows how many heads run and what the MODE does. Skin
  only: sound, parameters and Q-Links unchanged. Tested on the MPC Key 61 (MPC OS 3.11).
* **0.2.4** (2026-12-14): the Greasy.wtf mark replaces the old logo on the panel; refreshed screenshot. Sound and parameters unchanged.
* **0.2.3** (2026-12-12): picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's
  values (issue #1). Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
* **0.2.2** (2026-12-10): first public release. The status LEDs glow when on and stay dark when off, so a footswitch's
  state reads at a glance on the MPC screen. Skin only: sound, parameters and Q-Links unchanged.
