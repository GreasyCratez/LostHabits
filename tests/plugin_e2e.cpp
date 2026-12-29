// plugin_e2e.cpp - end-to-end check of the REAL Lost Habits library, driven through the VST2 interface the way the
// MPC drives it. Issue #1: picking a preset in the MPC's PRESET menu must move the knobs on the screen.
//
//   * a program pick changes nothing on the host's side while the host is still inside effSetProgram;
//   * 150 ms after the pick the knobs that moved, and only those, are reported with audioMasterAutomate (with the
//     program's values), 8 a block at most, then one audioMasterUpdateDisplay, all from inside processReplacing;
//   * flipping fast through presets is reported once, at the end;
//   * the host echoing each report back through setParameter (the MPC does) changes no value and loops nowhere;
//   * no host calls for a pick in the 2 s after effOpen or a state load (the MPC picks program 0 itself on open);
//   * a parameter the host writes is never reported back (the Q-Link lesson in mpc-vst-plugins' NOTES.md).
//
//   g++ -std=c++17 -O2 -Wall -I<sdk>/framework -Isrc tests/plugin_e2e.cpp -ldl -lpthread -o plugin_e2e
//   ./plugin_e2e build/native/lost-habits.so            (tools/check_linux.sh runs it)
#include "mpc_vst2_abi.h"

#include <dlfcn.h>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

namespace {

int failures = 0;
#define CHECK(cond, ...) do { std::printf("%s  ", (cond) ? "PASS" : "FAIL"); std::printf(__VA_ARGS__); std::printf("\n"); \
                              if (!(cond)) ++failures; } while (0)

AEffect* fx = nullptr;
bool inProcess = false, inDispatcher = false;
int automates = 0, automatesOutsideProcess = 0, updateDisplays = 0, otherCalls = 0, mostInABlock = 0;
std::vector<int> automatesPerParam;
std::vector<float> automateValue;
bool echoing = true;

VstIntPtr host(AEffect* e, VstInt32 op, VstInt32 index, VstIntPtr, void*, float opt)
{
    switch (op)
    {
        case audioMasterVersion: return 2400;
        case audioMasterGetTime: return 0;
        case audioMasterAutomate:
            ++automates;
            if (!inProcess || inDispatcher) ++automatesOutsideProcess;
            if (index >= 0 && index < (VstInt32)automatesPerParam.size()) { ++automatesPerParam[(size_t)index]; automateValue[(size_t)index] = opt; }
            if (echoing && e) e->setParameter(e, index, opt);   // the MPC answers a report with a write of the same value
            return 0;
        case audioMasterUpdateDisplay:
            ++updateDisplays;
            if (!inProcess || inDispatcher) ++automatesOutsideProcess;
            return 0;
        default: ++otherCalls; return 0;
    }
}

VstIntPtr disp(VstInt32 op, VstInt32 index = 0, VstIntPtr value = 0, void* ptr = nullptr, float opt = 0.0f)
{
    inDispatcher = true;
    VstIntPtr r = fx->dispatcher(fx, op, index, value, ptr, opt);
    inDispatcher = false;
    return r;
}

void resetCounts()
{
    automates = automatesOutsideProcess = updateDisplays = mostInABlock = 0;
    std::fill(automatesPerParam.begin(), automatesPerParam.end(), 0);
}

void blocks(int n)
{
    static std::vector<float> l(128), r(128);
    float* io[2] = { l.data(), r.data() };
    for (int b = 0; b < n; ++b)
    {
        for (int i = 0; i < 128; ++i) l[(size_t)i] = r[(size_t)i] = 0.1f * std::sin(0.05f * (float)(b * 128 + i));
        const int before = automates;
        inProcess = true;
        fx->processReplacing(fx, io, io, 128);
        inProcess = false;
        mostInABlock = std::max(mostInABlock, automates - before);
    }
}

std::string display(int i)
{
    char buf[256] = {};
    disp(effGetParamDisplay, i, 0, buf);
    return buf;
}

int programNamed(const char* name)
{
    for (int i = 0; i < fx->numPrograms; ++i)
    {
        char buf[256] = {};
        if (disp(effGetProgramNameIndexed, i, 0, buf) && std::strcmp(buf, name) == 0) return i;
    }
    return -1;
}

std::vector<float> values()
{
    std::vector<float> v((size_t)fx->numParams);
    for (int i = 0; i < fx->numParams; ++i) v[(size_t)i] = fx->getParameter(fx, i);
    return v;
}

void waitQuiet() { std::this_thread::sleep_for(std::chrono::milliseconds(2100)); }

}  // namespace

int main(int argc, char** argv)
{
    if (argc < 2) { std::fprintf(stderr, "usage: %s <lost-habits.so>\n", argv[0]); return 2; }
    void* lib = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!lib) { std::fprintf(stderr, "dlopen: %s\n", dlerror()); return 2; }
    using Main = AEffect* (*)(audioMasterCallback);
    Main entry = reinterpret_cast<Main>(dlsym(lib, "VSTPluginMain"));
    if (!entry) { std::fprintf(stderr, "no VSTPluginMain\n"); return 2; }
    fx = entry(&host);
    if (!fx) { std::fprintf(stderr, "VSTPluginMain returned null\n"); return 2; }
    const int n = fx->numParams;
    automatesPerParam.assign((size_t)n, 0);
    automateValue.assign((size_t)n, -1.0f);

    // the MPC's open sequence (tools/host-sim): open, rate, block, open again, program 0, resume
    disp(effOpen);
    disp(effSetSampleRate, 0, 0, nullptr, 48000.0f);
    disp(effSetBlockSize, 0, 128);
    disp(effOpen);
    disp(effSetProgram, 0, 0);
    disp(effMainsChanged, 0, 1);
    disp(effStartProcess);
    blocks(20);
    CHECK(automates == 0 && updateDisplays == 0, "open sequence: no host reports (%d automate, %d update display)", automates, updateDisplays);

    const int postcards = programNamed("Fading Postcards");
    const int stutter = programNamed("Stutter Habit");
    CHECK(postcards > 0 && stutter > 0, "factory programs found (Fading Postcards %d, Stutter Habit %d)", postcards, stutter);

    resetCounts();
    disp(effSetProgram, 0, stutter);
    blocks(5);
    CHECK(automates == 0 && updateDisplays == 0, "a pick within 2 s of effOpen is not reported (%d, %d)", automates, updateDisplays);

    // a pick from the PRESET menu
    waitQuiet();
    resetCounts();
    const std::vector<float> was = values();
    disp(effSetProgram, 0, postcards);
    CHECK(automates == 0 && updateDisplays == 0, "nothing is reported from inside effSetProgram");
    blocks(50);      // 133 ms
    CHECK(automates == 0 && updateDisplays == 0, "nor in the first 130 ms: the player may still be flipping (%d, %d)", automates, updateDisplays);
    blocks(20);
    const std::vector<float> is = values();
    int moved = 0, right = 0;
    for (int i = 0; i < n; ++i) { const bool m = was[(size_t)i] != is[(size_t)i]; moved += m; right += automatesPerParam[(size_t)i] == (m ? 1 : 0); }
    CHECK(moved > 5 && right == n && automates == moved, "then every knob that moved is reported once, and no other (%d moved, %d calls)", moved, automates);
    CHECK(mostInABlock <= 8, "a few a block (%d at most)", mostInABlock);
    CHECK(updateDisplays == 1, "and asks for one display update (%d)", updateDisplays);
    CHECK(automatesOutsideProcess == 0, "all of it from inside processReplacing (%d outside)", automatesOutsideProcess);
    int match = 0;
    for (int i = 0; i < n; ++i) match += automatesPerParam[(size_t)i] == 1 && std::fabs(automateValue[(size_t)i] - fx->getParameter(fx, i)) < 1e-6f;
    CHECK(match == moved, "each report carries the parameter's value (%d of %d)", match, moved);
    CHECK(display(2) == "72 %" && display(8) == "55 %" && display(12) == "Dark 35",
          "the values are Fading Postcards' (Repeats %s, Loss %s, Tone %s)", display(2).c_str(), display(8).c_str(), display(12).c_str());
    resetCounts();
    blocks(50);
    CHECK(automates == 0 && updateDisplays == 0, "the echo of the reports loops nowhere; later blocks report nothing (%d, %d)", automates, updateDisplays);

    // picking the same program again after a tweak puts the knobs back too
    fx->setParameter(fx, 2, 0.1f);
    blocks(2);
    CHECK(automates == 0 && updateDisplays == 0, "a host write is never reported back (%d, %d)", automates, updateDisplays);
    resetCounts();
    disp(effSetProgram, 0, postcards);
    blocks(70);
    CHECK(automates == 1 && automatesPerParam[2] == 1 && updateDisplays == 1 && display(2) == "72 %",
          "re-picking the current program reports the tweaked knob, and only that one (Repeats %s, %d calls)", display(2).c_str(), automates);

    // flipping through the list, a pick every 40 ms
    resetCounts();
    for (int k = 0; k < 12; ++k) { disp(effSetProgram, 0, k % fx->numPrograms); blocks(15); }
    CHECK(automates == 0 && updateDisplays == 0, "flipping fast reports nothing on the way (%d, %d)", automates, updateDisplays);
    blocks(80);
    CHECK(automates > 0 && updateDisplays == 1 && mostInABlock <= 8, "and once at the end (%d calls, %d a block at most, %d update)", automates, mostInABlock, updateDisplays);

    // a project load: chunk, then the MPC re-picks the program; neither may call the host
    void* chunk = nullptr;
    const VstIntPtr size = disp(effGetChunk, 0, 0, &chunk);
    std::vector<unsigned char> saved((const unsigned char*)chunk, (const unsigned char*)chunk + size);
    resetCounts();
    disp(effSetChunk, 0, size, saved.data());
    disp(effSetProgram, 0, stutter);
    blocks(5);
    CHECK(size > 0 && automates == 0 && updateDisplays == 0, "a pick within 2 s of a state load is not reported (%d, %d)", automates, updateDisplays);
    waitQuiet();
    resetCounts();
    disp(effSetProgram, 0, postcards);
    blocks(70);
    CHECK(automates > 0 && updateDisplays == 1, "after the quiet time picks are reported again (%d, %d)", automates, updateDisplays);

    disp(effStopProcess);
    disp(effMainsChanged, 0, 0);
    disp(effClose);
    dlclose(lib);
    std::printf("\n%s (%d failure%s)\n", failures ? "FAILED" : "ALL PASS", failures, failures == 1 ? "" : "s");
    return failures ? 1 : 0;
}
