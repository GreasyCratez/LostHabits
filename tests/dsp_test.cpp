// dsp_test.cpp - Lost Habits DSP checks: every habit is measured, not assumed.
//
// SPDX-License-Identifier: MIT
//
// Built and run by tools/run_tests.py (zig c++ -O2 -Wall -Wextra -Wshadow -Werror). Exit code 0 = all pass.

#include "habits_engine.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <memory>
#include <vector>

using habits::Engine;
using habits::Settings;

namespace {

int failures = 0;

void check(bool ok, const char* what, double a = 0.0, double b = 0.0)
{
    std::printf("%s  %-62s %10.4f %10.4f\n", ok ? "PASS" : "FAIL", what, a, b);
    if (!ok) ++failures;
}

constexpr float kFs = 48000.0f;
constexpr float kPi2 = 6.2831853f;

struct Out { std::vector<float> l, r; };

// Runs `seconds` of audio through a fresh engine; gen(i, l, r) makes the input, tweak(i, s) may change settings.
template <class Gen, class Tweak>
Out run(Settings s, double seconds, Gen gen, Tweak tweak, Engine* reuse = nullptr, int block = 128)
{
    std::unique_ptr<Engine> own;
    Engine* e = reuse;
    if (!e) { own = std::make_unique<Engine>(); e = own.get(); e->prepare(kFs); }
    const int n = (int)(seconds * kFs);
    Out o;
    o.l.resize((size_t)n);
    o.r.resize((size_t)n);
    std::vector<float> il((size_t)block), ir((size_t)block);
    for (int p = 0; p < n; p += block)
    {
        const int m = std::min(block, n - p);
        tweak(p, s);
        for (int i = 0; i < m; ++i) gen(p + i, il[(size_t)i], ir[(size_t)i]);
        e->process(il.data(), ir.data(), o.l.data() + p, o.r.data() + p, m, s);
    }
    return o;
}

auto noTweak = [](int, Settings&) {};

Settings plain()   // a clean single-tap echo: no habits, no loss, no reverb, wet only
{
    Settings s;
    s.mode = habits::kEcho;
    s.heads = 1;
    s.skip = s.reverse = s.stick = s.warp = 0.0f;
    s.loss = 0.0f;
    s.space = 0.0f;
    s.repeats = 0.0f;
    s.mix = 1.0f;
    s.timeSec = 0.25f;
    s.sliceSec = 0.25f;
    return s;
}

double goertzel(const std::vector<float>& x, size_t a, size_t b, double hz)
{
    const double w = 2.0 * 3.14159265358979 * hz / kFs, c = 2.0 * std::cos(w);
    double s1 = 0, s2 = 0;
    for (size_t i = a; i < b; ++i) { const double s0 = x[i] + c * s1 - s2; s2 = s1; s1 = s0; }
    return (s1 * s1 + s2 * s2 - c * s1 * s2) / (double)(b - a);
}

double energy(const std::vector<float>& x, size_t a, size_t b)
{
    double e = 0;
    for (size_t i = a; i < b && i < x.size(); ++i) e += (double)x[i] * x[i];
    return e / (double)std::max<size_t>(1, b - a);
}

bool finiteBounded(const Out& o, float lim, float* peakOut = nullptr)
{
    float pk = 0.0f;
    for (size_t i = 0; i < o.l.size(); ++i)
    {
        if (!std::isfinite(o.l[i]) || !std::isfinite(o.r[i])) return false;
        pk = std::max(pk, std::max(std::fabs(o.l[i]), std::fabs(o.r[i])));
    }
    if (peakOut) *peakOut = pk;
    return pk < lim;
}

uint32_t noiseState = 12345;
float noise()
{
    noiseState ^= noiseState << 13; noiseState ^= noiseState >> 17; noiseState ^= noiseState << 5;
    return (float)(noiseState >> 8) / 8388608.0f - 1.0f;
}

}  // namespace

int main()
{
    std::printf("Lost Habits DSP tests (memory %.1f s at 48 kHz)\n", (double)(habits::kMem - habits::kTailGuard) / kFs);

    // 1. silence stays silence
    {
        Settings s;
        const Out o = run(s, 3.0, [](int, float& l, float& r) { l = r = 0.0f; }, noTweak);
        float pk = 1.0f;
        finiteBounded(o, 1.0f, &pk);
        check(pk == 0.0f, "silence in -> silence out (default program)", pk);
    }

    // 2. the plain echo: one tap, exactly TIME late (the loss stage's latency is taken off the tap), unity gain
    {
        const Settings s = plain();
        const int at = (int)(0.1f * kFs);
        const Out o = run(s, 1.0, [&](int i, float& l, float& r) { l = r = (i == at) ? 0.25f : 0.0f; }, noTweak);
        size_t pkI = 0;
        float pk = 0.0f;
        for (size_t i = 0; i < o.l.size(); ++i) if (std::fabs(o.l[i]) > pk) { pk = std::fabs(o.l[i]); pkI = i; }
        const double late = ((double)pkI - at) / kFs;
        check(std::fabs(late - 0.25) < 0.0005, "echo arrives TIME late (s)", late, 0.25);
        // a sine through the plain echo keeps its level (LOSS at 0 is transparent)
        const Out o2 = run(s, 2.0, [](int i, float& l, float& r) { l = r = 0.3f * std::sin(kPi2 * 440.0f * (float)i / kFs); }, noTweak);
        const double db = 10.0 * std::log10(energy(o2.l, 48000, 96000) / (0.09 / 2.0));
        check(std::fabs(db) < 1.0, "a 440 Hz sine through the plain echo keeps its level (dB)", db);
    }

    // 3. REVERSE: slices of a rising-envelope tone come back falling
    {
        auto gen = [](int i, float& l, float& r) {
            const float env = std::fmod((float)i / kFs, 0.5f) / 0.5f;   // rises over every 0.5 s
            l = r = 0.4f * env * std::sin(kPi2 * 1000.0f * (float)i / kFs);
        };
        double frac[2];
        for (int rv = 0; rv < 2; ++rv)
        {
            Settings s = plain();
            s.reverse = rv ? 1.0f : 0.0f;
            s.sliceSec = 0.2f;
            const Out o = run(s, 6.0, gen, noTweak);
            int up = 0, down = 0;
            const int win = 240;
            double prev = -1.0;
            for (size_t a = 96000; a + win < o.l.size(); a += win)
            {
                const double e = std::sqrt(energy(o.l, a, a + win));
                if (prev >= 0.0 && std::fabs(e - prev) < 0.02) (e > prev ? up : down)++;   // skip resets / seams
                prev = e;
            }
            frac[rv] = (double)up / std::max(1, up + down);
        }
        check(frac[0] > 0.8, "forward: the envelope mostly rises (fraction rising)", frac[0]);
        check(frac[1] < 0.2, "REVERSE 100 %: the envelope mostly falls (fraction rising)", frac[1]);
    }

    // 4. STICK: the head keeps replaying the same slice, so it falls behind the write head; it repeats the audio
    {
        Settings s = plain();
        s.stick = 1.0f;
        s.sliceSec = 0.1f;
        auto e = std::make_unique<Engine>();
        e->prepare(kFs);
        double maxD = 0.0;
        run(s, 2.5, [](int, float& l, float& r) { l = r = 0.3f * noise(); },
            [&](int, Settings&) { maxD = std::max(maxD, e->headDelay(0)); }, e.get());
        const double home = 0.25 * kFs - e->lossLatency();
        check(maxD > home + 0.4 * kFs, "STICK 100 %: the head replays and drifts back (s behind)", maxD / kFs, home / kFs);
        // with stick 0 it stays on the tap
        Settings s0 = plain();
        auto e0 = std::make_unique<Engine>();
        e0->prepare(kFs);
        double maxD0 = 0.0, minD0 = 1e9;
        run(s0, 2.0, [](int, float& l, float& r) { l = r = 0.3f * noise(); },
            [&](int p, Settings&) { if (p > 48000) { maxD0 = std::max(maxD0, e0->headDelay(0)); minD0 = std::min(minD0, e0->headDelay(0)); } }, e0.get());
        check(maxD0 - minD0 < 1.0, "STICK 0: the tap stays exactly where it is (frames of drift)", maxD0 - minD0);
        // the stuck output really repeats: correlation between consecutive slices of the output
        const Out o = run(s, 3.0, [](int, float& l, float& r) { l = r = 0.3f * noise(); }, noTweak);
        double best = 0.0;
        const size_t a = 120000, len = 1200;
        for (int lag = 600; lag <= 4800; lag += 6)
        {
            double xy = 0, xx = 0, yy = 0;
            for (size_t i = a; i < a + len; ++i) { xy += o.l[i] * o.l[i + (size_t)lag]; xx += o.l[i] * o.l[i]; yy += o.l[i + (size_t)lag] * o.l[i + (size_t)lag]; }
            best = std::max(best, xy / std::sqrt(xx * yy + 1e-12));
        }
        check(best > 0.8, "STICK 100 %: the output repeats itself (best correlation)", best);
    }

    // 5. SKIP + WANDER: the heads bring back what was played long ago; a plain echo does not
    {
        auto gen = [](int i, float& l, float& r) {
            const float hz = i < (int)(4.0f * kFs) ? 1000.0f : 3000.0f;   // A for 4 s, then B
            l = r = 0.3f * std::sin(kPi2 * hz * (float)i / kFs);
        };
        Settings w = plain();
        w.mode = habits::kWander;
        w.heads = 3;
        w.skip = 1.0f;
        w.reach = 1.0f;
        w.sliceSec = 0.2f;
        const Out ow = run(w, 10.0, gen, noTweak);
        const Out oe = run(plain(), 10.0, gen, noTweak);
        const size_t a = (size_t)(7.0 * kFs), b = (size_t)(10.0 * kFs);
        const double fw = goertzel(ow.l, a, b, 1000.0) / (goertzel(ow.l, a, b, 1000.0) + goertzel(ow.l, a, b, 3000.0) + 1e-12);
        const double fe = goertzel(oe.l, a, b, 1000.0) / (goertzel(oe.l, a, b, 1000.0) + goertzel(oe.l, a, b, 3000.0) + 1e-12);
        check(fw > 0.05, "WANDER + SKIP: the old tone (gone 3-6 s) comes back (share)", fw);
        check(fe < 0.01, "plain echo: it does not (share)", fe);
    }

    // 6. LOSS: it changes the sound, and the repeats lose a little more on every pass
    {
        auto burst = [](int i, float& l, float& r) { l = r = (i >= 4800 && i < 7200) ? 0.4f * noise() : 0.0f; };
        Settings s = plain();
        s.timeSec = 0.3f;
        s.repeats = 0.95f;
        s.loss = 0.0f;
        noiseState = 999;
        const Out clean = run(s, 2.5, burst, noTweak);
        s.loss = 1.0f;
        noiseState = 999;
        const Out lost = run(s, 2.5, burst, noTweak);
        double diff = 0, ref = 0;
        for (size_t i = 0; i < clean.l.size(); ++i) { const double d = clean.l[i] - lost.l[i]; diff += d * d; ref += (double)clean.l[i] * clean.l[i]; }
        check(diff / ref > 0.2, "LOSS 100 % changes the echoes (relative difference energy)", diff / ref);
        auto hfShare = [](const std::vector<float>& x, size_t a, size_t b) {
            double hf = 0, all = 0;
            for (size_t i = a + 1; i < b; ++i) { const double d = x[i] - x[i - 1]; hf += d * d; all += (double)x[i] * x[i]; }
            return hf / (all + 1e-12);
        };
        const size_t e1 = 4800 + (size_t)(0.3 * kFs), e5 = 4800 + (size_t)(1.5 * kFs), w = 2400;
        const double h1c = hfShare(clean.l, e1, e1 + w), h5c = hfShare(clean.l, e5, e5 + w);
        const double h1 = hfShare(lost.l, e1, e1 + w), h5 = hfShare(lost.l, e5, e5 + w);
        const double el1 = energy(lost.l, e1, e1 + w), el5 = energy(lost.l, e5, e5 + w);
        const double ec1 = energy(clean.l, e1, e1 + w), ec5 = energy(clean.l, e5, e5 + w);
        std::printf("      repeats 1 / 5: clean hf %.3f / %.3f energy %.2e / %.2e   lost hf %.3f / %.3f energy %.2e / %.2e\n",
                    h1c, h5c, ec1, ec5, h1, h5, el1, el5);
        check(el5 / el1 < 0.8 * (ec5 / ec1), "LOSS: the 5th repeat has lost more than without LOSS (energy ratio)", el5 / el1, ec5 / ec1);
    }

    // 7. HOLD: the memory stops listening, the heads keep playing what was there
    {
        auto gen = [](int i, float& l, float& r) {
            const float hz = i < (int)(2.0f * kFs) ? 1000.0f : 3000.0f;
            l = r = 0.3f * std::sin(kPi2 * hz * (float)i / kFs);
        };
        Settings s = plain();
        const Out o = run(s, 4.0, gen, [](int p, Settings& st) { st.hold = p >= (int)(2.0f * kFs); });
        const size_t a = (size_t)(3.0 * kFs), b = (size_t)(4.0 * kFs);
        const double fa = goertzel(o.l, a, b, 1000.0), fb = goertzel(o.l, a, b, 3000.0);
        check(fa > 50.0 * fb, "HOLD: only the held (old) tone plays (1 kHz / 3 kHz)", fa / (fb + 1e-12));
    }

    // 8. ENGAGE off: the input, bit for bit
    {
        Settings s;
        s.engage = false;
        noiseState = 7;
        const Out o = run(s, 1.0, [](int i, float& l, float& r) { l = 0.5f * std::sin((float)i * 0.01f); r = 0.3f * noise(); }, noTweak);
        noiseState = 7;
        bool same = true;
        for (size_t i = 0; i < o.l.size(); ++i)
        {
            const float l = 0.5f * std::sin((float)i * 0.01f), r = 0.3f * noise();
            if (o.l[i] != l || o.r[i] != r) { same = false; break; }
        }
        check(same, "ENGAGE off: output == input bit for bit");
    }

    // 9. BENT down: whatever the bend knobs say, the output is bit-identical to the stock engine
    {
        Settings a;
        a.mode = habits::kScatter;
        a.warp = 0.5f;
        a.stick = 0.4f;
        a.repeats = 0.7f;
        Settings b = a;
        b.bRot = b.bAddr = b.bWow = b.bGhost = b.bStarve = b.bCross = 1.0f;
        b.bRam = 2;
        b.bend = false;
        noiseState = 31;
        const Out oa = run(a, 6.0, [](int, float& l, float& r) { l = 0.3f * noise(); r = 0.3f * noise(); }, noTweak);
        noiseState = 31;
        const Out ob = run(b, 6.0, [](int, float& l, float& r) { l = 0.3f * noise(); r = 0.3f * noise(); }, noTweak);
        bool same = oa.l == ob.l && oa.r == ob.r;
        check(same, "BEND down: bit-identical to stock with every bend knob at max");
        b.bend = true;
        noiseState = 31;
        const Out oc = run(b, 6.0, [](int, float& l, float& r) { l = 0.3f * noise(); r = 0.3f * noise(); }, noTweak);
        float pk = 0.0f;
        const bool ok = finiteBounded(oc, 4.0f, &pk);
        double diff = 0;
        for (size_t i = 0; i < oa.l.size(); ++i) diff += std::fabs(oa.l[i] - oc.l[i]);
        check(ok && diff > 1.0, "BEND up, every bend at max: finite, bounded, different (peak)", pk, diff);
    }

    // 10. XY SCRUB: Y sets the speed of head 1 (centre = a frozen loop), X sets where it reads
    {
        Settings s = plain();
        s.xyMode = habits::kScrub;
        s.reach = 0.3f;
        auto e = std::make_unique<Engine>();
        e->prepare(kFs);
        const auto sine = [](int i, float& l, float& r) { l = r = 0.3f * std::sin(kPi2 * 500.0f * (float)i / kFs); };
        s.xyY = 1.0f;
        run(s, 4.0, sine, noTweak, e.get());
        const float rFast = e->headRate(0);
        s.xyY = 0.0f;
        run(s, 1.0, sine, noTweak, e.get());
        const float rBack = e->headRate(0);
        s.xyY = 0.5f;
        s.xyX = 0.8f;
        run(s, 1.0, sine, noTweak, e.get());
        const double d1 = e->headDelay(0);
        s.xyX = 0.1f;
        run(s, 1.0, sine, noTweak, e.get());
        const double d2 = e->headDelay(0);
        check(std::fabs(rFast - 2.0f) < 0.01f && std::fabs(rBack + 2.0f) < 0.01f, "SCRUB: Y top = 2x forward, bottom = 2x backwards", rFast, rBack);
        check(d1 > d2 + 0.5 * kFs, "SCRUB: X right reads further back than X left (s)", d1 / kFs, d2 / kFs);
    }

    // 11. stress: random settings, block sizes 1..512, rates 44.1 / 48 / 96 kHz: finite and bounded
    {
        auto e = std::make_unique<Engine>();
        habits::Rng rng;
        rng.seed(4242);
        bool ok = true;
        float pk = 0.0f;
        std::vector<float> il(512), ir(512), ol(512), orr(512);
        const float rates[3] = { 44100.0f, 48000.0f, 96000.0f };
        Settings s;
        for (int round = 0; round < 3; ++round)
        {
            e->prepare(rates[round]);
            for (int blk = 0; blk < 6000; ++blk)
            {
                if (blk % 40 == 0)
                {
                    s.timeSec = 0.03f + 2.9f * rng.uni(); s.repeats = rng.uni(); s.reach = rng.uni(); s.mix = rng.uni();
                    s.skip = rng.uni(); s.reverse = rng.uni(); s.stick = rng.uni(); s.loss = rng.uni();
                    s.sliceSec = 0.02f + 1.4f * rng.uni(); s.warp = rng.uni(); s.space = rng.uni(); s.tone = rng.uni() * 2 - 1;
                    s.mode = rng.below(3); s.heads = 1 + rng.below(3); s.spread = rng.uni() < 0.5f; s.sync = rng.uni() < 0.3f;
                    s.hold = rng.uni() < 0.2f; s.engage = rng.uni() < 0.9f; s.xyX = rng.uni(); s.xyY = rng.uni();
                    s.orbit = rng.uni(); s.xyDepth = rng.uni(); s.xyMode = rng.below(3); s.bend = rng.uni() < 0.5f;
                    s.bRot = rng.uni(); s.bAddr = rng.uni(); s.bWow = rng.uni(); s.bGhost = rng.uni(); s.bStarve = rng.uni();
                    s.bCross = rng.uni(); s.bRam = rng.below(3); s.quarterSec = rng.uni() < 0.5f ? 0.5 : 0.0;
                    s.levelDb = rng.uni() * 24 - 12;
                    s.tw.on = rng.uni() < 0.6f; s.tw.loCutHz = 20.0f * std::pow(100.0f, rng.uni());
                    s.tw.hiCutHz = 400.0f * std::pow(50.0f, rng.uni()); s.tw.reso = rng.uni(); s.tw.sway = rng.uni();
                    s.tw.codec = rng.uni() < 0.2f ? 0.0f : rng.uni(); s.tw.crush = rng.uni() < 0.2f ? 0.0f : rng.uni();
                    s.tw.sharp = rng.uni() < 0.2f ? 0.0f : rng.uni(); s.tw.glass = rng.below(habits::kGlassSteps + 1);
                }
                if (blk % 1500 == 777) e->reset();
                const int m = 1 + rng.below(512);
                for (int i = 0; i < m; ++i) { il[(size_t)i] = 0.7f * noise(); ir[(size_t)i] = 0.7f * noise(); }
                e->process(il.data(), ir.data(), ol.data(), orr.data(), m, s);
                for (int i = 0; i < m; ++i)
                {
                    if (!std::isfinite(ol[(size_t)i]) || !std::isfinite(orr[(size_t)i])) ok = false;
                    pk = std::max(pk, std::max(std::fabs(ol[(size_t)i]), std::fabs(orr[(size_t)i])));
                }
            }
        }
        check(ok && pk < 8.0f, "stress: random everything, odd blocks, 3 rates: finite, bounded (peak)", pk);
    }

    // ---- TWISTED (0.2.0): the wet's other side, src/twisted.h ------------------------------------------------
    const auto chord = [](int i, float& l, float& r) {
        // a plucked chord every 0.5 s: something with a top end and transients for the Twisted stages to work on
        const float t = (float)(i % 24000) / kFs;
        const float env = std::exp(-t * 6.0f);
        float v = 0.0f;
        for (int h = 1; h <= 40; ++h)             // saws up to 13 kHz
            v += (std::sin(kPi2 * 220.0f * (float)h * t) + std::sin(kPi2 * 277.2f * (float)h * t)
                  + std::sin(kPi2 * 329.6f * (float)h * t)) / (float)h;
        l = r = 0.1f * env * v;
    };
    const auto neutral = [](Settings& s) {   // Twisted on, every part of it out of the way
        s.tw.on = true; s.tw.loCutHz = 20.0f; s.tw.hiCutHz = 20000.0f; s.tw.reso = 0.0f; s.tw.sway = 0.0f;
        s.tw.codec = 0.0f; s.tw.crush = 0.0f; s.tw.sharp = 0.0f;
    };
    const auto bandEnergy = [](const std::vector<float>& x, size_t a, size_t b, float fc, bool above) {
        // energy above / below fc (four one-pole stages in a row, 24 dB/oct)
        const float k = 1.0f - std::exp(-kPi2 * fc / kFs);
        float z[4] = { 0.0f, 0.0f, 0.0f, 0.0f };
        double e = 0.0;
        for (size_t i = 0; i < b && i < x.size(); ++i)
        {
            float v = x[i];
            for (float& zz : z) { zz += k * (v - zz); v = above ? v - zz : zz; }
            if (i >= a) e += (double)v * v;
        }
        return e / (double)std::max<size_t>(1, b - a);
    };

    // 13. TWISTED off is the stock pedal, bit for bit, whatever its knobs say; on with everything out is close
    {
        Settings a;
        Settings b = a;
        b.tw.loCutHz = 2000.0f; b.tw.hiCutHz = 400.0f; b.tw.reso = 1.0f; b.tw.sway = 1.0f; b.tw.codec = 1.0f;
        b.tw.crush = 1.0f; b.tw.sharp = 1.0f; b.tw.glass = 48;
        const Out oa = run(a, 4.0, chord, noTweak), ob = run(b, 4.0, chord, noTweak);
        double diff = 0;
        for (size_t i = 0; i < oa.l.size(); ++i) diff += std::fabs(oa.l[i] - ob.l[i]) + std::fabs(oa.r[i] - ob.r[i]);
        check(diff == 0.0, "TWISTED off: bit-identical to stock with every Twisted knob at max", diff);
        Settings c = a;
        neutral(c);
        const Out oc = run(c, 4.0, chord, noTweak);
        double de = 0, se = 0;
        for (size_t i = 0; i < oa.l.size(); ++i) { const double d = oa.l[i] - oc.l[i]; de += d * d; se += (double)oa.l[i] * oa.l[i]; }
        check(de / se < 0.01, "TWISTED on, all of it out of the way: within -20 dB of stock (rel. difference)", de / se);
    }

    // 14. CODEC is clearly audible on the wet, from low settings up (the pedal's own LOSS is scaled by age)
    {
        Settings s = plain();
        neutral(s);
        const Out clean = run(s, 4.0, chord, noTweak);
        double rel[3] = { 0, 0, 0 };
        const float amounts[3] = { 0.15f, 0.4f, 0.9f };
        for (int k = 0; k < 3; ++k)
        {
            Settings t = s;
            t.tw.codec = amounts[k];
            auto e = std::make_unique<Engine>();
            e->prepare(kFs);
            const Out o = run(t, 4.0, chord, noTweak, e.get());
            const size_t lat = (size_t)e->twistedLatency();
            double de = 0, se = 0;
            for (size_t i = 48000; i + lat < o.l.size(); ++i)
            {
                const double d = o.l[i + lat] - clean.l[i];
                de += d * d; se += (double)clean.l[i] * clean.l[i];
            }
            rel[k] = de / se;
            if (k == 1) check(lat == 1024, "CODEC in: the wet is one codec frame late (frames)", (double)lat, 1024.0);
        }
        check(rel[0] > 0.02 && rel[1] > 0.10 && rel[2] > rel[1],
              "CODEC 15 / 40 / 90 %: more and more of the wet is damaged (rel. difference)", rel[0], rel[1]);
        std::printf("      codec difference energy at 15 / 40 / 90 %%: %.3f / %.3f / %.3f of the wet\n", rel[0], rel[1], rel[2]);
    }

    // 15. CRUSH: at full it leaves a handful of levels and holds samples; at 0 it is out
    {
        Settings s = plain();
        neutral(s);
        s.tw.crush = 1.0f;
        const auto sine = [](int i, float& l, float& r) { l = r = 0.5f * std::sin(kPi2 * 220.0f * (float)i / kFs); };
        const Out o = run(s, 2.0, sine, noTweak);
        std::vector<float> seen;
        int holds = 0;
        for (size_t i = 60000; i < 90000; ++i)
        {
            if (o.l[i] == o.l[i - 1]) ++holds;
            if (std::find(seen.begin(), seen.end(), o.l[i]) == seen.end()) seen.push_back(o.l[i]);
        }
        check(seen.size() <= 17 && holds > 25000, "CRUSH 100 %: 4 bits and a held sample rate (levels, held samples)",
              (double)seen.size(), (double)holds);
    }

    // 16. RETURN: the filter set works on the reverb's wet, and the echoes pass round it.
    //     SPACE at full is 65 % reverb: the echoes' share (the same run with SPACE at 0, times sqrt(0.35)) is taken
    //     off each render, which leaves the reverb's return alone.
    {
        Settings s = plain();
        neutral(s);
        const auto hiss = [](int i, float& l, float& r) { l = r = (i % 24000) < 6000 ? 0.3f * noise() : 0.0f; };
        const auto returnOf = [&](Settings t, double seconds) {
            t.space = 1.0f;
            noiseState = 777;
            Out wet = run(t, seconds, hiss, noTweak);
            t.space = 0.0f;
            noiseState = 777;
            const Out echo = run(t, seconds, hiss, noTweak);
            const float k = std::sqrt(1.0f - 0.65f);
            for (size_t i = 0; i < wet.l.size(); ++i) wet.l[i] -= k * echo.l[i];
            return wet.l;
        };
        const std::vector<float> open = returnOf(s, 4.0);
        Settings hc = s; hc.tw.hiCutHz = 1000.0f;
        const std::vector<float> dark = returnOf(hc, 4.0);
        Settings lc = s; lc.tw.loCutHz = 2000.0f;
        const std::vector<float> thin = returnOf(lc, 4.0);
        const double hf = bandEnergy(dark, 48000, 192000, 5000.0f, true) / bandEnergy(open, 48000, 192000, 5000.0f, true);
        const double lf = bandEnergy(thin, 48000, 192000, 300.0f, false) / bandEnergy(open, 48000, 192000, 300.0f, false);
        check(hf < 0.05 && lf < 0.05, "RETURN: HI CUT 1 kHz / LO CUT 2 kHz take the reverb's top / bottom away (ratios)", hf, lf);
        Settings rz = hc; rz.tw.reso = 1.0f;
        const std::vector<float> whistle = returnOf(rz, 4.0);
        double pkOn = 0, pkOff = 0;
        for (double f = 900.0; f <= 1100.0; f += 10.0)
        {
            pkOn += goertzel(whistle, 48000, 192000, f) / std::max(1e-18, energy(whistle, 48000, 192000));
            pkOff += goertzel(dark, 48000, 192000, f) / std::max(1e-18, energy(dark, 48000, 192000));
        }
        check(pkOn > 3.0 * pkOff, "RETURN: RESO makes the corner ring (share of the energy at the corner, x)", pkOn / pkOff);
        Settings sw = hc; sw.tw.sway = 1.0f;
        const std::vector<float> swayed = returnOf(sw, 16.0);
        double mn = 1e9, mx = 0;
        for (size_t a = 48000; a + 24000 <= swayed.size(); a += 24000)
        {
            const double e = bandEnergy(swayed, a, a + 24000, 500.0f, true) / std::max(1e-12, energy(swayed, a, a + 24000));
            mn = std::min(mn, e); mx = std::max(mx, e);
        }
        check(mx > 2.0 * mn, "RETURN: SWAY moves the corners over time (brightest / darkest half second)", mx / mn);
        // no reverb: the filter has nothing to work on, so the echoes are untouched
        Settings d0 = plain(); neutral(d0);
        Settings d1 = d0; d1.tw.hiCutHz = 400.0f; d1.tw.loCutHz = 2000.0f; d1.tw.reso = 1.0f;
        const Out e0 = run(d0, 2.0, chord, noTweak), e1 = run(d1, 2.0, chord, noTweak);
        double diff = 0;
        for (size_t i = 0; i < e0.l.size(); ++i) diff += std::fabs(e0.l[i] - e1.l[i]);
        check(diff == 0.0, "RETURN: with SPACE at 0 the echoes pass round the filter untouched", diff);
    }

    // 17. SHARP lifts the top of the wet; GLASS tunes the resonators
    {
        Settings s = plain();
        neutral(s);
        const Out flat = run(s, 4.0, chord, noTweak);
        Settings sh = s; sh.tw.sharp = 0.5f;
        const Out sharp = run(sh, 4.0, chord, noTweak);
        const auto harmonics = [](const std::vector<float>& x, int h0, int h1) {
            double e = 0;
            for (int h = h0; h <= h1; ++h) e += goertzel(x, 48000, 192000, 220.0 * h);
            return e;
        };
        const double top = harmonics(sharp.l, 24, 40) / harmonics(flat.l, 24, 40);   // 5.3 .. 8.8 kHz
        const double low = harmonics(sharp.l, 1, 3) / harmonics(flat.l, 1, 3);       // 220 .. 660 Hz
        check(top > 2.0 && low > 0.5 && low < 1.2, "SHARP 50 %: more top, the low end left alone (x top, x low)", top, low);
        // resonators at A5 (880 Hz): after a burst has gone they keep ringing on their harmonics (3520 Hz), not half
        // way to the next one (3960 Hz). The burst's echo ends 14400 frames into each half second.
        Settings gl = s; gl.tw.sharp = 1.0f; gl.tw.glass = 21;
        const auto hiss = [](int i, float& l, float& r) { l = r = (i % 24000) < 2400 ? 0.2f * noise() : 0.0f; };
        noiseState = 4321;
        const Out ring = run(gl, 4.0, hiss, noTweak);
        double on = 0, off = 0, rung = 0;
        for (size_t c = 2; c < 7; ++c)
        {
            const size_t a = c * 24000 + 15000, b = c * 24000 + 22000;
            on += goertzel(ring.l, a, b, 3520.0);
            off += goertzel(ring.l, a, b, 3960.0);
            rung += energy(ring.l, a, b);
        }
        check(on > 10.0 * off && rung > 1e-8, "GLASS A5: the resonators ring on, in tune (3520 Hz vs 3960 Hz x, energy)", on / off, rung);
    }

    // 18. everything Twisted at once dies away after the sound stops, and stays near the stock level
    {
        Settings s;
        s.repeats = 0.0f;
        s.tw.on = true; s.tw.codec = 1.0f; s.tw.crush = 0.6f; s.tw.sharp = 1.0f; s.tw.reso = 1.0f; s.tw.sway = 1.0f;
        const auto burst = [&](int i, float& l, float& r) { if (i < 48000) chord(i, l, r); else l = r = 0.0f; };
        const Out o = run(s, 16.0, burst, noTweak);
        float pk = 0.0f;
        const bool ok = finiteBounded(o, 4.0f, &pk);
        const double tail = energy(o.l, 14 * 48000, 16 * 48000);
        check(ok && tail < 1e-10, "TWISTED, everything up: the tail has gone 13 s after the sound stops (energy)", tail, pk);
        Settings a;                               // the default program, Twisted off / on (its default knob values)
        Settings b = a; b.tw.on = true;
        const Out oa = run(a, 8.0, chord, noTweak), ob = run(b, 8.0, chord, noTweak);
        const double db = 10.0 * std::log10(energy(ob.l, 48000, 384000) / energy(oa.l, 48000, 384000));
        check(std::fabs(db) < 3.0, "TWISTED on with its default knobs: within 3 dB of the stock level (dB)", db);
    }

    // 12. CPU (x86 / Apple: just a guide for the 32-bit MPC): the heaviest setting
    {
        Settings s;
        s.mode = habits::kScatter; s.heads = 3; s.warp = 0.6f; s.stick = 0.4f; s.loss = 0.8f; s.space = 0.8f;
        s.repeats = 0.8f; s.orbit = 0.5f; s.bend = true; s.bRot = 0.5f; s.bWow = 0.5f; s.bStarve = 0.3f; s.bCross = 0.5f;
        s.tw.on = true; s.tw.codec = 0.8f; s.tw.crush = 0.5f; s.tw.sharp = 1.0f; s.tw.reso = 0.6f; s.tw.sway = 0.7f;
        auto e = std::make_unique<Engine>();
        e->prepare(kFs);
        std::vector<float> il(128), ir(128), ol(128), orr(128);
        const int blocks = (int)(20.0f * kFs / 128);
        const auto t0 = std::chrono::steady_clock::now();
        for (int b = 0; b < blocks; ++b)
        {
            for (int i = 0; i < 128; ++i) { il[(size_t)i] = 0.3f * noise(); ir[(size_t)i] = 0.3f * noise(); }
            e->process(il.data(), ir.data(), ol.data(), orr.data(), 128, s);
        }
        const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("INFO  CPU, heaviest setting: %.2f %% of one core (%.0fx real time)\n", 100.0 * sec / 20.0, 20.0 / sec);
    }

    std::printf(failures ? "\n%d FAILED\n" : "\nALL PASS\n", failures);
    return failures ? 1 : 0;
}
