// LostHabits.cpp - Lost Habits: an echo with a memory that forgets, by GreasyCratez.
//
// SPDX-License-Identifier: MIT
//
// A merge of three GreasyCratez pedals' guts: an always-recording memory with wandering read heads in the spirit of
// Old Habits (echo with a memory), The Lost Hertz's spectral loss engine eating that memory a little more on every
// pass, and Minicosm's reverb at the end, plus an XY pad. The DSP and its signal flow are in src/habits_engine.h.
//
// Parameters (the order is permanent once released: it is what the MPC stores in projects, the Q-Link maps and the
// MPC Sample's Knob FX mapping in plugin.json refer to it; append new ones at the end):
//    0 Level      dB   output trim (parameter 0 is nudged by the MPC on load: harmless here)
//    1 Time       s    ECHO tap spacing (taps at x1 x2 x3); snaps to note values with SYNC
//    2 Repeats    %    how much of the wet goes back into the memory (each pass goes through LOSS again)
//    3 Reach      %    how far back the heads may wander: 0.5 s .. the whole memory (about 3 minutes)
//    4 Mix        %    dry / wet: both full at noon
//    5 Skip       %    chance a head jumps somewhere else in the memory at the end of a slice
//    6 Reverse    %    chance a slice plays backwards
//    7 Stick      %    chance a slice plays again (and again: stutters, ratchets)
//    8 Loss       %    The Lost Hertz's loss: deeper the older the memory being read
//    9 Slice      s    how long a head plays before it decides again; snaps with SYNC
//   10 Warp       %    chance a slice changes speed (half, double, a fifth down or up)
//   11 Space      %    Minicosm's hall reverb on the wet
//   12 Tone            dark .. thin, inside the loop (repeats get darker / thinner)
//   13 Mode            Echo (fixed taps) / Wander (heads drift) / Scatter (short slices from anywhere)
//   14 Heads           1 / 2 / 3
//   15 Spread          heads panned apart
//   16 Sync            TIME and SLICE snap to the MPC's tempo
//   17 Hold            the memory stops recording: everything plays from what is already there
//   18 Engage          the footswitch (off = the input, bit for bit; the memory keeps listening)
//   19 XY X / 20 XY Y  the XY pad
//   21 Orbit      %    the XY point circles on its own (0 = off), faster to the right
//   22 XY Depth   %    how hard the pad pushes
//   23 XY Mode         Drift (X: further back, Y: chaos) / Scrub (X: where, Y: speed) / Tangle (X: slice, Y: direction)
//   24-31 BENT         Bit Rot, Addr Jump, Wow, Ghost, Starve, Cross, RAM (16/12/8), Bend (Off = the stock pedal)
//   32-40 TWISTED      the pedal's other side, on the wet only, after the repeats tap (src/twisted.h), added in 0.2.0:
//   32 Lo Cut     Hz   low cut on the reverb's return (the echoes pass round it)
//   33 Hi Cut     Hz   high cut on the reverb's return
//   34 Reso       %    sharpens both corners of that filter until they whistle
//   35 Sway       %    a slow wind pushes the two corners together and lets them go
//   36 Codec      %    a starved codec on the wet: holes and swirl, then stuck packets, then dropped ones
//   37 Crush      %    sample rate and word length fall together (48 kHz / 16 bit .. about 2 kHz / 4 bit)
//   38 Sharp      %    the top of the wet lifted, its transients pushed, an octave-up glass layer; past half: resonators
//   39 Glass           the note those resonators ring at (C4 .. C8)
//   40 Twisted         the other footswitch (Off = the stock pedal, bit for bit)
//
// Threads: Lost Habits starts no threads. prepare() and reset() may arrive on the UI thread while process() runs (SDK
// host contract), so they only leave a note; the engine acts on it at the start of the next block, on the audio
// thread. Every buffer (about 32 MB of memory) is allocated in the constructor.
//
// Host calls (0.2.3): only after the MPC's PRESET menu picks a program. The SDK's setProgram() writes every parameter
// but tells the host nothing, so the MPC kept drawing the old knobs (issue #1). The pick only leaves a note; the next
// audio block reports every parameter with audioMasterAutomate and asks once for audioMasterUpdateDisplay, the order
// the mpc-vst-plugins wrapper uses for its programs (seen moving the knobs on a Force). Nothing is reported from
// inside the host's own call, from another thread, or for a pick in the 2 s after the plugin opens (effOpen) or a
// project (state chunk) loads: the MPC picks a program by itself then, and the screen is drawn from scratch anyway.

#include "mpc_plugin.h"
#include "habits_engine.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <string>

namespace {

enum ParamIndex
{
    kLevel = 0, kTime, kRepeats, kReach, kMix,
    kSkip, kReverse, kStick, kLoss,
    kSlice, kWarp, kSpace, kTone,
    kMode, kHeads, kSpread, kSync, kHold, kEngage,
    kXYX, kXYY, kOrbit, kXYDepth, kXYMode,
    kBRot, kBAddr, kBWow, kBGhost, kBStarve, kBCross, kBRam, kBend,
    kTwLoCut, kTwHiCut, kTwReso, kTwSway, kTwCodec, kTwCrush, kTwSharp, kTwGlass, kTwisted,
    kNumParams
};

}  // namespace

class LostHabits : public mpc::Plugin
{
public:
    LostHabits() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        //                   id          screen name   min      max     default  unit  decimals
        addParam(floatParam ("level",    "Level",     -12.0f,  12.0f,   0.0f,   "dB", 1));
        addParam(logParam   ("time",     "Time",        0.03f,  3.0f,   0.42f,  "s",  3));
        addParam(floatParam ("repeats",  "Repeats",     0.0f, 100.0f,  40.0f,   "%",  0));
        addParam(floatParam ("reach",    "Reach",       0.0f, 100.0f,  35.0f,   "%",  1));
        addParam(floatParam ("mix",      "Mix",         0.0f, 100.0f,  45.0f,   "%",  0));
        addParam(floatParam ("skip",     "Skip",        0.0f, 100.0f,  25.0f,   "%",  0));
        addParam(floatParam ("reverse",  "Reverse",     0.0f, 100.0f,  20.0f,   "%",  0));
        addParam(floatParam ("stick",    "Stick",       0.0f, 100.0f,  10.0f,   "%",  0));
        addParam(floatParam ("loss",     "Loss",        0.0f, 100.0f,  30.0f,   "%",  0));
        addParam(logParam   ("slice",    "Slice",       0.02f,  1.5f,   0.25f,  "s",  3));
        addParam(floatParam ("warp",     "Warp",        0.0f, 100.0f,   0.0f,   "%",  0));
        addParam(floatParam ("space",    "Space",       0.0f, 100.0f,  25.0f,   "%",  0));
        addParam(floatParam ("tone",     "Tone",     -100.0f, 100.0f,   0.0f,   "",   0));
        addParam(choiceParam("mode",     "Mode",      { "Echo", "Wander", "Scatter" }, habits::kEcho));
        addParam(choiceParam("heads",    "Heads",     { "1", "2", "3" }, 2));
        addParam(boolParam  ("spread",   "Spread",     true));
        addParam(boolParam  ("sync",     "Sync",       false));
        addParam(boolParam  ("hold",     "Hold",       false));
        addParam(boolParam  ("engage",   "Engage",     true));
        addParam(floatParam ("xy_x",     "XY X",        0.0f, 100.0f,  50.0f,   "%",  1));
        addParam(floatParam ("xy_y",     "XY Y",        0.0f, 100.0f,  50.0f,   "%",  1));
        addParam(floatParam ("orbit",    "Orbit",       0.0f, 100.0f,   0.0f,   "%",  0));
        addParam(floatParam ("xy_depth", "XY Depth",    0.0f, 100.0f, 100.0f,   "%",  0));
        addParam(choiceParam("xy_mode",  "XY Mode",   { "Drift", "Scrub", "Tangle" }, habits::kDrift));
        // BENT page: plugin-only circuit bends, all inert while Bend is down
        addParam(floatParam ("b_rot",    "Bit Rot",     0.0f, 100.0f,   0.0f,   "%",  0));
        addParam(floatParam ("b_addr",   "Addr Jump",   0.0f, 100.0f,   0.0f,   "%",  0));
        addParam(floatParam ("b_wow",    "Wow",         0.0f, 100.0f,   0.0f,   "%",  0));
        addParam(floatParam ("b_ghost",  "Ghost",       0.0f, 100.0f,   0.0f,   "%",  0));
        addParam(floatParam ("b_starve", "Starve",      0.0f, 100.0f,   0.0f,   "%",  0));
        addParam(floatParam ("b_cross",  "Cross",       0.0f, 100.0f,   0.0f,   "%",  0));
        addParam(choiceParam("b_ram",    "RAM",       { "16", "12", "8" }, 0));
        addParam(boolParam  ("b_bend",   "Bend",       false));
        // TWISTED page (0.2.0): the wet's other side. The knobs' defaults are a sound worth hearing, so the first
        // press of the Twisted footswitch shows what it is for; with Twisted off none of them does anything.
        addParam(logParam   ("tw_locut", "Lo Cut",     20.0f,  2000.0f,  180.0f, "Hz", 0));
        addParam(logParam   ("tw_hicut", "Hi Cut",    400.0f, 20000.0f, 7000.0f, "Hz", 0));
        addParam(floatParam ("tw_reso",  "Reso",        0.0f, 100.0f,  25.0f,   "%",  0));
        addParam(floatParam ("tw_sway",  "Sway",        0.0f, 100.0f,  30.0f,   "%",  0));
        addParam(floatParam ("tw_codec", "Codec",       0.0f, 100.0f,  40.0f,   "%",  0));
        addParam(floatParam ("tw_crush", "Crush",       0.0f, 100.0f,  15.0f,   "%",  0));
        addParam(floatParam ("tw_sharp", "Sharp",       0.0f, 100.0f,  45.0f,   "%",  0));
        addParam(floatParam ("tw_glass", "Glass",       0.0f, (float)habits::kGlassSteps, 24.0f, "", 0));
        addParam(boolParam  ("tw_on",    "Twisted",    false));
        if (numParams() != kNumParams) mpc::log("LostHabits: parameter count mismatch");
        addPrograms();
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingRate_.store(sampleRate > 1000.0 ? (float)sampleRate : 48000.0f, std::memory_order_relaxed);
        prepareRequest_.store(true, std::memory_order_release);
    }

    void reset() override { resetRequest_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        if (presetPicked_.exchange(false, std::memory_order_acq_rel))
            reportPresetToHost();
        if (prepareRequest_.exchange(false, std::memory_order_acq_rel))
            engine_.prepare(pendingRate_.load(std::memory_order_relaxed));
        if (resetRequest_.exchange(false, std::memory_order_acq_rel))
        {
            // The host resumed us or loaded a project/state: forget the old audio, or the heads keep replaying
            // whatever was recorded before (up to ~3 minutes of it) into a silent input. One memset, only here.
            engine_.reset();
            engine_.clearMemory();
        }

        if (ctx.inputs == nullptr || ctx.outputs == nullptr || ctx.numInputs < 1 || ctx.numOutputs < 1
            || ctx.inputs[0] == nullptr || ctx.outputs[0] == nullptr || ctx.numFrames <= 0)
            return;

        habits::Settings s = settings();
        const mpc::Transport& tr = ctx.transport;
        if (tr.valid && tr.tempoValid && tr.bpm > 20.0 && tr.bpm < 1000.0)
        {
            s.quarterSec = 60.0 / tr.bpm;
            bpm_.store((float)tr.bpm, std::memory_order_relaxed);
        }
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 && ctx.inputs[1] != nullptr ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 && ctx.outputs[1] != nullptr ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, ctx.numFrames, s);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[32];
        const float bpm = bpm_.load(std::memory_order_relaxed);
        switch (index)
        {
            case kLevel:
                if (std::fabs(v) < 0.05f) std::snprintf(buf, sizeof buf, "0.0 dB");
                else std::snprintf(buf, sizeof buf, "%+.1f dB", (double)v);
                break;
            case kTime: case kSlice:
                if (getBool(kSync) && bpm > 0.0f)
                {
                    out = habits::kNoteName[habits::nearestNote(v, 60.0 / (double)bpm)];
                    return true;
                }
                if (v < 1.0f) std::snprintf(buf, sizeof buf, "%d ms", (int)std::lround(v * 1000.0f));
                else std::snprintf(buf, sizeof buf, "%.2f s", (double)v);
                break;
            case kReach:
            {
                const double sec = habits::Engine::reachSeconds(v / 100.0f, 48000.0);
                if (sec < 10.0) std::snprintf(buf, sizeof buf, "%.1f s", sec);
                else if (sec < 60.0) std::snprintf(buf, sizeof buf, "%d s", (int)std::lround(sec));
                else { const int t = (int)std::lround(sec); std::snprintf(buf, sizeof buf, "%d:%02d", t / 60, t % 60); }
                break;
            }
            case kTone:
                if (std::fabs(v) < 0.5f) std::snprintf(buf, sizeof buf, "Flat");
                else std::snprintf(buf, sizeof buf, v < 0.0f ? "Dark %d" : "Thin %d", (int)std::lround(std::fabs(v)));
                break;
            case kOrbit:
                if (v < 0.5f) { std::snprintf(buf, sizeof buf, "Off"); break; }
                std::snprintf(buf, sizeof buf, "%.1f s", 16.0 * std::pow(1.0 / 40.0, (double)v / 100.0));
                break;
            case kXYX: case kXYY:
                std::snprintf(buf, sizeof buf, "%d", (int)std::lround(v));
                break;
            case kTwLoCut: case kTwHiCut:
                if (v < 1000.0f) std::snprintf(buf, sizeof buf, "%d Hz", (int)std::lround(v));
                else std::snprintf(buf, sizeof buf, "%.1f kHz", (double)v / 1000.0);
                break;
            case kTwGlass:
            {
                static const char* const names[12] = { "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B" };
                const int st = std::clamp((int)std::lround(v), 0, habits::kGlassSteps);
                std::snprintf(buf, sizeof buf, "%s%d", names[st % 12], 4 + st / 12);
                break;
            }
            case kTwCodec: case kTwCrush: case kTwSharp:
                if (v < 0.5f) { std::snprintf(buf, sizeof buf, "Off"); break; }
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(v));
                break;
            case kRepeats: case kMix: case kSkip: case kReverse: case kStick: case kLoss: case kWarp: case kSpace:
            case kTwReso: case kTwSway:
            case kXYDepth: case kBRot: case kBAddr: case kBWow: case kBGhost: case kBStarve: case kBCross:
                if (index >= kBRot && index <= kBCross && v < 0.5f) { std::snprintf(buf, sizeof buf, "Off"); break; }
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(v));
                break;
            default:
                return false;   // choices and switches: their names
        }
        out = buf;
        return true;
    }

    // ----- presets picked in the MPC's PRESET menu (see "Host calls" at the top) ---------------------------------
    // Called by the dispatcher below, on the host's thread, around the SDK's own handling of these opcodes.
    void programPicked()
    {
        if (msNow() < quietUntilMs_.load(std::memory_order_relaxed)) return;   // the MPC re-picking during a load
        presetPicked_.store(true, std::memory_order_release);
    }
    void hushHostCalls() { quietUntilMs_.store(msNow() + kQuietMs, std::memory_order_relaxed); }

private:
    static constexpr int64_t kQuietMs = 2000;

    static int64_t msNow()
    {
        return std::chrono::duration_cast<std::chrono::milliseconds>(
                   std::chrono::steady_clock::now().time_since_epoch()).count();
    }

    // Audio thread, start of the block after a pick: every knob moves to the program's value on the MPC's screen.
    void reportPresetToHost()
    {
        for (int i = 0; i < numParams(); ++i) notifyHostParameterChanged(i);
        requestDisplayUpdate();
    }

    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo info;
        info.name = "Lost Habits";
        info.vendor = "GreasyCratez";                    // == plugin.json "manufacturer"
        info.uniqueId = MPC_FOURCC('L', 'H', 'b', 't');  // == plugin.json "uid"
        info.version = 2030;                             // 0.2.3
        info.isInstrument = false;
        info.numInputs = 2;
        info.numOutputs = 2;
        info.sendsMidi = false;
        info.wantsMidi = false;
        info.tailSamples = 0;                            // the memory rings on
        return info;
    }

    habits::Settings settings() const
    {
        habits::Settings s;
        s.levelDb = get(kLevel);
        s.timeSec = get(kTime);
        s.repeats = get(kRepeats) / 100.0f;
        s.reach = get(kReach) / 100.0f;
        s.mix = get(kMix) / 100.0f;
        s.skip = get(kSkip) / 100.0f;
        s.reverse = get(kReverse) / 100.0f;
        s.stick = get(kStick) / 100.0f;
        s.loss = get(kLoss) / 100.0f;
        s.sliceSec = get(kSlice);
        s.warp = get(kWarp) / 100.0f;
        s.space = get(kSpace) / 100.0f;
        s.tone = get(kTone) / 100.0f;
        s.mode = getInt(kMode);
        s.heads = getInt(kHeads) + 1;
        s.spread = getBool(kSpread);
        s.sync = getBool(kSync);
        s.hold = getBool(kHold);
        s.engage = getBool(kEngage);
        s.xyX = get(kXYX) / 100.0f;
        s.xyY = get(kXYY) / 100.0f;
        s.orbit = get(kOrbit) / 100.0f;
        s.xyDepth = get(kXYDepth) / 100.0f;
        s.xyMode = getInt(kXYMode);
        s.bend = getBool(kBend);
        s.bRot = get(kBRot) / 100.0f;
        s.bAddr = get(kBAddr) / 100.0f;
        s.bWow = get(kBWow) / 100.0f;
        s.bGhost = get(kBGhost) / 100.0f;
        s.bStarve = get(kBStarve) / 100.0f;
        s.bCross = get(kBCross) / 100.0f;
        s.bRam = getInt(kBRam);
        s.tw.on = getBool(kTwisted);
        s.tw.loCutHz = get(kTwLoCut);
        s.tw.hiCutHz = get(kTwHiCut);
        s.tw.reso = get(kTwReso) / 100.0f;
        s.tw.sway = get(kTwSway) / 100.0f;
        s.tw.codec = get(kTwCodec) / 100.0f;
        s.tw.crush = get(kTwCrush) / 100.0f;
        s.tw.sharp = get(kTwSharp) / 100.0f;
        s.tw.glass = (int)std::lround(get(kTwGlass));
        return s;
    }

    // ----- factory programs: genre / mood names only ------------------------------------------------------------
    void addPrograms()
    {
        std::vector<float> def((size_t)numParams());
        for (int i = 0; i < numParams(); ++i) def[(size_t)i] = param(i).def;
        struct KV { int p; float v; };
        auto prog = [&](const char* name, std::initializer_list<KV> kv) {
            std::vector<float> v = def;
            for (const KV& x : kv) v[(size_t)x.p] = x.v;
            addProgram(name, v);
        };
        prog("Lost Habits", {});
        prog("Plain Echo", { { kSkip, 0 }, { kReverse, 0 }, { kStick, 0 }, { kLoss, 0 }, { kHeads, 0 }, { kSpace, 10 },
                             { kRepeats, 45 }, { kTime, 0.38f } });
        prog("Fading Postcards", { { kRepeats, 72 }, { kLoss, 55 }, { kSkip, 10 }, { kReverse, 5 }, { kStick, 0 },
                                   { kTone, -35 }, { kSpace, 35 }, { kTime, 0.62f } });
        prog("Backwards Diary", { { kMode, habits::kWander }, { kReverse, 85 }, { kSkip, 20 }, { kReach, 55 }, { kSlice, 0.6f },
                                  { kMix, 55 }, { kSpace, 40 }, { kLoss, 25 } });
        prog("Drift Through Yesterday", { { kMode, habits::kWander }, { kReach, 85 }, { kSkip, 35 }, { kReverse, 25 },
                                          { kSlice, 0.9f }, { kLoss, 45 }, { kSpace, 50 }, { kMix, 60 }, { kOrbit, 18 } });
        prog("Stutter Habit", { { kStick, 70 }, { kSkip, 15 }, { kReverse, 10 }, { kSlice, 0.12f }, { kSync, 1 },
                                { kLoss, 15 }, { kMix, 55 }, { kSpace, 10 } });
        prog("Glass Scatter", { { kMode, habits::kScatter }, { kSlice, 0.18f }, { kReverse, 45 }, { kWarp, 35 }, { kStick, 20 },
                                { kSpace, 55 }, { kTone, 25 }, { kMix, 60 }, { kReach, 30 } });
        prog("Half-Speed Ghosts", { { kMode, habits::kWander }, { kWarp, 60 }, { kReverse, 30 }, { kSkip, 25 }, { kSlice, 0.7f },
                                    { kTone, -50 }, { kSpace, 60 }, { kLoss, 40 }, { kMix, 60 } });
        prog("Rotten Tape Loop", { { kRepeats, 92 }, { kLoss, 70 }, { kTime, 1.2f }, { kTone, -25 }, { kSkip, 5 },
                                   { kReverse, 5 }, { kStick, 5 }, { kSpace, 20 } });
        prog("Hold The Moment", { { kHold, 1 }, { kMode, habits::kScatter }, { kSlice, 0.3f }, { kReverse, 40 }, { kStick, 30 },
                                  { kMix, 70 }, { kSpace, 45 } });
        prog("Scrub The Tape", { { kXYMode, habits::kScrub }, { kReach, 50 }, { kHeads, 0 }, { kMix, 65 }, { kSpace, 20 },
                                 { kLoss, 20 }, { kXYY, 75 } });
        prog("Tangled Up", { { kXYMode, habits::kTangle }, { kStick, 35 }, { kMode, habits::kWander }, { kXYX, 70 }, { kXYY, 40 },
                             { kOrbit, 40 }, { kMix, 55 }, { kSpace, 30 } });
        prog("Orbiting Memory", { { kMode, habits::kWander }, { kOrbit, 35 }, { kReach, 60 }, { kLoss, 40 }, { kSpace, 45 },
                                  { kMix, 55 }, { kSlice, 0.5f } });
        prog("Bent: Rotten Chips", { { kRepeats, 70 }, { kBend, 1 }, { kBRot, 70 }, { kBRam, 1 }, { kLoss, 35 }, { kTime, 0.55f } });
        prog("Bent: Dying Battery", { { kMode, habits::kWander }, { kBend, 1 }, { kBStarve, 75 }, { kBWow, 40 }, { kMix, 55 } });
        prog("Bent: Crossed Wires", { { kMode, habits::kScatter }, { kBend, 1 }, { kBCross, 80 }, { kBAddr, 55 }, { kSlice, 0.2f },
                                      { kSpace, 35 } });
        prog("Bent: Ghost Memory", { { kRepeats, 55 }, { kBend, 1 }, { kBGhost, 70 }, { kBRam, 2 }, { kTone, -40 }, { kSpace, 45 } });
        // TWISTED (0.2.0, appended so the program numbers above stay put)
        prog("Twisted: Overgrown", { { kTwisted, 1 }, { kSpace, 45 }, { kMix, 55 } });
        prog("Twisted: Glass Garden", { { kTwisted, 1 }, { kMode, habits::kScatter }, { kSlice, 0.16f }, { kSpace, 55 },
                                        { kTwSharp, 80 }, { kTwGlass, 31 }, { kTwCodec, 15 }, { kTwCrush, 0 },
                                        { kTwLoCut, 320 }, { kTwHiCut, 14000 }, { kTwReso, 10 }, { kTwSway, 15 },
                                        { kMix, 60 }, { kReverse, 40 } });
        prog("Twisted: Dial-Up Ivy", { { kTwisted, 1 }, { kTwCodec, 85 }, { kTwCrush, 35 }, { kTwSharp, 20 },
                                       { kTwLoCut, 400 }, { kTwHiCut, 3500 }, { kTwReso, 45 }, { kTwSway, 20 },
                                       { kRepeats, 55 }, { kSpace, 35 }, { kMix, 55 } });
        prog("Twisted: Wind In The Wall", { { kTwisted, 1 }, { kMode, habits::kWander }, { kSpace, 70 }, { kMix, 60 },
                                            { kTwLoCut, 300 }, { kTwHiCut, 2400 }, { kTwReso, 75 }, { kTwSway, 90 },
                                            { kTwCodec, 20 }, { kTwCrush, 0 }, { kTwSharp, 25 }, { kReach, 55 } });
        prog("Twisted: Crushed Petals", { { kTwisted, 1 }, { kTwCrush, 70 }, { kTwSharp, 55 }, { kTwCodec, 0 },
                                          { kTwGlass, 19 }, { kTwHiCut, 9000 }, { kStick, 35 }, { kSlice, 0.14f },
                                          { kSpace, 30 }, { kMix, 55 } });
        prog("Twisted: Thorns", { { kTwisted, 1 }, { kTwSharp, 100 }, { kTwGlass, 36 }, { kTwCrush, 20 }, { kTwCodec, 30 },
                                  { kTwLoCut, 500 }, { kTwHiCut, 16000 }, { kTwReso, 35 }, { kTwSway, 40 },
                                  { kRepeats, 60 }, { kSpace, 40 }, { kMix, 55 } });
    }

    habits::Engine engine_;                      // allocates the memory (about 32 MB) here, in the constructor
    std::atomic<float> pendingRate_{ 48000.0f };
    std::atomic<bool> prepareRequest_{ false };
    std::atomic<bool> resetRequest_{ false };
    std::atomic<float> bpm_{ 0.0f };
    std::atomic<bool> presetPicked_{ false };
    std::atomic<int64_t> quietUntilMs_{ msNow() + kQuietMs };   // the MPC picks program 0 right after it opens us
};

// ----- entry point -------------------------------------------------------------------------------------------------
// MPC_PLUGIN_ENTRY(LostHabits), plus a dispatcher that lets the plugin see program picks, opens and state loads.
// Every opcode, these three included, still goes to the SDK's dispatcher unchanged.
namespace {

VstIntPtr lostHabitsDispatcher(AEffect* e, VstInt32 opcode, VstInt32 index, VstIntPtr value, void* ptr, float opt)
{
    LostHabits* p = e != nullptr ? static_cast<LostHabits*>(static_cast<mpc::Plugin*>(e->object)) : nullptr;
    const VstIntPtr r = mpc::detail::dispatcher(e, opcode, index, value, ptr, opt);
    // effClose has deleted p by now: only the opcodes named below may touch it
    if (p != nullptr && opcode == effSetProgram && value >= 0 && value < p->numPrograms()) p->programPicked();
    if (p != nullptr && (opcode == effOpen || opcode == effSetChunk)) p->hushHostCalls();
    return r;
}

AEffect* createLostHabits(audioMasterCallback host)
{
    if (host != nullptr && host(nullptr, audioMasterVersion, 0, 0, nullptr, 0.0f) == 0)
        return nullptr;   // host is VST1 only
    AEffect* e = mpc::detail::createEffect(new LostHabits(), host);
    if (e != nullptr) e->dispatcher = &lostHabitsDispatcher;
    return e;
}

}  // namespace

extern "C" MPC_EXPORT AEffect* VSTPluginMain(audioMasterCallback host) { return createLostHabits(host); }
#if defined(__APPLE__)
extern "C" MPC_EXPORT AEffect* main_macho(audioMasterCallback host) { return createLostHabits(host); }
#endif
