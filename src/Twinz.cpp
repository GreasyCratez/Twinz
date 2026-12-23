// Twinz.cpp - Twinz: a two-channel transparent overdrive with a treble booster for standalone MPCs, in the style of
// the Brothers AM pedal, with every control on the pedal's own MIDI CC values.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/twinz_engine.h, the parameter list and CC map in src/twinz_params.h (both shared with the
// tests). This file feeds the engine, applies expression to the knobs the CONTROL dips pick, the MOTOBYP momentary
// footswitches, and the four preset slots (two on the preset toggle, two more with the BANK dip).
//
// Threads (the MoodRing 0.1.3 rules): Twinz never calls the host (the one exception: after a preset pick, see gc_preset_report.h) and never writes its own parameters.
//   * LEDs are drawn by the skin straight from Ch 1 On / Ch 2 On / Hi Gain.
//   * SAVE L / SAVE R act on any change of their parameter (each touch flips it), so nothing has to reset them.
//   * The preset toggle works like the pedal's: recalling a slot changes the sound, not the knobs on screen. Each
//     stored value plays until its control is moved, then the control takes over (audio thread only).
//   * prepare()/reset() can arrive on the UI thread while process() runs (host contract), so they only raise a flag
//     and the engine is reset at the start of the next block, on the audio thread.
//
// MIDI: the MPC gives effects no MIDI and drops plugin MIDI output (SDK host contract), so there is no MIDI code.
// The parameter values are the pedal's CC values; docs/CC-MAP.md shows how to drive the real pedal from an MPC MIDI
// track with the same numbers.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "twinz_engine.h"
#include "twinz_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>   // std::this_thread::yield only: Twinz starts no threads
#include <vector>

using namespace twzp;

namespace {
constexpr int kSlots = 4;   // bank A: slot 1 (R), slot 2 (L); bank B: slot 3 (R), slot 4 (L)
}

class Twinz : public mpc::Plugin
{
public:
    Twinz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, float def) { addParam(floatParam(id, name, 0.0f, 127.0f, def, "", 0)); };
        auto tri = [&](const char* id, const char* name, std::vector<std::string> c, int def) { addParam(choiceParam(id, name, std::move(c), def)); };
        auto sw = [&](const char* id, const char* name, bool def) { addParam(boolParam(id, name, def)); };
        addParam(floatParam("level", "Level", -24.0f, 12.0f, -1.0f, "dB", 1)   /* level-matched, 2026-12-06: trims only, default -1 dB */);
        // channel 1 (right half of the pedal)
        knob("gain1", "Gain 1", 40);
        knob("tone1", "Tone 1", 64);
        knob("vol1", "Vol 1", 64);
        tri("mode1", "Mode 1", { "Dist", "OD", "Boost" }, 2);         // as printed on the pedal, left to right
        // channel 2 (left half)
        knob("gain2", "Gain 2", 50);
        knob("tone2", "Tone 2", 64);
        knob("vol2", "Vol 2", 64);
        tri("mode2", "Mode 2", { "Boost", "OD", "Dist" }, 1);
        // hidden presence, treble booster, footswitches, preset toggle
        knob("pres1", "Presence 1", 0);
        knob("pres2", "Presence 2", 0);
        tri("treble", "Treble", { "Bright", "Off", "Classic" }, 1);  // full sun / off / half sun
        sw("on1", "Ch 1 On", false);
        sw("on2", "Ch 2 On", true);                                    // a fresh insert does something
        tri("preset", "Preset", { "Left", "Live", "Right" }, 1);
        // dip switches: CONTROL
        sw("dip_vol1", "Exp Vol 1", false);
        sw("dip_vol2", "Exp Vol 2", false);
        sw("dip_gain1", "Exp Gain 1", false);
        sw("dip_gain2", "Exp Gain 2", false);
        sw("dip_tone1", "Exp Tone 1", false);
        sw("dip_tone2", "Exp Tone 2", false);
        tri("dip_sweep", "Sweep", { "Bottom", "Top" }, 0);
        tri("dip_polarity", "Polarity", { "Fall", "Rise" }, 0);
        // dip switches: CUSTOMIZE
        sw("dip_higain1", "Hi Gain 1", false);
        sw("dip_higain2", "Hi Gain 2", false);
        sw("dip_moto1", "MotoByp 1", false);
        sw("dip_moto2", "MotoByp 2", false);
        sw("dip_plink1", "Pres Link 1", false);
        sw("dip_plink2", "Pres Link 2", false);
        sw("dip_master", "Master", false);
        sw("dip_bank", "Bank", false);
        // internal trimmers (treble booster)
        knob("tb_imped", "Impedance", 127);    // max clockwise: no added impedance
        knob("tb_out", "TB Output", 64);
        knob("tb_bias", "TB Bias", 64);
        // expression, MIDI, preset save, momentary footswitches
        knob("expr", "Expression", 0);
        sw("expactive", "Exp Active", false);
        addParam(intParam("midich", "MIDI Ch", 1, 16, 2));
        { Param p = boolParam("savel", "Save Left", false); p.automatable = false; addParam(p); }
        { Param p = boolParam("saver", "Save Right", false); p.automatable = false; addParam(p); }
        sw("hold1", "Ch 1 Hold", false);
        sw("hold2", "Ch 2 Hold", false);
        // BENT page: circuit bends. Plugin-only (no pedal CC); every one is inert while Bend is down.
        knob("b_starve", "Starve", 0);
        knob("b_velcro", "Velcro", 0);
        knob("b_octave", "Octave", 0);
        knob("b_squeal", "Squeal", 0);
        knob("b_touch", "Touch", 0);
        knob("b_cold", "Cold Joint", 0);
        tri("b_diodes", "Diodes", { "Si", "Ge", "LED" }, 0);
        sw("b_bend", "Bend", false);
        if (numParams() != kNumParams) mpc::log("Twinz: parameter count mismatch");

        for (int i = 0; i < kNumParams; ++i) { eff_[i].store(getNormalised(i)); held_[i].store(false); }
        for (auto& sl : slots_) { sl.valid.store(false); for (auto& v : sl.v) v.store(0.0f); }
        factorySlots();
        addPrograms();
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(true); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) audioReset();
        int ready = kStageReady;
        if (stage_.compare_exchange_strong(ready, kStageReading, std::memory_order_acq_rel))
        {
            applyStaged();
            stage_.store(kStageIdle, std::memory_order_release);
        }
        updatePresetHold();

        twz::Settings s;
        float g1 = eff(kGain1), t1 = eff(kTone1), v1 = eff(kVol1);
        float g2 = eff(kGain2), t2 = eff(kTone2), v2 = eff(kVol2);
        // expression (CC 100): moves the knobs whose CONTROL dips are on, inside the half SWEEP picks
        if (effBool(kExpOn))
        {
            const float w = eff(kExpr) / 127.0f;
            const bool top = effInt(kSweep) == 1, rise = effInt(kPolarity) == 1;
            auto ex = [&](int dip, float& v) { if (effBool(dip)) v = applyExp(v, w, top, rise); };
            ex(kXVol1, v1); ex(kXVol2, v2); ex(kXGain1, g1); ex(kXGain2, g2); ex(kXTone1, t1); ex(kXTone2, t2);
        }
        s.gain[0] = g1; s.tone[0] = t1; s.vol[0] = v1;
        s.gain[1] = g2; s.tone[1] = t2; s.vol[1] = v2;
        s.pres[0] = eff(kPres1); s.pres[1] = eff(kPres2);
        s.mode[0] = 2 - std::clamp(effInt(kMode1), 0, 2);               // Dist / OD / Boost -> engine order
        s.mode[1] = std::clamp(effInt(kMode2), 0, 2);
        const int tr = std::clamp(effInt(kTreble), 0, 2);
        s.treble = tr == 0 ? twz::kTbBright : (tr == 2 ? twz::kTbClassic : twz::kTbOff);
        // footswitches; MOTOBYP: holding the footswitch flips the channel for as long as it is held
        s.on[0] = getBool(kOn1) != (effBool(kMoto1) && getBool(kHold1));
        s.on[1] = getBool(kOn2) != (effBool(kMoto2) && getBool(kHold2));
        s.hiGain[0] = effBool(kHiGain1); s.hiGain[1] = effBool(kHiGain2);
        s.presLink[0] = effBool(kPLink1); s.presLink[1] = effBool(kPLink2);
        s.master = effBool(kMaster);
        s.imped = eff(kImped); s.tbOut = eff(kTbOut); s.tbBias = eff(kTbBias);
        s.level = std::pow(10.0f, eff(kLevel) / 20.0f);
        s.bend = effBool(kBend);
        s.bStarve = eff(kBStarve); s.bVelcro = eff(kBVelcro); s.bOctave = eff(kBOctave);
        s.bSqueal = eff(kBSqueal); s.bTouch = eff(kBTouch); s.bCold = eff(kBCold);
        s.bDiodes = std::clamp(effInt(kBDiodes), 0, 2);
        engine_.set(s);

        const int n = ctx.numFrames;
        const float* inL = ctx.numInputs > 0 ? ctx.inputs[0] : nullptr;
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : inL;
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        if (inL == nullptr)
        {
            std::fill(outL, outL + n, 0.0f);
            if (outR != outL) std::fill(outR, outR + n, 0.0f);
            return;
        }
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[32];
        const int iv = (int)std::lround(v);
        switch (index)
        {
            case kLevel: std::snprintf(buf, sizeof buf, "%+.1f dB", (double)v); out = buf; return true;
            case kImped:
                if (iv >= 127) { out = "None"; return true; }
                break;
            case kTbOut: case kTbBias:
                if (iv == 64) { out = "Noon"; return true; }
                break;
            case kSaveL: case kSaveR: out = ""; return true;
            case kBStarve: case kBVelcro: case kBOctave: case kBSqueal: case kBTouch: case kBCold:
                if (iv <= 0) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(v / 1.27f));
                out = buf; return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

    // ----- preset slots: saved with the project -----------------------------------------------------------------
    // "TWZ1" | u32 nParams | 4 x slot {u8 valid, f32 x n} | held {u8 x n} | held values {f32 x n}
    void saveExtraState(std::vector<uint8_t>& out) override
    {
        out.clear();
        auto put = [&](const void* p, size_t n) { const uint8_t* b = (const uint8_t*)p; out.insert(out.end(), b, b + n); };
        const uint32_t magic = kMagic, np = kNumParams;
        put(&magic, 4); put(&np, 4);
        for (const SlotA& sl : slots_)
        {
            const uint8_t valid = sl.valid.load() ? 1 : 0;
            put(&valid, 1);
            for (const auto& v : sl.v) { const float f = v.load(); put(&f, 4); }
        }
        for (const auto& h : held_) { const uint8_t b = h.load() ? 1 : 0; put(&b, 1); }
        for (const auto& e : eff_) { const float f = e.load(); put(&f, 4); }
    }

    void loadExtraState(const uint8_t* data, size_t size) override
    {
        uint32_t magic = 0, np = 0;
        if (data == nullptr || size < 8) return;
        std::memcpy(&magic, data, 4); std::memcpy(&np, data + 4, 4);
        // A state from an older version may hold fewer parameters (appended later): the rest keep their values.
        if (magic != kMagic || np == 0 || np > (uint32_t)kNumParams) return;
        const size_t slotBytes = 1 + sizeof(float) * np;
        if (size < 8 + kSlots * slotBytes + np * (1 + sizeof(float))) return;
        for (;;)   // take the staging buffer (UI thread, microseconds) unless the audio thread is reading it
        {
            int st = stage_.load(std::memory_order_acquire);
            if (st != kStageReading && stage_.compare_exchange_weak(st, kStageWriting, std::memory_order_acq_rel)) break;
            std::this_thread::yield();
        }
        size_t pos = 8;
        for (int k = 0; k < kSlots; ++k)
        {
            staged_.valid[k] = data[pos] != 0; pos += 1;
            for (int i = (int)np; i < kNumParams; ++i) staged_.v[k][i] = getNormalised(i);
            std::memcpy(staged_.v[k], data + pos, sizeof(float) * np); pos += sizeof(float) * np;
        }
        for (int i = 0; i < kNumParams; ++i) staged_.held[i] = i < (int)np && data[pos + i] != 0;
        pos += np;
        for (int i = (int)np; i < kNumParams; ++i) staged_.heldV[i] = getNormalised(i);
        std::memcpy(staged_.heldV, data + pos, sizeof(float) * np);
        stage_.store(kStageReady, std::memory_order_release);   // taken over by the audio thread (applyStaged)
    }

private:
    static constexpr uint32_t kMagic = 0x315A5754;   // "TWZ1"
    struct SlotA { std::atomic<bool> valid; std::atomic<float> v[kNumParams]; };
    struct Staged { bool valid[kSlots]; float v[kSlots][kNumParams]; bool held[kNumParams]; float heldV[kNumParams]; };

    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Twinz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('T', 'w', 'n', 'z');   // == "uid" in plugin.json
        i.version = 2000;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;   // the MPC drops plugin MIDI output and gives effects no MIDI (host contract)
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    // What a preset slot stores: every control and dip that shapes the sound (the pedal stores knobs and dips), not
    // the footswitch states, the toggle, BANK (it picks the slots), expression, the MIDI channel, save buttons or
    // the plugin's output Level.
    static bool inPreset(int i)
    {
        return i != kLevel && i != kOn1 && i != kOn2 && i != kPreset && i != kBank && i != kExpr && i != kExpOn &&
               i != kMidiCh && i != kSaveL && i != kSaveR && i != kHold1 && i != kHold2;
    }

    static int slotOf(int bank, int toggle) { return bank * 2 + (toggle == 2 ? 0 : 1); }   // R = 1 / 3, L = 2 / 4

    float eff(int i) const { return param(i).toPlain(eff_[i].load(std::memory_order_relaxed)); }
    int effInt(int i) const { return (int)std::lround(eff(i)); }
    bool effBool(int i) const { return eff(i) >= 0.5f; }

    // Audio thread only (MoodRing's preset toggle): moving it to L or R plays that slot's values without moving any
    // control; each held value is released as soon as its own control is touched. LIVE releases them all.
    void updatePresetHold()
    {
        const int bank = getBool(kBank) ? 1 : 0;
        for (int k = 0; k < 2; ++k)
        {
            const int p = k == 0 ? kSaveL : kSaveR;
            const float sv = getNormalised(p);
            if (sv == lastSave_[k]) continue;
            lastSave_[k] = sv;
            SlotA& sl = slots_[slotOf(bank, k == 0 ? 0 : 2)];
            for (int i = 0; i < kNumParams; ++i) sl.v[i].store(inPreset(i) ? eff_[i].load() : 0.0f);
            sl.valid.store(true);
        }
        const int pr = getInt(kPreset);
        if (pr != lastPreset_ || bank != lastBank_)
        {
            const bool bankOnly = pr == lastPreset_;
            lastPreset_ = pr; lastBank_ = bank;
            if (!(bankOnly && pr == 1))
            {
                const SlotA& sl = slots_[slotOf(bank, pr)];
                const bool recall = pr != 1 && sl.valid.load();
                for (int i = 0; i < kNumParams; ++i)
                {
                    const bool hold = recall && inPreset(i);
                    held_[i].store(hold);
                    if (hold) { eff_[i].store(sl.v[i].load()); heldAt_[i] = getNormalised(i); }
                }
            }
        }
        for (int i = 0; i < kNumParams; ++i)
        {
            const float cur = getNormalised(i);
            if (held_[i].load(std::memory_order_relaxed))
            {
                if (cur == heldAt_[i]) continue;          // control untouched: the slot keeps playing
                held_[i].store(false, std::memory_order_relaxed);
            }
            eff_[i].store(cur, std::memory_order_relaxed);
        }
    }

    void audioReset()
    {
        engine_.reset();
        lastSave_[0] = getNormalised(kSaveL); lastSave_[1] = getNormalised(kSaveR);
        lastPreset_ = getInt(kPreset);           // a loaded or restored toggle position recalls nothing by itself
        lastBank_ = getBool(kBank) ? 1 : 0;
        for (int i = 0; i < kNumParams; ++i) { held_[i].store(false); eff_[i].store(getNormalised(i)); }
    }

    void applyStaged()
    {
        for (int k = 0; k < kSlots; ++k)
        {
            for (int i = 0; i < kNumParams; ++i) slots_[k].v[i].store(staged_.v[k][i]);
            slots_[k].valid.store(staged_.valid[k]);
        }
        for (int i = 0; i < kNumParams; ++i)
        {
            const bool hold = staged_.held[i] && inPreset(i);
            held_[i].store(hold);
            if (hold) { eff_[i].store(staged_.heldV[i]); heldAt_[i] = getNormalised(i); }
        }
    }

    // ----- the four slots a fresh instance starts with (our own settings, not the pedal's factory ones) ---------
    struct KV { int p; float v; };
    std::vector<float> plainDefaults() const
    {
        std::vector<float> d((size_t)numParams());
        for (int i = 0; i < numParams(); ++i) d[(size_t)i] = param(i).def;
        return d;
    }

    void factorySlots()
    {
        auto slot = [&](int k, std::initializer_list<KV> kv) {
            std::vector<float> v = plainDefaults();
            for (const KV& x : kv) v[(size_t)x.p] = x.v;
            for (int i = 0; i < kNumParams; ++i) slots_[k].v[i].store(inPreset(i) ? param(i).toNormalised(v[(size_t)i]) : 0.0f);
            slots_[k].valid.store(true);
        };
        // bank A, R: a warm always-on drive with a hotter boost behind it
        slot(0, { { kMode2, 1 }, { kGain2, 52 }, { kTone2, 60 }, { kVol2, 70 }, { kMode1, 2 }, { kGain1, 34 }, { kTone1, 72 },
                  { kVol1, 84 }, { kHiGain1, 1 } });
        // bank A, L: overdrive into overdrive
        slot(1, { { kMode2, 1 }, { kGain2, 44 }, { kTone2, 66 }, { kVol2, 66 }, { kMode1, 1 }, { kGain1, 64 }, { kTone1, 58 },
                  { kVol1, 76 } });
        // bank B, R: everything up
        slot(2, { { kMode2, 2 }, { kGain2, 100 }, { kTone2, 70 }, { kVol2, 58 }, { kMode1, 0 }, { kGain1, 110 }, { kTone1, 64 },
                  { kVol1, 70 }, { kHiGain1, 1 }, { kHiGain2, 1 }, { kTreble, 2 } });
        // bank B, L: bright booster into distortion into overdrive
        slot(3, { { kMode2, 1 }, { kGain2, 56 }, { kTone2, 76 }, { kVol2, 66 }, { kMode1, 0 }, { kGain1, 70 }, { kTone1, 70 },
                  { kVol1, 70 }, { kTreble, 0 } });
    }

    // ----- factory programs (MPC programs) ---------------------------------------------------------------------
    void addPrograms()
    {
        const std::vector<float> def = plainDefaults();
        auto prog = [&](const char* name, std::initializer_list<KV> kv) {
            std::vector<float> v = def;
            for (const KV& x : kv) v[(size_t)x.p] = x.v;
            addProgram(name, v);
        };
        prog("Init", {});
        prog("Edge of Breakup", { { kOn2, 1 }, { kMode2, 1 }, { kGain2, 34 }, { kTone2, 70 }, { kVol2, 72 } });
        prog("Clean Push", { { kOn1, 1 }, { kOn2, 0 }, { kMode1, 2 }, { kGain1, 20 }, { kTone1, 76 }, { kVol1, 80 } });
        prog("Double Boost", { { kOn1, 1 }, { kOn2, 1 }, { kMode1, 2 }, { kMode2, 0 }, { kGain1, 30 }, { kGain2, 40 }, { kVol1, 72 },
                               { kVol2, 62 }, { kMaster, 1 } });
        prog("Boost Into Drive", { { kOn1, 1 }, { kOn2, 1 }, { kMode1, 2 }, { kGain1, 44 }, { kVol1, 90 }, { kMode2, 1 }, { kGain2, 56 },
                                   { kVol2, 58 }, { kLevel, -2 } });
        prog("Drive Lifter", { { kOn1, 1 }, { kOn2, 1 }, { kMode1, 1 }, { kGain1, 64 }, { kVol1, 66 }, { kMode2, 0 }, { kGain2, 30 },
                               { kTone2, 96 }, { kVol2, 66 }, { kLevel, -1.5f } });
        prog("Treble Cleans", { { kOn1, 1 }, { kOn2, 0 }, { kMode1, 2 }, { kGain1, 24 }, { kTone1, 64 }, { kVol1, 72 }, { kTreble, 2 } });
        prog("Treble Snarl", { { kOn1, 1 }, { kOn2, 0 }, { kMode1, 0 }, { kGain1, 80 }, { kTone1, 60 }, { kVol1, 64 }, { kTreble, 2 },
                               { kHiGain1, 1 } });
        prog("Wall of Drive", { { kOn1, 1 }, { kOn2, 1 }, { kMode1, 0 }, { kMode2, 0 }, { kGain1, 70 }, { kGain2, 46 }, { kVol1, 64 },
                                { kVol2, 58 }, { kTreble, 2 } });
        prog("Overflow", { { kOn1, 1 }, { kOn2, 1 }, { kMode1, 0 }, { kMode2, 2 }, { kGain1, 118 }, { kGain2, 110 }, { kVol1, 60 },
                           { kVol2, 52 }, { kHiGain1, 1 }, { kHiGain2, 1 } });
        prog("Synth Sheen", { { kOn2, 1 }, { kMode2, 1 }, { kGain2, 40 }, { kTone2, 84 }, { kVol2, 70 }, { kPLink2, 1 }, { kLevel, -1.5f } });
        prog("Drum Crunch", { { kOn2, 1 }, { kMode2, 2 }, { kGain2, 72 }, { kTone2, 70 }, { kVol2, 60 }, { kPres2, 40 } });
        prog("Bent: Dying Battery", { { kOn2, 1 }, { kMode2, 1 }, { kGain2, 70 }, { kVol2, 66 }, { kBend, 1 }, { kBStarve, 96 },
                                      { kBDiodes, 1 } });
        prog("Bent: Feedback Howl", { { kOn1, 1 }, { kOn2, 1 }, { kMode1, 1 }, { kGain1, 80 }, { kMode2, 2 }, { kGain2, 70 }, { kVol2, 54 },
                                      { kBend, 1 }, { kBSqueal, 70 }, { kBOctave, 50 } });
        prog("Bent: Cold Solder", { { kOn2, 1 }, { kMode2, 2 }, { kGain2, 90 }, { kVol2, 58 }, { kBend, 1 }, { kBCold, 80 }, { kBVelcro, 60 },
                                    { kBTouch, 30 } });
    }

    twz::Engine engine_;
    double fs_ = 48000.0;
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
    SlotA slots_[kSlots];
    std::atomic<float> eff_[kNumParams];
    std::atomic<bool> held_[kNumParams];
    float heldAt_[kNumParams] = {};
    float lastSave_[2] = { 0.0f, 0.0f };
    int lastPreset_ = 1, lastBank_ = 0;
    enum { kStageIdle, kStageWriting, kStageReady, kStageReading };
    Staged staged_{};
    std::atomic<int> stage_{ kStageIdle };
};

GC_PLUGIN_ENTRY(Twinz)
