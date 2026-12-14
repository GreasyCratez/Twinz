// twinz_engine.h - the Twinz DSP: treble booster -> channel 1 -> channel 2, at twice the sample rate.
//
// SPDX-License-Identifier: MIT. All DSP here is original (no third-party code).
//
// Signal flow (one chain per stereo side; the pedal is mono, Twinz runs it twice as dual mono):
//
//   in -> 2x upsample -> [TREBLE BOOSTER] -> [CHANNEL 1] -> [CHANNEL 2] -> 2x downsample -> LEVEL -> out
//                        (only while ch 1 is on      x VOL 1        x VOL 2
//                         and the toggle is not OFF)
//
// TREBLE BOOSTER   Rangemaster-style single transistor stage: the input is high-passed hard (the small input cap),
//                  boosted and saturated asymmetrically (the transistor's bias point), then rolled off on top.
//                  CLASSIC (half sun) leans on the upper mids, BRIGHT (full sun) sits higher and cuts more.
//                  Trimmers: IMPEDANCE (counter-clockwise adds input resistance: the corner moves down and the
//                  stage gets smoother, as after a buffer), OUTPUT (level into channel 1, noon = a small bump),
//                  BIAS (noon = classic lopsided break-up; clockwise = more headroom, symmetric; counter-clockwise =
//                  starved and gated).
// CHANNEL n        A transparent-overdrive op-amp stage: the gain applies only above ~720 Hz (the cap in the
//                  feedback leg, the classic mid push) and its top end closes as the gain rises (the feedback cap).
//                  BOOST: no diodes, the op-amp rails clip a loud clean boost. OD: diodes in the feedback loop, soft
//                  clipping that leaves the clean signal on top (transparent). DIST: diodes to ground after the
//                  stage, hard and compressed. HI GAIN: x1.25 gain. Then the passive treble-cut TONE, the hidden
//                  PRESENCE high shelf (PRES LINK: TONE drives it too) and VOL.
// MASTER           VOL 2 sets the output at all times: with only channel 1 on, VOL 1 is ignored and VOL 2 is the
//                  level; with both on, it works as usual. Both off is true bypass (unity).
//
// Realtime: no allocation, no locks, no I/O. Work is done in chunks of at most kChunk frames. Filter coefficients
// are recomputed once per chunk; gains ramp linearly across the chunk. No transcendental maths per sample (sqrt only).

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace twz {

constexpr int kChunk = 256;          // frames per internal chunk (input rate)
constexpr float kPi = 3.14159265358979f;

enum Mode { kBoost = 0, kOD = 1, kDist = 2 };
enum Treble { kTbOff = 0, kTbClassic = 1, kTbBright = 2 };
enum Diodes { kSi = 0, kGe = 1, kLed = 2 };

struct Settings
{
    float gain[2] = { 40, 50 }, tone[2] = { 64, 64 }, vol[2] = { 64, 64 }, pres[2] = { 0, 0 };   // 0..127
    int mode[2] = { kBoost, kOD };
    bool on[2] = { false, true };
    bool hiGain[2] = { false, false };
    bool presLink[2] = { false, false };
    bool master = false;
    int treble = kTbOff;
    float imped = 127, tbOut = 64, tbBias = 64;   // trimmers, 0..127
    float level = 1.0f;                           // linear output trim
    // BENT (ignored while bend is false)
    bool bend = false;
    float bStarve = 0, bVelcro = 0, bOctave = 0, bSqueal = 0, bTouch = 0, bCold = 0;   // 0..127
    int bDiodes = kSi;
};

// ---------------------------------------------------------------------------------------------------------------
// Small building blocks
// ---------------------------------------------------------------------------------------------------------------
inline float softSat(float a) { return a / std::sqrt(1.0f + a * a); }                 // smooth, tanh-like
inline float hardSat(float a) { return a / std::sqrt(std::sqrt(1.0f + a * a * a * a)); }  // sharper knee

// Topology-preserving one-pole: lp() returns the low-pass, the high-pass is x - lp.
struct OnePole
{
    float g = 0.5f, s = 0.0f;
    void set(float fc, float fs)
    {
        fc = std::clamp(fc, 5.0f, 0.45f * fs);
        const float t = std::tan(kPi * fc / fs);
        g = t / (1.0f + t);
    }
    float lp(float x) { const float v = (x - s) * g; const float y = v + s; s = y + v; return y; }
    float hp(float x) { return x - lp(x); }
    void reset() { s = 0.0f; }
};

// TPT state-variable band-pass (BENT squeal only)
struct Svf
{
    float g = 0.1f, k = 1.0f, a1 = 0, a2 = 0, a3 = 0, s1 = 0, s2 = 0;
    void set(float fc, float q, float fs)
    {
        g = std::tan(kPi * std::clamp(fc, 20.0f, 0.45f * fs) / fs);
        k = 1.0f / std::max(0.3f, q);
        a1 = 1.0f / (1.0f + g * (g + k)); a2 = g * a1; a3 = g * a2;
    }
    float bp(float x)
    {
        const float v3 = x - s2, v1 = a1 * s1 + a2 * v3, v2 = s2 + a2 * s1 + a3 * v3;
        s1 = 2.0f * v1 - s1; s2 = 2.0f * v2 - s2;
        return v1;
    }
    void reset() { s1 = s2 = 0.0f; }
};

struct Rng
{
    uint32_t s = 0x9e3779b9u;
    uint32_t next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; }
    float uni() { return (float)(next() >> 8) * (1.0f / 16777216.0f); }          // 0..1
    float bi() { return uni() * 2.0f - 1.0f; }                                       // -1..1
};

// 2x halfband resampler (47 taps, windowed sinc). Up: one input sample -> two output samples. Down: two -> one.
struct Halfband
{
    static constexpr int kTaps = 47, kHalf = 23, kOdd = 24;   // 24 non-zero odd-offset taps + the centre (0.5)
    float c[kOdd] = {};
    // up: history of input samples; down: history of 2x samples. Doubled buffers avoid a modulo in the loop.
    float upH[2 * kOdd] = {};
    int upPos = 0;
    float dnH[2 * kTaps] = {};
    int dnPos = 0;

    void design()
    {
        for (int j = 0; j < kOdd; ++j)
        {
            const int n = 2 * j - kHalf;                 // odd offsets -23, -21, ..., 23
            const double x = n * 0.5 * 3.14159265358979;
            const double sinc = std::sin(x) / x;
            const double w = 0.42 + 0.5 * std::cos(3.14159265358979 * n / (kHalf + 1)) +
                             0.08 * std::cos(2.0 * 3.14159265358979 * n / (kHalf + 1));
            c[j] = (float)(0.5 * sinc * w);
        }
        double sum = 0.5;
        for (float v : c) sum += v;
        for (float& v : c) v = (float)(v * 0.5 / (sum - 0.5));   // odd taps sum to 0.5: unity DC gain
        reset();
    }
    void reset() { std::memset(upH, 0, sizeof upH); std::memset(dnH, 0, sizeof dnH); upPos = dnPos = 0; }

    // x -> (y0, y1) in time order: y0 = x delayed by 12 samples, y1 = the point half a sample later (interpolated).
    // With down() this makes a whole-sample delay of 23 input samples.
    void up(float x, float& y0, float& y1)
    {
        upPos = upPos == 0 ? kOdd - 1 : upPos - 1;
        upH[upPos] = upH[upPos + kOdd] = x;
        const float* h = upH + upPos;                    // h[0] = newest
        float acc = 0.0f;
        for (int j = 0; j < kOdd; ++j) acc += c[j] * h[j];
        y0 = h[kHalf / 2 + 1];
        y1 = 2.0f * acc;
    }

    float down(float a, float b)                         // a then b, oldest first
    {
        push(a);
        push(b);
        const float* h = dnH + dnPos;                    // h[0] = newest (b)
        float acc = 0.5f * h[kHalf];
        for (int j = 0; j < kOdd; ++j) acc += c[j] * h[2 * j];
        return acc;
    }

private:
    void push(float v)
    {
        dnPos = dnPos == 0 ? kTaps - 1 : dnPos - 1;
        dnH[dnPos] = dnH[dnPos + kTaps] = v;
    }
};

// ---------------------------------------------------------------------------------------------------------------
// Per-chunk coefficients, shared by both stereo sides
// ---------------------------------------------------------------------------------------------------------------
struct ChanCoef
{
    int mode = kOD;
    float gx0 = 0, gx1 = 0;         // extra gain (G - 1), ramped
    float rail = 4.0f, vd = 0.55f;  // clip levels
    float toneK = 1.0f;             // treble-cut blend (0 = all low-pass, 1 = flat)
    float pres = 0.0f;              // presence shelf amount
    float fcFb = 16000.0f, fcTone = 1100.0f;
};

struct TbCoef
{
    float fcHp = 1800.0f, fcLp = 8000.0f;
    float lo = 0.25f, hi = 5.0f, head = 1.15f, bias = 0.3f, out = 1.0f;
};

// ---------------------------------------------------------------------------------------------------------------
// One stereo side
// ---------------------------------------------------------------------------------------------------------------
struct Side
{
    // treble booster
    OnePole tbHp, tbHp2, tbLp;
    // channels
    OnePole inHp[2], gainHp[2], gainLp[2], toneLp[2], presHp[2], topLp[2], dcOut[2];
    // bends
    OnePole octDc;
    Svf squealBp;
    float squealBuf[1024] = {};
    int squealPos = 0;
    float lastOut = 0.0f;
    float env = 0.0f;
    Rng rng;

    void reset()
    {
        tbHp.reset(); tbHp2.reset(); tbLp.reset(); octDc.reset(); squealBp.reset();
        for (int c = 0; c < 2; ++c) { inHp[c].reset(); gainHp[c].reset(); gainLp[c].reset(); toneLp[c].reset(); presHp[c].reset(); topLp[c].reset(); dcOut[c].reset(); }
        std::memset(squealBuf, 0, sizeof squealBuf);
        squealPos = 0; lastOut = 0.0f; env = 0.0f;
    }
};

class Engine
{
public:
    void prepare(float fs)
    {
        fs_ = fs > 1000.0f ? fs : 48000.0f;
        fs2_ = 2.0f * fs_;
        for (int s = 0; s < 2; ++s) { hbUp_[s].design(); hbDn_[s].design(); }
        envA_ = 1.0f - std::exp(-1.0f / (0.002f * fs2_));
        envR_ = 1.0f - std::exp(-1.0f / (0.120f * fs2_));
        fadeStep_ = 1.0f / (0.012f * fs2_);
        humW_ = 2.0f * kPi * 50.0f / fs2_;
        side_[0].rng.s = 0x1234567u; side_[1].rng.s = 0x7654321u;
        reset();
    }

    void reset()
    {
        for (int s = 0; s < 2; ++s) { side_[s].reset(); hbUp_[s].reset(); hbDn_[s].reset(); }
        haveSettings_ = false;
        humC_ = 1.0f; humS_ = 0.0f;
        coldGain_ = 1.0f; coldLeft_ = 0; wobble_ = 0.0f; wobbleT_ = 0.0f; wobbleCnt_ = 0;
        bendRng_.s = 0xC0FFEEu;
    }

    void set(const Settings& s) { next_ = s; }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        int done = 0;
        while (done < n)
        {
            const int m = std::min(kChunk, n - done);
            chunk(inL + done, inR + done, outL + done, outR + done, m);
            done += m;
        }
    }

    // exposed for tests
    static float volGain(float v) { const float t = std::clamp(v, 0.0f, 127.0f) / 127.0f; return 3.0f * t * t; }   // noon -2.4 dB, max +9.5 dB
    static float gainOf(float g, int mode, bool hi)
    {
        const float t = std::clamp(g, 0.0f, 127.0f) / 127.0f;
        const float taper = t * t * (0.35f + 0.65f * t);            // audio-ish taper, no pow
        const float gmax = mode == kBoost ? 30.0f : 64.0f;
        return 1.0f + gmax * taper * (hi ? 1.25f : 1.0f);
    }

private:
    // ---- per-chunk coefficient update --------------------------------------------------------------------------
    void coefs(const Settings& s)
    {
        for (int c = 0; c < 2; ++c)
        {
            ChanCoef& k = cc_[c];
            k.mode = std::clamp(s.mode[c], 0, 2);
            const float G = gainOf(s.gain[c], k.mode, s.hiGain[c]);
            k.gx0 = k.gx1;
            k.gx1 = G - 1.0f;
            k.fcFb = std::clamp(18000.0f / (1.0f + G / 10.0f), 3200.0f, 18000.0f);   // feedback cap closes the top
            k.rail = 4.0f;
            k.vd = k.mode == kDist ? 0.50f : 0.55f;
            const float tn = std::clamp(s.tone[c], 0.0f, 127.0f) / 127.0f;
            k.toneK = 0.10f + 1.10f * tn * std::sqrt(tn);                        // 0.1 (dark) .. 1.2 (bright)
            k.fcTone = 1100.0f;
            float p = std::clamp(s.pres[c], 0.0f, 127.0f) / 127.0f;
            if (s.presLink[c]) p = std::max(p, tn);
            k.pres = 2.0f * p;                                                    // up to ~ +9.5 dB above 3.5 kHz
            if (s.bend)
            {
                const float dm = s.bDiodes == kGe ? 0.5f : (s.bDiodes == kLed ? 2.8f : 1.0f);
                k.vd *= dm;
            }
        }
        // treble booster
        TbCoef& t = tb_;
        const bool bright = s.treble == kTbBright;
        const float imp = std::clamp(s.imped, 0.0f, 127.0f) / 127.0f;            // 1 = no added impedance
        t.fcHp = (bright ? 3000.0f : 1600.0f) * (0.45f + 0.55f * imp);
        t.fcLp = bright ? 11000.0f : 7500.0f;
        t.lo = bright ? 0.16f : 0.24f;
        t.hi = (bright ? 7.0f : 5.5f) * (0.75f + 0.25f * imp);
        const float bt = std::clamp(s.tbBias, 0.0f, 127.0f) / 127.0f;
        t.head = 0.7f + 0.9f * bt;
        t.bias = 0.6f * (1.0f - bt);
        const float ot = std::clamp(s.tbOut, 0.0f, 127.0f) / 127.0f - 0.5f;     // noon = 0
        t.out = 1.0f + ot * (ot > 0 ? 6.0f : 1.5f);                              // 0.25 .. 4
        for (int sd = 0; sd < 2; ++sd)
        {
            Side& S = side_[sd];
            S.tbHp.set(t.fcHp, fs2_);
            S.tbHp2.set(90.0f, fs2_);
            S.tbLp.set(t.fcLp, fs2_);
            for (int c = 0; c < 2; ++c)
            {
                S.inHp[c].set(25.0f, fs2_);
                S.gainHp[c].set(720.0f, fs2_);
                S.gainLp[c].set(cc_[c].fcFb, fs2_);
                S.toneLp[c].set(cc_[c].fcTone, fs2_);
                S.presHp[c].set(3500.0f, fs2_);
                S.topLp[c].set(cc_[c].mode == kBoost ? 16000.0f : 12000.0f, fs2_);
                S.dcOut[c].set(8.0f, fs2_);
            }
            S.octDc.set(18.0f, fs2_);
            if (s.bend) S.squealBp.set(500.0f + 2500.0f * cc_[1].toneK / 1.2f, 6.0f, fs2_);
        }
        // fades and output gains (targets; ramped per sample)
        const bool tbOn = s.on[0] && s.treble != kTbOff;
        fadeT_[0] = s.on[0] ? 1.0f : 0.0f;
        fadeT_[1] = s.on[1] ? 1.0f : 0.0f;
        tbT_ = tbOn ? 1.0f : 0.0f;
        const float v1 = volGain(s.vol[0]), v2 = volGain(s.vol[1]);
        vol1T_ = (s.master && !s.on[1]) ? 1.0f : v1;          // MASTER: VOL 1 counts only when both channels are on
        vol2T_ = v2;
        postT_ = (s.master && s.on[0] && !s.on[1]) ? v2 : 1.0f;
        levelT_ = s.level;
    }

    // ---- one chunk ------------------------------------------------------------------------------------------------
    void chunk(const float* inL, const float* inR, float* outL, float* outR, int m)
    {
        const Settings& s = next_;
        coefs(s);
        if (!haveSettings_)
        {
            haveSettings_ = true;
            for (int c = 0; c < 2; ++c) { fade_[c] = fadeT_[c]; cc_[c].gx0 = cc_[c].gx1; }
            tbFade_ = tbT_; vol1_ = vol1T_; vol2_ = vol2T_; post_ = postT_; level_ = levelT_;
        }
        const int m2 = 2 * m;
        const float inv = 1.0f / (float)m2;
        // per-sample ramps (identical for both sides)
        const float vol1d = (vol1T_ - vol1_) * inv, vol2d = (vol2T_ - vol2_) * inv, postd = (postT_ - post_) * inv;
        const float lvd = (levelT_ - level_) / (float)m;
        const bool bend = s.bend;
        if (bend) bendBlock(s, m2);

        for (int sd = 0; sd < 2; ++sd)
        {
            const float* in = sd == 0 ? inL : inR;
            float* out = sd == 0 ? outL : outR;
            Side& S = side_[sd];
            Halfband& U = hbUp_[sd];
            Halfband& D = hbDn_[sd];
            for (int i = 0; i < m; ++i) U.up(in[i], buf_[2 * i], buf_[2 * i + 1]);

            float f0 = fade_[0], f1 = fade_[1], ft = tbFade_;
            float g1 = cc_[0].gx0, g2 = cc_[1].gx0;
            const float g1d = (cc_[0].gx1 - cc_[0].gx0) * inv, g2d = (cc_[1].gx1 - cc_[1].gx0) * inv;
            float v1 = vol1_, v2 = vol2_, po = post_;
            for (int j = 0; j < m2; ++j)
            {
                float x = buf_[j];
                if (bend) x = bendIn(S, x, j);
                // treble booster (linked to channel 1)
                if (ft > 0.0f || tbT_ > 0.0f)
                {
                    const float t = trebleBoost(S, x);
                    x += (t - x) * ft;
                }
                // channel 1
                if (f0 > 0.0f || fadeT_[0] > 0.0f)
                {
                    const float y = channel(S, 0, x, g1, bend) * v1;
                    x += (y - x) * f0;
                }
                if (bend && s.bOctave > 0.0f)
                {
                    const float r = std::fabs(x);
                    x += (s.bOctave / 127.0f) * 1.6f * (r - S.octDc.lp(r));
                }
                // channel 2
                if (f1 > 0.0f || fadeT_[1] > 0.0f)
                {
                    const float y = channel(S, 1, x, g2, bend) * v2;
                    x += (y - x) * f1;
                }
                x *= po;
                if (bend) x = bendOut(S, x, j);
                buf_[j] = x;
                // ramps
                f0 += std::clamp(fadeT_[0] - f0, -fadeStep_, fadeStep_);
                f1 += std::clamp(fadeT_[1] - f1, -fadeStep_, fadeStep_);
                ft += std::clamp(tbT_ - ft, -fadeStep_, fadeStep_);
                g1 += g1d; g2 += g2d; v1 += vol1d; v2 += vol2d; po += postd;
            }
            float lv = level_;
            for (int i = 0; i < m; ++i)
            {
                out[i] = D.down(buf_[2 * i], buf_[2 * i + 1]) * lv;
                lv += lvd;
            }
            if (sd == 1)
            {
                fade_[0] = f0; fade_[1] = f1; tbFade_ = ft;
                vol1_ = vol1T_; vol2_ = vol2T_; post_ = postT_; level_ = levelT_;
            }
        }
        cc_[0].gx0 = cc_[0].gx1; cc_[1].gx0 = cc_[1].gx1;
    }

    float trebleBoost(Side& S, float x)
    {
        const TbCoef& t = tb_;
        const float h = S.tbHp.hp(x);
        float v = t.lo * x + t.hi * h;
        v = S.tbHp2.hp(v);                                         // the stage keeps little bass
        const float a = v / t.head;
        const float y = t.head * (softSat(a + t.bias) - softSat(t.bias));
        return S.tbLp.lp(y) * t.out;
    }

    float channel(Side& S, int c, float x, float gx, bool bend)
    {
        const ChanCoef& k = cc_[c];
        x = S.inHp[c].hp(x);
        // gain only above the feedback-leg corner, top end closed by the feedback cap
        const float u = gx * S.gainLp[c].lp(S.gainHp[c].hp(x));
        float rail = k.rail;
        float vd = k.vd;
        if (bend && sag_ < 1.0f) { rail *= sag_; vd *= 0.4f + 0.6f * sag_; }
        float y;
        switch (k.mode)
        {
            case kBoost: y = rail * softSat((x + u) / rail); break;
            case kOD:    y = x + vd * softSat(u / vd); y = rail * softSat(y / rail); break;
            default:
            {
                const float v = rail * softSat((x + u) / rail);
                y = vd * hardSat(v / vd);
                break;
            }
        }
        if (bend && velcro_ > 0.0f)                                // crossover dead zone (cut bias resistor)
        {
            const float dz = velcro_ * vd;
            y = y > dz ? y - dz : (y < -dz ? y + dz : 0.0f);
            y *= 1.0f + velcro_ * 1.5f;
        }
        y = S.topLp[c].lp(y);
        // passive treble cut (TONE), hidden PRESENCE shelf
        const float lp = S.toneLp[c].lp(y);
        y = lp + k.toneK * (y - lp);
        y += k.pres * S.presHp[c].hp(y);
        return S.dcOut[c].hp(y);
    }

    // ---- BENT ------------------------------------------------------------------------------------------------------
    // Shared per-chunk state: cold-joint drop-outs (one bad joint for both sides), the Touch wobble.
    void bendBlock(const Settings& s, int m2)
    {
        velcro_ = s.bVelcro / 127.0f * 0.5f;
        starve_ = s.bStarve / 127.0f;
        touch_ = s.bTouch / 127.0f;
        cold_ = s.bCold / 127.0f;
        squeal_ = s.bSqueal / 127.0f;
        // Touch: a slow random wander of the gain (a finger on the board)
        wobbleCnt_ -= m2;
        if (wobbleCnt_ <= 0)
        {
            wobbleT_ = bendRng_.bi();
            wobbleCnt_ = (int)(fs2_ * (0.08f + 0.4f * bendRng_.uni()));
        }
        wobble_ += (wobbleT_ - wobble_) * 0.15f;
        for (int c = 0; c < 2; ++c) cc_[c].gx1 *= 1.0f + 0.35f * touch_ * wobble_;
        // Cold Joint: per-sample gain envelope with drop-outs
        for (int j = 0; j < m2; ++j)
        {
            if (coldLeft_ > 0)
                --coldLeft_;
            else if (cold_ > 0.0f && bendRng_.uni() < cold_ * cold_ * 8.0f / fs2_)
                coldLeft_ = (int)(fs2_ * (0.004f + 0.11f * bendRng_.uni()));
            const float target = coldLeft_ > 0 ? 0.03f : 1.0f;
            coldGain_ += (target - coldGain_) * 0.02f;
            coldEnv_[j] = coldGain_;
        }
        // hum oscillator renormalised once per chunk
        const float r = 1.0f / std::sqrt(humC_ * humC_ + humS_ * humS_);
        humC_ *= r; humS_ *= r;
        humStart_[0] = humC_; humStart_[1] = humS_;
        float hc = humC_, hs = humS_;
        const float cw = std::cos(humW_), sw = std::sin(humW_);
        for (int j = 0; j < m2; ++j)
        {
            humBuf_[j] = hs + 0.35f * (2.0f * hs * hc) ;                  // 50 Hz + a little 100 Hz
            const float nc = hc * cw - hs * sw;
            hs = hs * cw + hc * sw; hc = nc;
        }
        humC_ = hc; humS_ = hs;
    }

    float bendIn(Side& S, float x, int j)
    {
        // Touch: hum and hiss from body contacts on the input
        if (touch_ > 0.0f) x += touch_ * (0.02f * humBuf_[j] + 0.004f * S.rng.bi());
        // Squeal: the output fed back to the input through a resonant band and a short wire delay
        if (squeal_ > 0.0f)
        {
            const int len = 600;                                           // ~3 ms at 2x 96k, ~6 ms at 2x 48k
            const int rd = (S.squealPos + 1024 - len) & 1023;
            x += squeal_ * 1.4f * S.squealBp.bp(S.squealBuf[rd]);
        }
        // Starve: the supply sags with the input level
        const float a = std::fabs(x);
        S.env += (a - S.env) * (a > S.env ? envA_ : envR_);
        sag_ = 1.0f - 0.85f * starve_ * std::min(1.0f, S.env * 4.0f);
        return x;
    }

    float bendOut(Side& S, float x, int j)
    {
        // Starve: sputter, the gate closes as the battery dies
        if (starve_ > 0.0f)
        {
            const float thr = 0.03f * starve_;
            const float g = std::min(1.0f, S.env / (thr + 1e-6f));
            x *= g * g;
        }
        if (cold_ > 0.0f)
        {
            x *= coldEnv_[j];
            if (S.rng.uni() < cold_ * 0.0006f) x += 0.25f * S.rng.bi();    // crackle
        }
        // a bent pedal still must not explode: the squeal loop feeds back the saturated output, so the loop stays
        // bounded however hard the drive runs (feeding back the raw value let it grow to inf / NaN)
        const float y = 2.0f * softSat(x * 0.5f);
        S.squealBuf[S.squealPos] = y;
        S.squealPos = (S.squealPos + 1) & 1023;
        return y;
    }

    float fs_ = 48000.0f, fs2_ = 96000.0f;
    Settings next_;
    bool haveSettings_ = false;
    Side side_[2];
    Halfband hbUp_[2], hbDn_[2];
    ChanCoef cc_[2];
    TbCoef tb_;
    float buf_[2 * kChunk] = {};
    float fade_[2] = { 0, 0 }, fadeT_[2] = { 0, 0 }, tbFade_ = 0, tbT_ = 0, fadeStep_ = 0.001f;
    float vol1_ = 1, vol1T_ = 1, vol2_ = 1, vol2T_ = 1, post_ = 1, postT_ = 1, level_ = 1, levelT_ = 1;
    // bends
    float envA_ = 0.01f, envR_ = 0.001f;
    float sag_ = 1.0f, velcro_ = 0, starve_ = 0, touch_ = 0, cold_ = 0, squeal_ = 0;
    float humW_ = 0.003f, humC_ = 1.0f, humS_ = 0.0f, humStart_[2] = { 1, 0 };
    float humBuf_[2 * kChunk] = {}, coldEnv_[2 * kChunk] = {};
    float coldGain_ = 1.0f, wobble_ = 0, wobbleT_ = 0;
    int coldLeft_ = 0, wobbleCnt_ = 0;
    Rng bendRng_;
};

}  // namespace twz
