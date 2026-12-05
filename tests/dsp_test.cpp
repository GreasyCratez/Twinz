// dsp_test.cpp - Twinz DSP checks (no framework): resampler transparency, bypass, modes, treble booster, presence,
// MASTER, expression, BENT bit-identity and safety, CPU. Run by tools/run_tests.py.
//
// SPDX-License-Identifier: MIT

#include "twinz_engine.h"
#include "twinz_params.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <memory>
#include <vector>

using namespace twz;

static int fails = 0;
#define CHECK(cond, ...) do { if (cond) { std::printf("  ok    "); std::printf(__VA_ARGS__); std::printf("\n"); } \
                              else { std::printf("  FAIL  "); std::printf(__VA_ARGS__); std::printf("\n"); ++fails; } } while (0)

static const float kFs = 48000.0f;

static std::vector<float> sine(float hz, float amp, int n)
{
    std::vector<float> v((size_t)n);
    for (int i = 0; i < n; ++i) v[(size_t)i] = amp * (float)std::sin(2.0 * 3.14159265358979 * hz * i / kFs);
    return v;
}

// Renders mono input through a fresh engine (same signal on L and R), returns the left output.
static std::vector<float> render(const Settings& s, const std::vector<float>& in, int block = 128, std::vector<float>* right = nullptr)
{
    auto e = std::make_unique<Engine>();
    e->prepare(kFs);
    e->set(s);
    std::vector<float> L(in.size()), R(in.size());
    for (size_t p = 0; p < in.size(); p += (size_t)block)
    {
        const int n = (int)std::min((size_t)block, in.size() - p);
        e->process(in.data() + p, in.data() + p, L.data() + p, R.data() + p, n);
    }
    if (right) *right = R;
    return L;
}

static double rms(const std::vector<float>& v, size_t from = 4800)
{
    double a = 0; size_t n = 0;
    for (size_t i = from; i < v.size(); ++i) { a += (double)v[i] * v[i]; ++n; }
    return std::sqrt(a / std::max<size_t>(1, n));
}
static double peak(const std::vector<float>& v, size_t from = 4800)
{
    double p = 0;
    for (size_t i = from; i < v.size(); ++i) p = std::max(p, (double)std::fabs(v[i]));
    return p;
}
static double db(double x) { return 20.0 * std::log10(std::max(1e-12, x)); }

// Level of one frequency (Goertzel-free: correlate with sin/cos)
static double toneLevel(const std::vector<float>& v, double hz, size_t from = 9600)
{
    double c = 0, s = 0; size_t n = 0;
    for (size_t i = from; i < v.size(); ++i)
    {
        const double ph = 2.0 * 3.14159265358979 * hz * (double)i / kFs;
        c += v[i] * std::cos(ph); s += v[i] * std::sin(ph); ++n;
    }
    return 2.0 * std::sqrt(c * c + s * s) / (double)n;
}

static double thd(const std::vector<float>& v, double f0)
{
    const double a1 = toneLevel(v, f0);
    double h = 0;
    for (int k = 2; k <= 7; ++k) { const double a = toneLevel(v, f0 * k); h += a * a; }
    return std::sqrt(h) / std::max(1e-12, a1);
}

static bool finite(const std::vector<float>& v)
{
    for (float x : v) if (!std::isfinite(x)) return false;
    return true;
}

static Settings bypassed()
{
    Settings s; s.on[0] = s.on[1] = false; s.treble = kTbOff; return s;
}

int main()
{
    const int N = 48000;
    std::printf("Twinz DSP tests\n");

    // 1. Bypass: the 2x resampler alone is transparent (level and phase within a small delay)
    {
        const auto in = sine(1000.0f, 0.5f, N);
        const auto out = render(bypassed(), in);
        const double g = db(rms(out) / rms(in));
        int best = 0; double bestErr = 1e9;
        for (int d = 0; d < 40; ++d)
        {
            double e = 0;
            for (int i = 9600; i < 20000; ++i) e += std::fabs(out[(size_t)i] - in[(size_t)(i - d)]);
            if (e < bestErr) { bestErr = e; best = d; }
        }
        CHECK(std::fabs(g) < 0.05, "bypass 1 kHz level %+.3f dB", g);
        CHECK(best == 23 && bestErr / 10400 < 0.001, "bypass = input delayed %d samples (mean err %.5f)", best, bestErr / 10400);
        const auto hi = render(bypassed(), sine(18000.0f, 0.5f, N));
        CHECK(std::fabs(db(rms(hi) / (0.5 / std::sqrt(2.0)))) < 0.5, "bypass 18 kHz level %+.2f dB", db(rms(hi) / (0.5 / std::sqrt(2.0))));
    }

    // 2. The modes: OD is transparent soft clipping, DIST harder and more compressed, BOOST loudest
    {
        const auto in = sine(220.0f, 0.3f, N);
        Settings s = bypassed();
        s.on[1] = true; s.gain[1] = 90; s.tone[1] = 127; s.vol[1] = 64;
        s.mode[1] = kBoost; const auto b = render(s, in);
        s.mode[1] = kOD;    const auto o = render(s, in);
        s.mode[1] = kDist;  const auto d = render(s, in);
        std::printf("        gain 90: boost %.1f dB thd %.3f | od %.1f dB thd %.3f | dist %.1f dB thd %.3f\n",
                    db(rms(b)), thd(b, 220), db(rms(o)), thd(o, 220), db(rms(d)), thd(d, 220));
        CHECK(rms(b) > rms(o) && rms(b) > rms(d), "BOOST is the loudest mode");
        CHECK(thd(o, 220) > 0.05, "OD at gain 90 distorts (thd %.3f)", thd(o, 220));
        CHECK(thd(d, 220) > thd(o, 220), "DIST distorts more than OD");
        const double crestO = peak(o) / rms(o), crestD = peak(d) / rms(d);
        CHECK(crestD < crestO, "DIST is more compressed (crest %.2f < %.2f)", crestD, crestO);
        // low gain OD stays fairly clean (transparent)
        s.mode[1] = kOD; s.gain[1] = 10;
        const auto lo = render(s, sine(220.0f, 0.1f, N));
        CHECK(thd(lo, 220) < 0.05, "OD at gain 10, quiet input stays clean (thd %.4f)", thd(lo, 220));
        // HI GAIN drives harder
        s.gain[1] = 60; s.hiGain[1] = false; const auto n1 = render(s, in);
        s.hiGain[1] = true; const auto h1 = render(s, in);
        CHECK(thd(h1, 220) > thd(n1, 220), "HI GAIN distorts more (%.3f > %.3f)", thd(h1, 220), thd(n1, 220));
        CHECK(std::fabs(Engine::gainOf(100, kOD, true) - 1.0f - 1.25f * (Engine::gainOf(100, kOD, false) - 1.0f)) < 1e-3f,
              "HI GAIN = 1.25 x the gain");
    }

    // 3. The mid push: an OD channel boosts 1.5 kHz more than 100 Hz (small signal)
    {
        Settings s = bypassed(); s.on[1] = true; s.mode[1] = kOD; s.gain[1] = 40; s.tone[1] = 100;
        const double l100 = toneLevel(render(s, sine(100.0f, 0.01f, N)), 100), l1k5 = toneLevel(render(s, sine(1500.0f, 0.01f, N)), 1500);
        CHECK(l1k5 > 1.5 * l100, "gain stage pushes mids over bass (1.5k %.4f vs 100 %.4f)", l1k5, l100);
    }

    // 4. TONE and PRESENCE
    {
        Settings s = bypassed(); s.on[1] = true; s.mode[1] = kBoost; s.gain[1] = 0;
        s.tone[1] = 0;   const double dark = toneLevel(render(s, sine(5000.0f, 0.05f, N)), 5000);
        s.tone[1] = 127; const double bright = toneLevel(render(s, sine(5000.0f, 0.05f, N)), 5000);
        CHECK(db(bright / dark) > 12, "TONE: 5 kHz %+.1f dB from min to max", db(bright / dark));
        s.tone[1] = 64; s.pres[1] = 0; const double p0 = toneLevel(render(s, sine(7000.0f, 0.05f, N)), 7000);
        s.pres[1] = 127; const double p1 = toneLevel(render(s, sine(7000.0f, 0.05f, N)), 7000);
        CHECK(db(p1 / p0) > 6, "PRESENCE max lifts 7 kHz by %+.1f dB", db(p1 / p0));
        s.pres[1] = 0; s.presLink[1] = true; s.tone[1] = 127;
        const double pl = toneLevel(render(s, sine(7000.0f, 0.05f, N)), 7000);
        s.presLink[1] = false; const double pn = toneLevel(render(s, sine(7000.0f, 0.05f, N)), 7000);
        CHECK(pl > pn * 1.5, "PRES LINK: TONE also raises presence");
    }

    // 5. Treble booster: only with channel 1 on, lifts treble over bass, two voices
    {
        Settings s = bypassed(); s.on[0] = true; s.mode[0] = kBoost; s.gain[0] = 0; s.vol[0] = 64; s.tone[0] = 127;
        auto ratio = [&](const Settings& st) {
            return toneLevel(render(st, sine(3000.0f, 0.02f, N)), 3000) / toneLevel(render(st, sine(150.0f, 0.02f, N)), 150);
        };
        const double off = ratio(s);
        s.treble = kTbClassic; const double cl = ratio(s);
        s.treble = kTbBright;  const double br = ratio(s);
        CHECK(db(cl / off) > 10, "treble booster CLASSIC lifts 3k over 150 Hz by %+.1f dB", db(cl / off));
        CHECK(db(toneLevel(render(s, sine(6000.0f, 0.02f, N)), 6000) / toneLevel(render([&] { Settings t = s; t.treble = kTbClassic; return t; }(), sine(6000.0f, 0.02f, N)), 6000)) > 0,
              "BRIGHT has more 6 kHz than CLASSIC");
        (void)br;
        Settings t = s; t.on[0] = false;
        const auto a = render(t, sine(3000.0f, 0.02f, N));
        CHECK(std::fabs(db(rms(a) / (0.02 / std::sqrt(2.0)))) < 0.1, "treble booster is off while channel 1 is off");
    }

    // 6. MASTER: with only channel 1 on, VOL 1 does nothing and VOL 2 sets the level
    {
        const auto in = sine(440.0f, 0.1f, N);
        Settings s = bypassed(); s.on[0] = true; s.mode[0] = kOD; s.gain[0] = 30; s.master = true;
        s.vol[0] = 30; s.vol[1] = 64; const double a = rms(render(s, in));
        s.vol[0] = 120; const double b = rms(render(s, in));
        s.vol[1] = 32; const double c = rms(render(s, in));
        CHECK(std::fabs(db(a / b)) < 0.01, "MASTER: VOL 1 ignored with channel 2 off (%+.3f dB)", db(a / b));
        CHECK(db(b / c) > 5, "MASTER: VOL 2 sets the level (%+.1f dB)", db(b / c));
        s.master = false; s.vol[0] = 30; const double d = rms(render(s, in));
        s.vol[0] = 120; const double e = rms(render(s, in));
        CHECK(db(e / d) > 10, "no MASTER: VOL 1 is channel 1's level (%+.1f dB)", db(e / d));
    }

    // 7. Expression helper (CONTROL dips)
    {
        using twzp::applyExp;
        CHECK(applyExp(40, 0, true, true) == 40 && applyExp(40, 1, true, true) == 127, "SWEEP T, RISE: knob .. max");
        CHECK(applyExp(40, 0, false, true) == 0 && applyExp(40, 1, false, true) == 40, "SWEEP B, RISE: 0 .. knob");
        CHECK(applyExp(40, 0, true, false) == 127 && applyExp(40, 1, true, false) == 40, "FALL reverses");
        CHECK(twzp::triFromCC(0) == 0 && twzp::triFromCC(2) == 1 && twzp::triFromCC(64) == 2, "3-way CC decode");
    }

    // 8. BENT: Bend down is bit-identical to stock whatever the bend knobs say; Bend up stays finite and bounded
    {
        std::vector<float> in = sine(196.0f, 0.4f, N);
        for (int i = 0; i < N; ++i) in[(size_t)i] *= (i / 6000) % 2 ? 1.0f : 0.2f;
        Settings s = bypassed(); s.on[0] = s.on[1] = true; s.mode[0] = kOD; s.mode[1] = kDist; s.treble = kTbClassic;
        const auto stock = render(s, in);
        Settings b = s;
        b.bStarve = b.bVelcro = b.bOctave = b.bSqueal = b.bTouch = b.bCold = 127; b.bDiodes = kLed;
        const auto down = render(b, in);
        bool same = true;
        for (int i = 0; i < N; ++i) if (stock[(size_t)i] != down[(size_t)i]) { same = false; break; }
        CHECK(same, "Bend down: bit-identical to stock with every bend at max");
        b.bend = true;
        std::vector<float> r;
        const auto up = render(b, in, 97, &r);
        CHECK(finite(up) && finite(r) && peak(up, 0) < 2.5, "Bend up, everything max: finite, peak %.2f", peak(up, 0));
        double diff = 0;
        for (int i = 0; i < N; ++i) diff += std::fabs(up[(size_t)i] - stock[(size_t)i]);
        CHECK(diff / N > 0.01, "Bend up changes the sound (mean diff %.3f)", diff / N);
        for (int k = 0; k < 6; ++k)
        {
            Settings one = s; one.bend = true;
            float* f[6] = { &one.bStarve, &one.bVelcro, &one.bOctave, &one.bSqueal, &one.bTouch, &one.bCold };
            *f[k] = 100;
            const auto o = render(one, in);
            double dd = 0;
            for (int i = 0; i < N; ++i) dd += std::fabs(o[(size_t)i] - stock[(size_t)i]);
            CHECK(finite(o) && dd / N > 1e-3, "bend %d alone audible (mean diff %.4f)", k, dd / N);
        }
    }

    // 9. Block sizes do not matter (except tiny float ramps): render at 32 and 512
    {
        Settings s = bypassed(); s.on[0] = s.on[1] = true; s.mode[1] = kOD; s.gain[1] = 70;
        const auto in = sine(330.0f, 0.3f, N);
        const auto a = render(s, in, 32), b = render(s, in, 512);
        double d = 0;
        for (int i = 9600; i < N; ++i) d = std::max(d, (double)std::fabs(a[(size_t)i] - b[(size_t)i]));
        CHECK(d < 1e-3, "32- and 512-frame blocks agree (max diff %.2e)", d);
    }

    // 10. Silence in, silence out (stock), and a level sanity check at the default settings
    {
        Settings s; const auto z = render(s, std::vector<float>((size_t)N, 0.0f));
        CHECK(peak(z, 0) == 0.0, "silence in, silence out");
        const auto in = sine(220.0f, 0.25f, N);
        const double g = db(rms(render(s, in)) / rms(in));
        CHECK(g > -8 && g < 8, "default (channel 2 OD, noon) level %+.1f dB vs input", g);
    }

    // 11. CPU: both channels + booster, stereo, 128-frame blocks
    {
        const int secs = 10;
        const auto in = sine(110.0f, 0.3f, 48000);
        std::vector<float> L(128), R(128);
        {
            Settings d; Engine e0; e0.prepare(kFs); e0.set(d);
            const auto t = std::chrono::steady_clock::now();
            for (int k = 0; k < secs; ++k)
                for (int p = 0; p + 128 <= 48000; p += 128) e0.process(in.data() + p, in.data() + p, L.data(), R.data(), 128);
            std::printf("  info  CPU (x86, stereo, default: channel 2 only): %.2f %% of real time\n",
                        100.0 * std::chrono::duration<double>(std::chrono::steady_clock::now() - t).count() / secs);
        }
        Settings s; s.on[0] = s.on[1] = true; s.treble = kTbBright; s.mode[0] = kDist;
        Engine e; e.prepare(kFs); e.set(s);
        const auto t0 = std::chrono::steady_clock::now();
        for (int k = 0; k < secs; ++k)
            for (int p = 0; p + 128 <= 48000; p += 128) e.process(in.data() + p, in.data() + p, L.data(), R.data(), 128);
        const double el = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        std::printf("  info  CPU (x86, stereo, everything on): %.2f %% of real time\n", 100.0 * el / secs);
        s.bend = true; s.bSqueal = s.bStarve = s.bCold = s.bTouch = s.bOctave = s.bVelcro = 80; e.set(s);
        const auto t1 = std::chrono::steady_clock::now();
        for (int k = 0; k < secs; ++k)
            for (int p = 0; p + 128 <= 48000; p += 128) e.process(in.data() + p, in.data() + p, L.data(), R.data(), 128);
        const double el2 = std::chrono::duration<double>(std::chrono::steady_clock::now() - t1).count();
        std::printf("  info  CPU with every bend: %.2f %% of real time\n", 100.0 * el2 / secs);
    }

    std::printf(fails ? "\n%d FAILED\n" : "\nall passed\n", fails);
    return fails ? 1 : 0;
}
