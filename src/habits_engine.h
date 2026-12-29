// habits_engine.h - Lost Habits: an echo with a memory that forgets, for standalone MPCs. No framework code here
// (the tests drive it directly).
//
// SPDX-License-Identifier: MIT
//
// Signal flow (one sub-block of at most 32 frames at a time):
//
//   IN ──┬──────────────────────────────────────────────────────────────────────────┬──> dry ─┐
//        │                                                                            │         ├─ MIX ─ LEVEL ─ ENGAGE ─> OUT
//        └─> + ─> MEMORY (about 3 minutes, 16-bit, always recording unless HOLD) ─┐  │         │
//            ^                                                                    │  │         │
//            │      three READ HEADS wander the memory, one slice at a time:      │  │         │
//            │      forward, BACKWARDS, SKIPPING somewhere else, STICKING (stutter │  │         │
//            │      and ratchet), WARPING (half / double / fifths). MODE sets what │  │         │
//            │      a head does by default: ECHO (fixed taps at TIME x1 x2 x3),    │  │         │
//            │      WANDER (keeps drifting from wherever it is), SCATTER (a new    │  │         │
//            │      random spot every short slice).                                │  │         │
//            │                                                                    v  │         │
//            │                                                   heads ─> TONE ─> LOSS ─┬─> SPACE ─> wet ┘
//            └──────────────────────────────── REPEATS (the memory hears itself) ───────┘
//
// LOSS is The Lost Hertz's spectral engine (src/lh/, copied verbatim): spectral holes, coarse quantisation, smeared
// and dropped frames. Its depth grows with how far back the heads are reading (older memories are lossier), and
// because the repeats go back into the memory through it, every pass forgets a little more.
// SPACE is Minicosm's 8-line FDN reverb (src/mz/, copied verbatim), after the feedback tap.
// The XY pad (DRIFT / SCRUB / TANGLE) and ORBIT (a slow drunk circle of the XY point, after MoodRing's ramper
// shapes) steer the same controls; see applyXY().
//
// BENT (all inert while Bend is down; their random numbers come from their own generator, so the stock sound is
// bit-identical with Bend down whatever the bend knobs say):
//   Bit Rot    random bit flips in the memory chips (crackle that the repeats carry along)
//   Addr Jump  read-address lines bridged: slices land a power-of-two block away; high: buzzy address XOR
//   Wow        the memory clock wobbles: every head's speed wanders
//   Ghost      the write does not fully erase: old memories bleed under the new ones
//   Starve     dying battery: the wet sags with its own level and drops out
//   Cross      the heads cross-talk: one lands where another is (canons, flams), left and right swap
//   RAM        16 / 12 / 8 bit memory
//
// TWISTED (src/twisted.h) is the pedal's other side: after the feedback tap, on the wet only: CRUSH -> CODEC ->
// SPACE with a filter set on its return (LO CUT / HI CUT / RESO / SWAY) -> SHARP / GLASS. Off = this file's flow.
//
// Realtime: every buffer is allocated in the constructor. prepare() (a new sample rate) only recomputes numbers;
// reset() clears the processing state but not the memory (it keeps remembering, like the pedal).

#pragma once

#include "gc_memory.h"
#include "lh/SpectralEngine.h"
#include "mz/Space.h"
#include "twisted.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

namespace habits {

enum Mode { kEcho = 0, kWander = 1, kScatter = 2 };
enum XYMode { kDrift = 0, kScrub = 1, kTangle = 2 };

constexpr int kMemBits = 23;
constexpr int kMem = 1 << kMemBits;              // 8 388 608 frames: 174.8 s at 48 kHz (about 3 minutes)
constexpr int kMemMask = kMem - 1;
constexpr int kSub = 32;                         // frames per inner sub-block
constexpr int kHeads = 3;
constexpr double kMinD = 128.0;                  // a head never reads closer than this to the write head (frames)
constexpr double kTailGuard = 16384.0;           // ...nor further back than the memory minus this

// Note values (in quarter notes) that TIME and SLICE snap to when SYNC is on and the MPC has a tempo.
constexpr int kNumNotes = 12;
constexpr float kNoteQ[kNumNotes] = { 0.125f, 1.0f / 6.0f, 0.25f, 1.0f / 3.0f, 0.375f, 0.5f, 2.0f / 3.0f, 0.75f,
                                      1.0f, 1.5f, 2.0f, 4.0f };
constexpr const char* kNoteName[kNumNotes] = { "1/32", "1/16T", "1/16", "1/8T", "1/16D", "1/8", "1/4T", "1/8D",
                                               "1/4", "1/4D", "1/2", "1 bar" };

inline int nearestNote(float seconds, double quarterSec)
{
    int best = 0;
    float bestErr = 1e9f;
    for (int i = 0; i < kNumNotes; ++i)
    {
        const float e = std::fabs(std::log2(std::max(1e-6f, seconds) / (float)(kNoteQ[i] * quarterSec)));
        if (e < bestErr) { bestErr = e; best = i; }
    }
    return best;
}

// Everything the engine needs, in engine units (the plugin converts parameters).
struct Settings
{
    float levelDb = 0.0f;
    float timeSec = 0.42f;      // ECHO tap spacing
    float repeats = 0.4f;       // 0..1 feedback into the memory
    float reach = 0.35f;        // 0..1 how far back the heads may go (0.5 s .. the whole memory)
    float mix = 0.45f;          // 0..1
    float skip = 0.25f, reverse = 0.2f, stick = 0.1f, loss = 0.3f;   // 0..1
    float sliceSec = 0.25f;     // how long a head plays before it decides again
    float warp = 0.0f;          // 0..1 chance of a speed jump
    float space = 0.25f;        // 0..1 reverb
    float tone = 0.0f;          // -1 dark .. +1 thin
    int mode = kEcho;
    int heads = 3;              // 1..3
    bool spread = true, sync = false, hold = false, engage = true;
    float xyX = 0.5f, xyY = 0.5f, orbit = 0.0f, xyDepth = 1.0f;   // 0..1
    int xyMode = kDrift;
    bool bend = false;
    float bRot = 0.0f, bAddr = 0.0f, bWow = 0.0f, bGhost = 0.0f, bStarve = 0.0f, bCross = 0.0f;   // 0..1
    int bRam = 0;               // 0: 16 bit, 1: 12 bit, 2: 8 bit
    double quarterSec = 0.0;    // > 0 when the MPC's tempo is known
    TwistSettings tw;           // TWISTED, the other side of the pedal (src/twisted.h); off = the stock pedal
};

struct Rng
{
    uint32_t s = 0x9E3779B9u;
    void seed(uint32_t v) { s = v ? v : 0x9E3779B9u; }
    uint32_t next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; }
    float uni() { return (float)(next() >> 8) * (1.0f / 16777216.0f); }   // [0, 1)
    int below(int n) { return n <= 1 ? 0 : (int)(next() % (uint32_t)n); }
};

inline float clamp01(float x) { return x < 0.0f ? 0.0f : (x > 1.0f ? 1.0f : x); }
inline float softClip(float x)   // ~tanh, reaches +-1 at +-3 (Minicosm's)
{
    if (x > 3.0f) return 1.0f;
    if (x < -3.0f) return -1.0f;
    const float x2 = x * x;
    return x * (27.0f + x2) / (27.0f + 9.0f * x2);
}

// What one block's controls work out to after the XY pad, ORBIT and SYNC.
struct Ctl
{
    float skip, reverse, stick, warp, loss, reach01;
    double sliceS, timeS, reachS;   // in frames
    int mode, heads;
    bool spread;
    // SCRUB
    bool scrub;
    double scrubD;     // where X points (delay, frames)
    float scrubRate;   // Y: -2..+2, 0 in the dead zone
};

class Engine
{
public:
    Engine()
    {
        mem_.assign((size_t)kMem * 2, 0);
        loss_.prepare(48000.0);      // allocates: frame order 10 (N = 1024) at every rate, see retune()
        space_.prepare(192000.0f);   // allocates the reverb lines for the highest rate
        rng_.seed(0x51A7E5EDu);
        bendRng_.seed(0xB0B0CAFEu);
        orbRng_.seed(0x0DDBA11u);
        prepare(48000.0f);
    }

    // A new sample rate: numbers only, no allocation (called on the audio thread by the plugin).
    void prepare(float fs)
    {
        fs_ = fs > 1000.0f ? fs : 48000.0f;
        loss_.retune(fs_);
        space_.retune(fs_);
        space_.setMode(2);   // Large Hall
        twisted_.prepare(fs_);
        reset();
    }

    // Clears the processing state, not the memory.
    void reset()
    {
        for (auto& h : head_) h = Head{};
        loss_.reset();
        space_.reset();
        twisted_.reset();
        lpL_ = lpR_ = hpL_ = hpR_ = 0.0f;
        first_ = true;
        orbPh_ = 0.0; orbA_ = 0.5f; orbB_ = orbRng_.uni();
        starveEnv_ = 0.0f; starveGain_ = 1.0f; dropLeft_ = 0;
        rotAcc_ = 0.0f; addrMask_ = 0;
        wowPh_ = 0.0f; wowDrift_ = 0.0f;
        scrubAnchorX_ = -1.0f;
    }

    // Empties the memory too. Cheap: the memory is only marked as old (src/gc_memory.h), so a preset pick may call it.
    void clearMemory()
    {
        mem_.clear(filled_ >= (long long)kMem ? (size_t)kMem * 2 : ((size_t)filled_ + 128) * 2);   // + 128: Bit Rot may run a little past the write head
        filled_ = 0;
        w_ = 0;
    }

    int lossLatency() const { return loss_.latency(); }
    int twistedLatency() const { return twisted_.latency(); }   // extra delay on the wet while TWISTED's CODEC is in
    double memorySeconds() const { return (double)(kMem - kTailGuard) / fs_; }
    static double reachSeconds(float reach01, double fs)
    {
        const double mx = (double)(kMem - kTailGuard) / fs;
        return 0.5 * std::pow(mx / 0.5, (double)clamp01(reach01));
    }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n, const Settings& s)
    {
        mem_.tend();
        if (first_) snap(s);
        for (int off = 0; off < n; off += kSub)
            sub(inL + off, inR + off, outL + off, outR + off, std::min(kSub, n - off), s);
        first_ = false;
    }

    // ---- read-outs for tests ---------------------------------------------------------------------------------
    double headDelay(int h) const
    {
        const Player& p = head_[h].p[head_[h].cur];
        return p.active ? delayOf(p.pos) : -1.0;
    }
    float headRate(int h) const { const Player& p = head_[h].p[head_[h].cur]; return p.active ? p.rate : 0.0f; }
    long long filled() const { return filled_; }

private:
    struct Player
    {
        double pos = 0.0;
        float rate = 1.0f;
        float g = 0.0f, gStep = 0.0f;
        int ramp = 0;
        bool active = false, swap = false;
        float pl = 1.0f, pr = 1.0f;
    };

    struct Head
    {
        Player p[2];
        int cur = 0;
        int left = 0;              // frames until the next decision
        double lastStart = 0.0;    // the previous slice, for STICK
        float lastRate = 1.0f;
        int lastLen = 0;
        int sticks = 0;
        bool has = false;
        float gain = 1.0f;
    };

    // ---- memory ----------------------------------------------------------------------------------------------
    double delayOf(double pos) const
    {
        double d = (double)w_ - pos;
        if (d < 0.0) d += (double)kMem;
        return d;
    }
    double posOf(double delay) const
    {
        double p = (double)w_ - delay;
        while (p < 0.0) p += (double)kMem;
        while (p >= (double)kMem) p -= (double)kMem;
        return p;
    }
    double maxD() const { return std::max(kMinD + 1.0, std::min((double)filled_, (double)kMem - kTailGuard)); }

    static inline float herm(float xm1, float x0, float x1, float x2, float t)
    {
        const float c1 = 0.5f * (x1 - xm1);
        const float c2 = xm1 - 2.5f * x0 + 2.0f * x1 - 0.5f * x2;
        const float c3 = 0.5f * (x2 - xm1) + 1.5f * (x0 - x1);
        return ((c3 * t + c2) * t + c1) * t + x0;
    }

    template <class M> static inline void readAt(const M& m, int i, float t, float& l, float& r)
    {
        const int a = (i - 1) & kMemMask, b = i, c = (i + 1) & kMemMask, d = (i + 2) & kMemMask;
        constexpr float k = 1.0f / 32768.0f;
        l = herm((float)m[2 * a], (float)m[2 * b], (float)m[2 * c], (float)m[2 * d], t) * k;
        r = herm((float)m[2 * a + 1], (float)m[2 * b + 1], (float)m[2 * c + 1], (float)m[2 * d + 1], t) * k;
    }
    GC_COLD void readUnclean(int i, float t, float& l, float& r) const { readAt(mem_, i, t, l, r); }   // the first second or two after a preset pick

    inline void readMem(double pos, float& l, float& r) const
    {
        const double fl = std::floor(pos);
        const float t = (float)(pos - fl);
        const int i = ((int)fl ^ addrMask_) & kMemMask;
        const int16_t* m = mem_.clean();
        if (GC_RARELY(m == nullptr)) readUnclean(i, t, l, r);
        else readAt(m, i, t, l, r);
    }

    // ---- slices ----------------------------------------------------------------------------------------------
    void startSlice(Head& h, double start, float rate, int len, float pan, bool swap, int fade)
    {
        Player& old = h.p[h.cur];
        if (old.active)
        {
            old.gStep = -old.g / (float)fade;
            old.ramp = fade;
        }
        h.cur ^= 1;
        Player& np = h.p[h.cur];
        np.pos = start;
        np.rate = rate;
        np.g = 0.0f;
        np.gStep = 1.0f / (float)fade;
        np.ramp = fade;
        np.active = true;
        np.swap = swap;
        const float a = (clamp01(pan * 0.5f + 0.5f)) * 1.5707963f;
        np.pl = std::cos(a) * 1.41421356f;
        np.pr = std::sin(a) * 1.41421356f;
        np.pl = std::min(1.0f, np.pl);
        np.pr = std::min(1.0f, np.pr);
        h.left = len;
        h.lastStart = start;
        h.lastRate = rate;
        h.lastLen = len;
        h.has = true;
    }

    // Fits a slice that starts `d` frames back and moves at `rate` into the readable part of the memory for its
    // whole length (plus the fade-out), moving the start or shortening the slice. Returns false when it cannot.
    bool fit(double& d, float rate, int& len, int fade, double ws) const
    {
        const double lo = kMinD, hi = maxD();
        if (hi <= lo + 4.0) return false;
        const double v = ws - (double)rate;   // the delay changes by v per frame
        for (int tries = 0; tries < 6; ++tries)
        {
            const double span = v * (double)(len + fade);
            const double endD = d + span;
            if (d >= lo && d <= hi && endD >= lo && endD <= hi) return true;
            if (v < 0.0) d = std::min(hi, std::max(d, lo - span));     // moving toward now: start further back
            else         d = std::max(lo, std::min(d, hi - span));     // moving into the past: start nearer now
            const double e2 = d + v * (double)(len + fade);
            if (d >= lo && d <= hi && e2 >= lo && e2 <= hi) return true;
            len = std::max(fade * 2, len / 2);
        }
        return false;
    }

    double randomDelay(const Ctl& c)
    {
        const double hi = std::min(c.reachS, maxD());
        const double lo = std::min(hi, kMinD + 0.03 * fs_);
        const float u = rng_.uni();
        return lo + (hi - lo) * (double)(u * std::sqrt(u));   // a little more often recent than old
    }

    float headPan(int idx, const Ctl& c)
    {
        if (!c.spread) return 0.0f;
        static const float echoPan[kHeads] = { 0.0f, -0.6f, 0.6f };
        static const float wanderPan[kHeads] = { -0.2f, 0.65f, -0.65f };
        if (c.mode == kScatter) return rng_.uni() * 1.6f - 0.8f;
        return c.mode == kEcho ? echoPan[idx] : wanderPan[idx];
    }

    void decide(int idx, const Ctl& c, const Settings& s, double ws)
    {
        Head& h = head_[idx];
        Player& cur = h.p[h.cur];
        const int minLen = std::max(96, (int)(0.012 * fs_));
        const int fadeMax = std::max(24, (int)(0.008 * fs_));

        // SCRUB: head 1 is under your finger
        if (idx == 0 && c.scrub)
        {
            int len = std::max(minLen, (int)(0.09 * fs_));
            const int fade = std::min(fadeMax, std::max(24, len / 4));
            if (c.scrubRate == 0.0f)
            {
                double d = c.scrubD;   // frozen: a short loop at the spot X points to
                if (fit(d, 1.0f, len, fade, ws)) startSlice(h, posOf(d), 1.0f, len, headPan(idx, c), false, fade);
                else h.left = len;
                return;
            }
            double d = cur.active ? delayOf(cur.pos) : c.scrubD;
            int l2 = len;
            double d2 = d;
            if (cur.active && fit(d2, c.scrubRate, l2, fade, ws) && std::fabs(d2 - d) < 1.0)
            {
                cur.rate = c.scrubRate;   // keep playing from here at the new speed: a tape under your hand
                h.left = len;
                return;
            }
            d = c.scrubD;
            if (fit(d, c.scrubRate, len, fade, ws)) startSlice(h, posOf(d), c.scrubRate, len, headPan(idx, c), false, fade);
            else h.left = len;
            return;
        }

        // slice length
        double lenD = c.sliceS;
        if (c.mode == kWander) lenD *= 0.75 + 0.5 * (double)rng_.uni();
        else if (c.mode == kScatter) lenD *= 0.35 * (0.5 + (double)rng_.uni());
        int len = std::max(minLen, (int)std::min(lenD, 8.0 * fs_));
        int fade = std::min(fadeMax, std::max(24, len / 4));

        // STICK: play the previous slice again (and sometimes half of it: a ratchet)
        if (h.has && h.sticks < 24 && rng_.uni() < c.stick)
        {
            int l2 = h.lastLen;
            if (rng_.uni() < 0.4f && l2 / 2 >= minLen) l2 /= 2;
            const int f2 = std::min(fadeMax, std::max(24, l2 / 4));
            double d = delayOf(h.lastStart);
            const double want = d;
            if (fit(d, h.lastRate, l2, f2, ws) && std::fabs(d - want) < 1.0)
            {
                ++h.sticks;
                startSlice(h, h.lastStart, h.lastRate, l2, cur.active ? panOf(cur) : headPan(idx, c), cur.swap, f2);
                return;
            }
        }
        h.sticks = 0;

        // where the head goes by default
        bool jumped = false;
        double d;
        if (c.mode == kEcho)
        {
            static const float tapMul[kHeads] = { 1.0f, 2.0f, 3.0f };
            d = std::max(kMinD, c.timeS * tapMul[idx] - (double)loss_.latency());
        }
        else if (c.mode == kWander && cur.active)
            d = delayOf(cur.pos);
        else
        {
            d = randomDelay(c);
            jumped = true;
        }
        // SKIP: somewhere else in the memory
        if (rng_.uni() < c.skip) { d = randomDelay(c); jumped = true; }
        // REVERSE and WARP
        float rate = rng_.uni() < c.reverse ? -1.0f : 1.0f;
        if (rng_.uni() < c.warp)
        {
            static const float warps[5] = { 0.5f, 2.0f, 0.6674199f, 1.4983071f, 0.5f };
            rate *= warps[rng_.below(5)];
        }
        bool swap = false;
        float pan = headPan(idx, c);

        // BENT: Cross (land where another head is), Addr Jump (a power-of-two block away)
        if (s.bend)
        {
            if (s.bCross > 0.0f && bendRng_.uni() < s.bCross * 0.5f)
            {
                const int other = (idx + 1 + bendRng_.below(kHeads - 1)) % kHeads;
                const Player& op = head_[other].p[head_[other].cur];
                if (op.active && other < c.heads)
                {
                    d = delayOf(op.pos) + (0.01 + 0.07 * (double)bendRng_.uni()) * fs_;
                    jumped = true;
                }
                swap = bendRng_.uni() < s.bCross * 0.6f;
            }
            if (s.bAddr > 0.0f && bendRng_.uni() < s.bAddr * 0.6f)
            {
                const int bit = 9 + bendRng_.below(12);
                const double p = posOf(d);
                const double frac = p - std::floor(p);
                const double q = (double)(((int)std::floor(p) ^ (1 << bit)) & kMemMask) + frac;
                d = delayOf(q);
                jumped = true;
            }
        }

        // just keep going? (no crossfade: an ECHO tap with nothing happening is a plain delay line)
        if (!jumped && cur.active && cur.rate == rate && !swap)
        {
            const double dc = delayOf(cur.pos);
            double d2 = dc;
            int l2 = len;
            if (std::fabs(dc - d) < 1.0 && fit(d2, rate, l2, fade, ws) && std::fabs(d2 - dc) < 1.0)
            {
                h.left = l2;
                h.lastStart = cur.pos;
                h.lastRate = rate;
                h.lastLen = l2;
                return;
            }
        }
        if (!fit(d, rate, len, fade, ws))
        {
            h.left = len;   // the memory is still (nearly) empty: wait
            return;
        }
        fade = std::min(fade, std::max(24, len / 4));
        startSlice(h, posOf(d), rate, len, pan, swap, fade);
    }

    static float panOf(const Player& p) { return (std::atan2(p.pr, p.pl) / 1.5707963f) * 2.0f - 1.0f; }

    // ---- controls --------------------------------------------------------------------------------------------
    void snap(const Settings& s)
    {
        mixS_ = s.mix; levelS_ = std::pow(10.0f, s.levelDb * 0.05f); toneS_ = s.tone; spaceS_ = s.space;
        engS_ = s.engage ? 1.0f : 0.0f;
        xS_ = s.xyX; yS_ = s.xyY;
        lossS_ = s.loss;
    }

    static float glide(float cur, float target, float k) { return cur + (target - cur) * k; }

    Ctl controls(const Settings& s, int n)
    {
        Ctl c{};
        const float k = std::min(1.0f, (float)n / (0.06f * fs_));   // ~60 ms puck glide
        xS_ = glide(xS_, s.xyX, k);
        yS_ = glide(yS_, s.xyY, k);
        float x = xS_, y = yS_;

        // ORBIT: the XY point circles where you left it (MoodRing's smooth-random shape on X, a sine on Y)
        if (s.orbit > 0.0f)
        {
            const double period = 16.0 * std::pow(1.0 / 40.0, (double)s.orbit);   // 16 s .. 0.4 s
            orbPh_ += (double)n / (double)fs_ / period;
            while (orbPh_ >= 1.0) { orbPh_ -= 1.0; orbA_ = orbB_; orbB_ = orbRng_.uni(); }
            const float ph = (float)orbPh_;
            const float rx = orbA_ + (orbB_ - orbA_) * (0.5f - 0.5f * std::cos(3.14159265f * ph));
            const float ry = 0.5f + 0.5f * std::sin(6.2831853f * ph);
            const float amp = 0.3f + 0.25f * s.orbit;
            x = clamp01(x + amp * (rx - 0.5f) * 2.0f * 0.5f);
            y = clamp01(y + amp * (ry - 0.5f) * 2.0f * 0.5f);
        }
        orbX_ = x; orbY_ = y;

        c.skip = s.skip; c.reverse = s.reverse; c.stick = s.stick; c.warp = s.warp; c.loss = s.loss;
        c.reach01 = s.reach;
        double sliceSec = s.sliceSec;
        c.mode = s.mode; c.heads = std::clamp(s.heads, 1, kHeads); c.spread = s.spread;
        c.scrub = false; c.scrubRate = 0.0f;
        const float dep = clamp01(s.xyDepth);

        if (s.xyMode == kDrift)
        {
            // X: back in time (the heads reach further), Y: chaos (more skipping, reversing, sticking, loss)
            const float dx = (x - 0.5f) * 2.0f * dep, dy = (y - 0.5f) * 2.0f * dep;
            c.reach01 = clamp01(c.reach01 + 0.5f * dx);
            c.skip = clamp01(c.skip + 0.5f * dy);
            c.reverse = clamp01(c.reverse + 0.35f * dy);
            c.stick = clamp01(c.stick + 0.3f * dy);
            c.warp = clamp01(c.warp + 0.3f * std::max(0.0f, dy));
            c.loss = clamp01(c.loss + 0.4f * dy);
        }
        else if (s.xyMode == kTangle)
        {
            // X: slice size (left long, right tiny: with STICK that is a ratchet), Y: direction (up all backwards)
            sliceSec *= std::exp2((0.5 - (double)x) * 2.0 * (double)dep * 3.0);
            const float dy = (y - 0.5f) * 2.0f;
            c.reverse = clamp01(c.reverse + (dy > 0.0f ? (1.0f - c.reverse) : -c.reverse) * std::fabs(dy) * dep);
            c.stick = clamp01(c.stick + 0.3f * dep * x);
        }
        else
        {
            // SCRUB: X = where head 1 reads (left: just now, right: as far back as REACH), Y = its speed
            c.scrub = true;
            const float sp = (y - 0.5f) * 2.0f * (0.25f + 1.75f * dep);
            c.scrubRate = std::fabs(sp) < 0.06f ? 0.0f : sp;
        }

        c.reachS = reachSeconds(c.reach01, fs_) * fs_;
        double timeSec = s.timeSec;
        if (s.sync && s.quarterSec > 0.0)
        {
            timeSec = kNoteQ[nearestNote((float)timeSec, s.quarterSec)] * s.quarterSec;
            sliceSec = kNoteQ[nearestNote((float)sliceSec, s.quarterSec)] * s.quarterSec;
        }
        c.timeS = timeSec * fs_;
        c.sliceS = sliceSec * fs_;
        if (c.scrub)
        {
            const double lo = kMinD, hi = std::min(c.reachS, maxD());
            c.scrubD = lo + (std::max(lo, hi) - lo) * (double)x;
            if (std::fabs(x - scrubAnchorX_) > 0.01f || scrubAnchorX_ < 0.0f)
            {
                scrubAnchorX_ = x;
                scrubAnchor_ = posOf(c.scrubD);
                head_[0].left = 0;   // move now
            }
            else
                c.scrubD = delayOf(scrubAnchor_);
        }
        else
            scrubAnchorX_ = -1.0f;
        return c;
    }

    // ---- one sub-block ---------------------------------------------------------------------------------------
    void sub(const float* inL, const float* inR, float* outL, float* outR, int n, const Settings& s)
    {
        const double ws = s.hold ? 0.0 : 1.0;
        const Ctl c = controls(s, n);

        // head gains: ECHO taps fade away, the others share evenly
        static const float echoGain[kHeads] = { 1.0f, 0.7f, 0.5f };
        float g2 = 0.0f;
        for (int i = 0; i < kHeads; ++i)
        {
            head_[i].gain = i < c.heads ? (c.mode == kEcho ? echoGain[i] : 1.0f) : 0.0f;
            g2 += head_[i].gain * head_[i].gain;
        }
        const float norm = 1.0f / std::sqrt(std::max(1.0f, g2));

        // BENT per-block state
        float wowMul0 = 1.0f, wowMul1 = 1.0f;
        if (s.bend)
        {
            addrMask_ = 0;
            if (s.bAddr > 0.5f && bendRng_.uni() < (s.bAddr - 0.5f) * 1.2f) addrMask_ = 1 << (5 + bendRng_.below(9));
            if (s.bWow > 0.0f)
            {
                const float w0 = wowPh_;
                wowPh_ += 6.2831853f * 0.6f * (float)n / fs_;
                if (wowPh_ > 6.2831853f) wowPh_ -= 6.2831853f;
                wowDrift_ += (bendRng_.uni() - 0.5f) * 0.08f - wowDrift_ * 0.01f;
                wowMul0 = 1.0f + s.bWow * (0.025f * std::sin(w0) + 0.03f * wowDrift_);
                wowMul1 = 1.0f + s.bWow * (0.025f * std::sin(wowPh_) + 0.03f * wowDrift_);
            }
            if (s.bRot > 0.0f) rot(s, c, n);
        }
        else
            addrMask_ = 0;

        // guard: a head about to run into the write head or off the end of the memory decides early
        for (int i = 0; i < c.heads; ++i)
        {
            Head& h = head_[i];
            const Player& p = h.p[h.cur];
            if (!p.active) continue;
            const double d = delayOf(p.pos);
            const double v = (ws - (double)p.rate) * (double)(2 * kSub);
            if (d + std::min(0.0, v) < kMinD || d + std::max(0.0, v) > maxD()) h.left = 0;
        }

        // read the heads
        float wl[kSub], wr[kSub];
        double dsum = 0.0, gsum = 0.0;
        for (int i = 0; i < n; ++i)
        {
            const float wm = wowMul0 + (wowMul1 - wowMul0) * ((float)i / (float)n);
            float sl = 0.0f, sr = 0.0f;
            for (int hi = 0; hi < kHeads; ++hi)
            {
                Head& h = head_[hi];
                if (hi < c.heads && h.left <= 0) decide(hi, c, s, ws);
                --h.left;
                const float hg = h.gain;
                for (int k = 0; k < 2; ++k)
                {
                    Player& p = h.p[k];
                    if (!p.active) continue;
                    float l, r;
                    readMem(p.pos, l, r);
                    if (p.swap) std::swap(l, r);
                    const float g = p.g * hg;
                    sl += l * p.pl * g;
                    sr += r * p.pr * g;
                    p.pos += (double)(p.rate * wm);
                    if (p.pos >= (double)kMem) p.pos -= (double)kMem;
                    else if (p.pos < 0.0) p.pos += (double)kMem;
                    if (p.ramp > 0)
                    {
                        p.g += p.gStep;
                        if (--p.ramp == 0)
                        {
                            if (p.gStep < 0.0f) { p.active = false; p.g = 0.0f; }
                            else p.g = 1.0f;
                        }
                    }
                }
                if (hi >= c.heads && h.p[h.cur].active && h.p[h.cur].ramp == 0)
                {
                    // a head that was switched off fades out
                    Player& p = h.p[h.cur];
                    p.gStep = -p.g / 256.0f;
                    p.ramp = 256;
                }
            }
            wl[i] = sl * norm;
            wr[i] = sr * norm;
        }
        for (int hi = 0; hi < c.heads; ++hi)
        {
            const Player& p = head_[hi].p[head_[hi].cur];
            if (p.active) { dsum += delayOf(p.pos) * (double)head_[hi].gain; gsum += head_[hi].gain; }
        }

        // TONE: dark (low-pass) .. thin (high-pass), inside the loop so every repeat gets darker / thinner
        toneS_ = glide(toneS_, s.tone, std::min(1.0f, (float)n / (0.05f * fs_)));
        const float t = toneS_;
        const float fcLp = t < 0.0f ? 18000.0f * std::pow(700.0f / 18000.0f, -t) : 20000.0f;
        const float fcHp = t > 0.0f ? 20.0f + 1200.0f * t * t : 20.0f;
        const float aLp = 1.0f - std::exp(-6.2831853f * std::min(fcLp, 0.45f * fs_) / fs_);
        const float aHp = 1.0f - std::exp(-6.2831853f * fcHp / fs_);
        for (int i = 0; i < n; ++i)
        {
            lpL_ += aLp * (wl[i] - lpL_);
            lpR_ += aLp * (wr[i] - lpR_);
            hpL_ += aHp * (lpL_ - hpL_);
            hpR_ += aHp * (lpR_ - hpR_);
            wl[i] = lpL_ - hpL_;
            wr[i] = lpR_ - hpR_;
        }
        if (std::fabs(lpL_) < 1e-20f) lpL_ = 0.0f;
        if (std::fabs(lpR_) < 1e-20f) lpR_ = 0.0f;
        if (std::fabs(hpL_) < 1e-20f) hpL_ = 0.0f;
        if (std::fabs(hpR_) < 1e-20f) hpR_ = 0.0f;

        // LOSS: deeper the older the memories the heads are reading
        const double meanD = gsum > 0.0 ? dsum / gsum : 0.0;
        const float age = (float)std::sqrt(std::min(1.0, meanD / std::max(1.0, reachSeconds(1.0f, fs_) * fs_ * 0.25)));
        const float lossTarget = clamp01(c.loss * (0.45f + 0.55f * age));
        lossS_ = glide(lossS_, lossTarget, std::min(1.0f, (float)n / (0.1f * fs_)));
        lh::SpectralParams sp;
        sp.loss = lossS_;
        sp.speed = 0.45f + 0.3f * c.stick;
        sp.mode = 1;
        sp.packets = lossS_ > 0.75f ? 2 : 1;
        sp.weighting = 1;
        sp.autoGain = 0.5f;
        loss_.process(wl, wr, n, sp);

        // BENT: Starve (the wet sags with its own level, then drops out)
        if (s.bend && s.bStarve > 0.0f)
        {
            const float rel = 1.0f - std::exp(-1.0f / (0.08f * fs_));
            if (dropLeft_ <= 0 && bendRng_.uni() < s.bStarve * s.bStarve * 0.08f)
                dropLeft_ = (int)((0.004 + 0.03 * bendRng_.uni()) * fs_);
            for (int i = 0; i < n; ++i)
            {
                const float a = std::max(std::fabs(wl[i]), std::fabs(wr[i]));
                starveEnv_ = a > starveEnv_ ? a : starveEnv_ + rel * (a - starveEnv_);
                float target = 1.0f - s.bStarve * std::min(1.0f, starveEnv_ * 2.5f) * 0.85f;
                if (dropLeft_ > 0) { target = 0.0f; --dropLeft_; }
                starveGain_ += 0.01f * (target - starveGain_);
                wl[i] *= starveGain_;
                wr[i] *= starveGain_;
            }
        }

        // write: the input and the repeats into the memory (unless HOLD)
        const float fb = std::min(1.0f, s.repeats) * 0.98f;
        const int bits = s.bend ? (s.bRam == 2 ? 8 : (s.bRam == 1 ? 12 : 16)) : 16;
        const int16_t qmask = (int16_t)(bits >= 16 ? -1 : ~((1 << (16 - bits)) - 1));
        const float ghost = s.bend ? s.bGhost * 0.85f : 0.0f;
        const auto record = [&](auto&& at, auto&& put)
        {
            for (int i = 0; i < n; ++i)
            {
                float xl = inL[i] + wl[i] * fb;
                float xr = inR[i] + wr[i] * fb;
                if (ghost > 0.0f)
                {
                    xl += ghost * (float)at(2 * w_) * (1.0f / 32768.0f);
                    xr += ghost * (float)at(2 * w_ + 1) * (1.0f / 32768.0f);
                }
                xl = softClip(xl) * 32767.0f;
                xr = softClip(xr) * 32767.0f;
                put(2 * w_, (int16_t)((int)std::lrint(xl) & qmask));
                put(2 * w_ + 1, (int16_t)((int)std::lrint(xr) & qmask));
                w_ = (w_ + 1) & kMemMask;
            }
        };
        if (!s.hold)
        {
            if (int16_t* m = mem_.clean()) record([m](int i) { return m[i]; }, [m](int i, int16_t v) { m[i] = v; });
            else record([this](int i) { return mem_[(size_t)i]; }, [this](int i, int16_t v) { mem_.put((size_t)i, v); });
            filled_ = std::min<long long>((long long)kMem, filled_ + n);
        }

        // SPACE (after the feedback tap: the reverb does not pile up in the memory).
        // TWISTED grows over the wet from here on (src/twisted.h): CRUSH and CODEC before the hall, a filter set
        // on the hall's own return, SHARP / GLASS on the sum. With TWISTED off the original path runs, bit for bit.
        spaceS_ = glide(spaceS_, s.space, std::min(1.0f, (float)n / (0.05f * fs_)));
        if (twisted_.active(s.tw))
        {
            float rl[kSub], rr[kSub];
            twisted_.texture(wl, wr, n, s.tw);
            space_.process(wl, wr, n, spaceS_ * 0.65f, rl, rr);
            twisted_.ret(rl, rr, n, s.tw);
            for (int i = 0; i < n; ++i) { wl[i] += rl[i]; wr[i] += rr[i]; }
            twisted_.edge(wl, wr, n, s.tw);
        }
        else
            space_.process(wl, wr, n, spaceS_ * 0.65f);

        // MIX, LEVEL, ENGAGE (Engage off for good = the input, bit for bit)
        const float kk = std::min(1.0f, (float)n / (0.03f * fs_));
        const float mix0 = mixS_, lev0 = levelS_;
        mixS_ = glide(mixS_, s.mix, kk);
        levelS_ = glide(levelS_, std::pow(10.0f, s.levelDb * 0.05f), kk);
        const float engT = s.engage ? 1.0f : 0.0f;
        const float engStep = 1.0f / (0.01f * fs_);
        for (int i = 0; i < n; ++i)
        {
            const float u = (float)(i + 1) / (float)n;
            const float m_ = mix0 + (mixS_ - mix0) * u;
            const float lv = lev0 + (levelS_ - lev0) * u;
            const float dryG = m_ < 0.5f ? 1.0f : 2.0f * (1.0f - m_);
            const float wetG = m_ > 0.5f ? 1.0f : 2.0f * m_;
            if (engS_ < engT) engS_ = std::min(engT, engS_ + engStep);
            else if (engS_ > engT) engS_ = std::max(engT, engS_ - engStep);
            const float el = (inL[i] * dryG + wl[i] * wetG) * lv;
            const float er = (inR[i] * dryG + wr[i] * wetG) * lv;
            if (engS_ <= 0.0f) { outL[i] = inL[i]; outR[i] = inR[i]; }
            else if (engS_ >= 1.0f) { outL[i] = el; outR[i] = er; }
            else { outL[i] = inL[i] + (el - inL[i]) * engS_; outR[i] = inR[i] + (er - inR[i]) * engS_; }
        }
    }

    // BENT: Bit Rot. Random bits flip in the part of the memory the heads can reach.
    void rot(const Settings& s, const Ctl& c, int n)
    {
        rotAcc_ += s.bRot * s.bRot * 600.0f * (float)n / fs_;
        const double span = std::min(c.reachS, maxD());
        if (span <= kMinD) { rotAcc_ = 0.0f; return; }
        while (rotAcc_ >= 1.0f)
        {
            rotAcc_ -= 1.0f;
            const double d = kMinD + (span - kMinD) * (double)bendRng_.uni();
            const int idx = ((int)posOf(d) & kMemMask) * 2 + bendRng_.below(2);
            const int bit = 4 + bendRng_.below(10);
            const int len = 1 + bendRng_.below(64);   // a little run of damaged words
            for (int j = 0; j < len; ++j)
            {
                const int q = (idx + 2 * j) % (2 * kMem);
                mem_.put((size_t)q, (int16_t)(mem_[(size_t)q] ^ (int16_t)(1 << bit)));
            }
        }
    }

    gc::Memory<int16_t, 11> mem_;      // 1024 stereo frames a piece
    int w_ = 0;
    long long filled_ = 0;
    float fs_ = 48000.0f;
    Head head_[kHeads];
    lh::SpectralEngine loss_;
    mz::Reverb space_;
    Twisted twisted_;
    Rng rng_, bendRng_, orbRng_;
    bool first_ = true;
    float mixS_ = 0.45f, levelS_ = 1.0f, toneS_ = 0.0f, spaceS_ = 0.25f, engS_ = 1.0f, lossS_ = 0.3f;
    float xS_ = 0.5f, yS_ = 0.5f, orbX_ = 0.5f, orbY_ = 0.5f;
    double orbPh_ = 0.0;
    float orbA_ = 0.5f, orbB_ = 0.5f;
    float lpL_ = 0.0f, lpR_ = 0.0f, hpL_ = 0.0f, hpR_ = 0.0f;
    float scrubAnchorX_ = -1.0f;
    double scrubAnchor_ = 0.0;
    // BENT
    float starveEnv_ = 0.0f, starveGain_ = 1.0f;
    int dropLeft_ = 0;
    float rotAcc_ = 0.0f;
    int addrMask_ = 0;
    float wowPh_ = 0.0f, wowDrift_ = 0.0f;

public:
    float orbitX() const { return orbX_; }
    float orbitY() const { return orbY_; }
};

}  // namespace habits
