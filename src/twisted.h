// twisted.h - Lost Habits' other side: TWISTED. Odd things done to the wet signal on its way back out.
//
// SPDX-License-Identifier: MIT
//
// "Twisted is the growth taking over old infrastructure. New sound comes from the lost overgrown."
// Everything here sits AFTER the feedback tap, so none of it piles up in the memory: the pedal's echoes stay what
// they were, and Twisted is what has grown over them by the time they reach you.
//
//   heads ─> TONE ─> LOSS ─┬─> CRUSH ─> CODEC ─┬──────────────────────────── (+) ─> SHARP / GLASS ─> wet
//        (repeats tap) <───┘                    └─> SPACE reverb ─> RETURN ───┘
//                                                   LO CUT / HI CUT / RESO / SWAY (the reverb's wet only)
//
//   CRUSH   one knob, two kinds of damage that belong together: the sample rate falls (48 kHz .. about 2 kHz, plain
//           hold, so it aliases like an old sampler) and the word length shrinks (16 .. 4 bits).
//   CODEC   a second copy of The Lost Hertz's spectral engine, on the wet only and at full depth whatever the age
//           of the memory (the pedal's own LOSS is scaled down for young echoes, which is why it is subtle). Up to
//           about 45 % it is a starved bitrate: holes, swirl, smear. Then packets stick (45-75 %), then they drop and
//           the band narrows to a telephone's (75-100 %). Costs 1024 samples of delay on the wet while it is in.
//   RETURN  a filter set on the reverb's wet alone (the echoes pass round it): LO CUT and HI CUT (12 dB/oct, state
//           variable), RESO sharpens both corners until they whistle, SWAY lets a slow wind push the two corners
//           toward each other and apart again.
//   SHARP   makes the wet texturally sharp, three things on one knob: the top band (above about 2.8 kHz) is lifted,
//           its transients are pushed forward, and an octave-up "glass" layer is made from it by rectifying. Past
//           half way two tuned comb resonators start to ring on those transients.
//   GLASS   the note those resonators are tuned to (C4 .. C8, in semitones; the second one sits a fifth above).
//
// TWISTED off: none of this runs and the engine takes its original path, bit for bit.
// Realtime: every buffer is allocated in the constructor; prepare() only recomputes numbers.

#pragma once

#include "lh/SpectralEngine.h"

#include <algorithm>
#include <cmath>
#include <cstring>

namespace habits {

struct TwistSettings
{
    bool on = false;
    float loCutHz = 180.0f;     // 20 .. 2000
    float hiCutHz = 7000.0f;    // 400 .. 20000
    float reso = 0.25f;         // 0..1
    float sway = 0.3f;          // 0..1
    float codec = 0.4f;         // 0..1
    float crush = 0.15f;        // 0..1
    float sharp = 0.45f;        // 0..1
    int glass = 24;             // semitones above C4 (0 .. 48)
};

constexpr int kGlassSteps = 48;
inline float glassHz(int semis)
{
    return 261.6256f * std::exp2((float)std::clamp(semis, 0, kGlassSteps) / 12.0f);
}

class Twisted
{
public:
    static constexpr int kMaxBlock = 32;      // the engine's sub-block
    static constexpr int kComb = 4096;        // comb memory (frames), enough for C4 at 192 kHz with room to spare

    Twisted()
    {
        codec_.prepare(48000.0);              // allocates (frame 1024 at every rate, like the pedal's LOSS)
        prepare(48000.0f);
    }

    void prepare(float fs)
    {
        fs_ = fs > 1000.0f ? fs : 48000.0f;
        codec_.retune(fs_);
        reset();
    }

    void reset()
    {
        codec_.reset();
        codecIn_ = false; codecMix_ = 0.0f;
        crushS_ = codecS_ = sharpS_ = 0.0f;
        retMix_ = 0.0f;
        loS_ = 20.0f; hiS_ = 20000.0f; resoS_ = 0.0f;
        first_ = true;
        holdL_ = holdR_ = 0.0f; holdPh_ = 1.0f;
        for (auto& f : svf_) f = Svf{};
        for (auto& f : hp_) f = Svf{};
        envFast_ = envSlow_ = 0.0f;
        rectDc_[0] = rectDc_[1] = 0.0f;
        airHp_[0] = airHp_[1] = 0.0f;
        std::memset(comb_, 0, sizeof comb_);
        combW_ = 0;
        combBusy_ = false;
        combLp_[0] = combLp_[1] = combLp_[2] = combLp_[3] = 0.0f;
        glassS_ = -1.0f;
        swayPh_[0] = 0.0f; swayPh_[1] = 1.7f;
    }

    // True while TWISTED is on or still fading out: the engine then routes the wet through here.
    bool active(const TwistSettings& t) const
    {
        return t.on || retMix_ > 0.0f || codecMix_ > 0.0f || crushS_ > kOff || sharpS_ > kOff;
    }

    // Extra delay on the wet right now (frames): the codec's frame while it is in.
    int latency() const { return codecIn_ ? codec_.latency() : 0; }

    // ---- stage 1: CRUSH, CODEC (before the reverb, so the hall is made of the damaged sound) -----------------
    void texture(float* l, float* r, int n, const TwistSettings& t)
    {
        const float k = glideK(n, 0.04f);
        if (first_) snap(t);
        crushS_ += ((t.on ? clamp01(t.crush) : 0.0f) - crushS_) * k;
        codecS_ += ((t.on ? clamp01(t.codec) : 0.0f) - codecS_) * k;

        // CRUSH
        if (crushS_ > kOff)
        {
            const float c = crushS_;
            const float rate = std::min(1.0f, 48000.0f * std::exp2(-4.6f * c) / fs_);   // fraction of fs kept
            const float levels = std::exp2(15.0f - 12.0f * c);                          // half-scale steps
            const float inv = 1.0f / levels;
            for (int i = 0; i < n; ++i)
            {
                holdPh_ += rate;
                if (holdPh_ >= 1.0f)
                {
                    holdPh_ -= 1.0f;
                    // cut toward zero: silence in stays silence out
                    holdL_ = (float)(int)(l[i] * levels) * inv;
                    holdR_ = (float)(int)(r[i] * levels) * inv;
                }
                l[i] = holdL_;
                r[i] = holdR_;
            }
        }
        else
        {
            crushS_ = t.on && t.crush > 0.0f ? crushS_ : 0.0f;
            holdPh_ = 1.0f;
        }

        // CODEC
        const bool want = codecS_ > 0.004f;
        if (want && !codecIn_) { codec_.reset(); codecIn_ = true; }
        if (codecIn_)
        {
            float dl[kMaxBlock], dr[kMaxBlock];
            std::memcpy(dl, l, sizeof(float) * (size_t)n);
            std::memcpy(dr, r, sizeof(float) * (size_t)n);
            const float c = codecS_;
            lh::SpectralParams sp;
            sp.loss = std::pow(clamp01(c), 0.4f);
            sp.speed = 0.30f + 0.55f * c;
            sp.mode = 1;
            sp.packets = c < 0.45f ? 1 : (c < 0.75f ? 0 : 2);
            sp.weighting = 1;
            sp.autoGain = 0.6f;
            sp.spread = true;
            // the band narrows toward a telephone's in the top half (steps of 1 %, so the table is not rebuilt
            // on every block while the knob glides)
            const float fq = std::floor(c * 100.0f + 0.5f) * 0.01f;
            sp.filter = 0.4f * fq * std::sqrt(fq);
            sp.freqHz = 1500.0f;
            sp.slope = 1;
            codec_.process(l, r, n, sp);
            const float step = 1.0f / (0.02f * fs_);
            const float target = want ? 1.0f : 0.0f;
            for (int i = 0; i < n; ++i)
            {
                if (codecMix_ < target) codecMix_ = std::min(target, codecMix_ + step);
                else if (codecMix_ > target) codecMix_ = std::max(target, codecMix_ - step);
                l[i] = dl[i] + (l[i] - dl[i]) * codecMix_;
                r[i] = dr[i] + (r[i] - dr[i]) * codecMix_;
            }
            if (!want && codecMix_ <= 0.0f) { codecIn_ = false; codecS_ = 0.0f; }
        }
    }

    // ---- stage 2: RETURN, the filter set on the reverb's wet (rl / rr hold only the reverb) --------------------
    void ret(float* rl, float* rr, int n, const TwistSettings& t)
    {
        const float k = glideK(n, 0.05f);
        loS_ += (clampf(t.loCutHz, 20.0f, 2000.0f) - loS_) * k;
        hiS_ += (clampf(t.hiCutHz, 400.0f, 20000.0f) - hiS_) * k;
        resoS_ += (clamp01(t.reso) - resoS_) * k;

        // SWAY: two slow winds that never line up push the corners together and let them go again
        const float sway = clamp01(t.sway);
        const float dt = (float)n / fs_;
        swayPh_[0] += 6.2831853f * 0.11f * dt;
        swayPh_[1] += 6.2831853f * 0.173f * dt;
        if (swayPh_[0] > 6.2831853f) swayPh_[0] -= 6.2831853f;
        if (swayPh_[1] > 6.2831853f) swayPh_[1] -= 6.2831853f;
        const float gust = 0.5f + 0.25f * (std::sin(swayPh_[0]) + std::sin(swayPh_[1]));   // 0..1
        const float lo = std::min(4000.0f, loS_ * std::exp2(sway * 2.2f * gust));
        const float hi = std::max(lo * 1.1f, hiS_ * std::exp2(-sway * 2.6f * gust));

        const float q = 0.7071f * std::pow(12.0f, resoS_);       // 0.71 .. 8.5
        const float kq = 1.0f / q;
        const float trim = std::pow(0.7071f / q, 0.35f);         // keeps a whistling corner from getting loud
        const float gLo = std::tan(3.14159265f * std::min(lo, 0.45f * fs_) / fs_);
        const float gHi = std::tan(3.14159265f * std::min(hi, 0.45f * fs_) / fs_);
        const float step = 1.0f / (0.02f * fs_);
        const float target = t.on ? 1.0f : 0.0f;
        for (int i = 0; i < n; ++i)
        {
            if (retMix_ < target) retMix_ = std::min(target, retMix_ + step);
            else if (retMix_ > target) retMix_ = std::max(target, retMix_ - step);
            float yl = svf_[0].hp(rl[i], gLo, kq);
            float yr = svf_[1].hp(rr[i], gLo, kq);
            yl = svf_[2].lp(yl, gHi, kq) * trim;
            yr = svf_[3].lp(yr, gHi, kq) * trim;
            rl[i] += (yl - rl[i]) * retMix_;
            rr[i] += (yr - rr[i]) * retMix_;
        }
        for (auto& f : svf_) f.flush();
    }

    // ---- stage 3: SHARP and GLASS on the whole wet ------------------------------------------------------------
    void edge(float* l, float* r, int n, const TwistSettings& t)
    {
        sharpS_ += ((t.on ? clamp01(t.sharp) : 0.0f) - sharpS_) * glideK(n, 0.04f);
        if (sharpS_ <= kOff)
        {
            if (!(t.on && t.sharp > 0.0f)) sharpS_ = 0.0f;
            return;
        }
        const float s = sharpS_;
        const float gHp = std::tan(3.14159265f * std::min(2800.0f, 0.4f * fs_) / fs_);
        const float aFast = 1.0f - std::exp(-1.0f / (0.0006f * fs_));
        const float aSlow = 1.0f - std::exp(-1.0f / (0.018f * fs_));
        const float aDc = 1.0f - std::exp(-6.2831853f * 400.0f / fs_);
        const float aAir = 1.0f - std::exp(-6.2831853f * std::min(5000.0f, 0.4f * fs_) / fs_);
        const float aCombLp = 1.0f - std::exp(-6.2831853f * std::min(12000.0f, 0.42f * fs_) / fs_);

        // GLASS: the resonators glide to the new note
        const float hz = glassHz(t.glass);
        if (glassS_ < 0.0f) glassS_ = hz;
        glassS_ += (hz - glassS_) * glideK(n, 0.03f);
        // the loop's low-pass delays it by (1 - a) / a frames: taken off, so the resonators ring in tune
        const float d0 = std::max(4.0f, std::min((float)(kComb - 4), fs_ / glassS_) - (1.0f - aCombLp) / aCombLp);
        const float dl_[4] = { d0, d0 * 1.006f, d0 / 1.4983f, d0 / 1.4983f * 0.994f };   // L, R, a fifth up L, R
        const float ring = clamp01((s - 0.5f) * 2.0f);
        const float combIn = ring * ring * 0.3f;
        const float fb = 0.80f + 0.13f * ring;
        float combPk = 0.0f;
        const float lift = 1.1f * s;
        const float glass = 0.9f * s * s;
        const float trim = 1.0f / (1.0f + 0.2f * s);

        for (int i = 0; i < n; ++i)
        {
            const float hl = hp_[0].hp(l[i], gHp, 1.4142f);
            const float hr = hp_[1].hp(r[i], gHp, 1.4142f);
            // transients of the top band pushed forward
            const float a = std::max(std::fabs(hl), std::fabs(hr));
            envFast_ += aFast * (a - envFast_);
            envSlow_ += aSlow * (a - envSlow_);
            const float tr = std::min(2.0f, std::max(0.0f, envFast_ - envSlow_) / (envSlow_ + 1.0e-4f));
            const float push = 1.0f + 1.5f * s * tr;
            // octave-up glass: rectify, drop the DC, keep only the air
            float gl = std::fabs(hl), gr = std::fabs(hr);
            rectDc_[0] += aDc * (gl - rectDc_[0]); gl -= rectDc_[0];
            rectDc_[1] += aDc * (gr - rectDc_[1]); gr -= rectDc_[1];
            airHp_[0] += aAir * (gl - airHp_[0]); gl -= airHp_[0];
            airHp_[1] += aAir * (gr - airHp_[1]); gr -= airHp_[1];
            const float el = hl * push, er = hr * push;
            // tuned resonators, rung by the pushed top band
            float cl = 0.0f, cr = 0.0f;
            if (ring > 0.0f || combBusy_)
            {
                const float y0 = combRead(0, dl_[0]), y1 = combRead(1, dl_[1]);
                const float y2 = combRead(2, dl_[2]), y3 = combRead(3, dl_[3]);
                combLp_[0] += aCombLp * (y0 - combLp_[0]);
                combLp_[1] += aCombLp * (y1 - combLp_[1]);
                combLp_[2] += aCombLp * (y2 - combLp_[2]);
                combLp_[3] += aCombLp * (y3 - combLp_[3]);
                comb_[0][combW_] = quiet(softSat(el * combIn + combLp_[0] * fb));
                comb_[1][combW_] = quiet(softSat(er * combIn + combLp_[1] * fb));
                comb_[2][combW_] = quiet(softSat(el * combIn + combLp_[2] * fb));
                comb_[3][combW_] = quiet(softSat(er * combIn + combLp_[3] * fb));
                combPk = std::max(combPk, std::fabs(y0) + std::fabs(y1) + std::fabs(y2) + std::fabs(y3));
                combW_ = (combW_ + 1) & (kComb - 1);
                cl = y0 + 0.7f * y2;
                cr = y1 + 0.7f * y3;
            }
            l[i] = (l[i] + lift * el + glass * gl + cl) * trim;
            r[i] = (r[i] + lift * er + glass * gr + cr) * trim;
        }
        // the resonators keep running after the knob drops below half way until they have rung out; then they
        // are cleared, so nothing stale comes back when they are next switched in
        const bool busy = ring > 0.0f || combPk > 1.0e-6f;
        if (combBusy_ && !busy) std::memset(comb_, 0, sizeof comb_);
        combBusy_ = busy;
        for (auto& f : hp_) f.flush();
        if (std::fabs(envFast_) < 1.0e-20f) envFast_ = 0.0f;
        if (std::fabs(envSlow_) < 1.0e-20f) envSlow_ = 0.0f;
        for (int c = 0; c < 2; ++c)
        {
            if (std::fabs(rectDc_[c]) < 1.0e-20f) rectDc_[c] = 0.0f;
            if (std::fabs(airHp_[c]) < 1.0e-20f) airHp_[c] = 0.0f;
        }
        for (float& v : combLp_) if (std::fabs(v) < 1.0e-20f) v = 0.0f;
    }

private:
    static constexpr float kOff = 1.0e-4f;

    static float clamp01(float x) { return x < 0.0f ? 0.0f : (x > 1.0f ? 1.0f : x); }
    static float clampf(float x, float lo, float hi) { return x < lo ? lo : (x > hi ? hi : x); }
    static float softSat(float x)   // ~tanh, the same shape as the engine's
    {
        if (x > 3.0f) return 1.0f;
        if (x < -3.0f) return -1.0f;
        const float x2 = x * x;
        return x * (27.0f + x2) / (27.0f + 9.0f * x2);
    }
    static float quiet(float x) { return std::fabs(x) < 1.0e-15f ? 0.0f : x; }   // no denormals in the combs
    float glideK(int n, float seconds) const { return std::min(1.0f, (float)n / (seconds * fs_)); }

    void snap(const TwistSettings& t)
    {
        first_ = false;
        loS_ = clampf(t.loCutHz, 20.0f, 2000.0f);
        hiS_ = clampf(t.hiCutHz, 400.0f, 20000.0f);
        resoS_ = clamp01(t.reso);
    }

    // Zavalishin's trapezoidal state-variable filter, 12 dB/oct. g = tan(pi fc / fs), k = 1 / Q.
    struct Svf
    {
        float s1 = 0.0f, s2 = 0.0f;
        inline void tick(float x, float g, float k, float& lp, float& hp)
        {
            const float h = 1.0f / (1.0f + g * (g + k));
            hp = (x - (g + k) * s1 - s2) * h;
            const float bp = g * hp + s1;
            s1 = g * hp + bp;
            lp = g * bp + s2;
            s2 = g * bp + lp;
        }
        inline float hp(float x, float g, float k) { float a, b; tick(x, g, k, a, b); return b; }
        inline float lp(float x, float g, float k) { float a, b; tick(x, g, k, a, b); return a; }
        void flush()
        {
            if (std::fabs(s1) < 1.0e-20f) s1 = 0.0f;
            if (std::fabs(s2) < 1.0e-20f) s2 = 0.0f;
        }
    };

    inline float combRead(int c, float delay) const
    {
        const float p = (float)combW_ - delay;
        const float fl = std::floor(p);
        const float fr = p - fl;
        const int i0 = (int)fl & (kComb - 1), i1 = (i0 + 1) & (kComb - 1);
        return comb_[c][i0] + (comb_[c][i1] - comb_[c][i0]) * fr;
    }

    float fs_ = 48000.0f;
    bool first_ = true;
    // CRUSH
    float crushS_ = 0.0f, holdL_ = 0.0f, holdR_ = 0.0f, holdPh_ = 1.0f;
    // CODEC
    lh::SpectralEngine codec_;
    bool codecIn_ = false;
    float codecS_ = 0.0f, codecMix_ = 0.0f;
    // RETURN
    Svf svf_[4];
    float retMix_ = 0.0f, loS_ = 20.0f, hiS_ = 20000.0f, resoS_ = 0.0f;
    float swayPh_[2] = { 0.0f, 1.7f };
    // SHARP / GLASS
    Svf hp_[2];
    float sharpS_ = 0.0f, envFast_ = 0.0f, envSlow_ = 0.0f;
    float rectDc_[2] = { 0.0f, 0.0f }, airHp_[2] = { 0.0f, 0.0f };
    float comb_[4][kComb];
    int combW_ = 0;
    float combLp_[4] = { 0.0f, 0.0f, 0.0f, 0.0f };
    bool combBusy_ = false;
    float glassS_ = -1.0f;
};

}  // namespace habits
