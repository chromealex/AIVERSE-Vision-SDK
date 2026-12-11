// Integration checks run in release builds as well.
#ifdef NDEBUG
#undef NDEBUG
#endif
#include "apps/client/ClientServices.h"
#include "engine/platform/PluginJson.h"
#include "engine/platform/Plugins.h"
extern "C" {
#include "lauxlib.h"
#include "lualib.h"
}
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>

namespace {
std::mutex gateMutex;
std::condition_variable gateChanged;
bool holdWorker = false;
bool workerAtGate = false;
}

namespace aiverse::vision {
void awaitParcelTestGate() {
    std::unique_lock<std::mutex> lock(gateMutex);
    if (!holdWorker) return;
    workerAtGate = true;
    gateChanged.notify_one();
    gateChanged.wait(lock, []{ return !holdWorker; });
}
}

template<class Condition>
void pumpUntil(Condition done) {
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(10);
    while (!done()) {
        aiverse::plugins::pump();
        if (done()) break;
        assert(std::chrono::steady_clock::now() < deadline);
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
}

int main(int argc, char** argv) {
    namespace plugins = aiverse::plugins;
    plugins::configure("{}");
    assert(plugins::available("vision-sdk"));
    const std::string blank = "{\"channels\":3,\"pixelsBase64\":\"" + std::string(369664,'A') + "\"}";
    if (argc == 2 && std::string(argv[1]) == "--exit-with-frame") {
        plugins::call("vision-sdk", "parcels.segment", blank);
        return 0; // Process teardown drains and joins the worker before bridge destruction.
    }
    const auto gameThread = std::this_thread::get_id();
    auto call = [&](const char* method, const std::string& args, bool expected = true) {
        bool received = false;
        plugins::json::Value data;
        plugins::call("vision-sdk", method, args, [&](const plugins::Result& r) {
            assert(!received && r.ok == expected && std::this_thread::get_id() == gameThread);
            if (r.ok) assert(plugins::json::parse(r.data, data));
            received = true;
        });
        assert(!received);
        pumpUntil([&]{ return received; });
        return data;
    };
    auto initial = call("cameras.list", "{}");
    assert(initial.arr.size() == 1 && initial.arr[0]["id"].s == "camera-1");
    assert(initial.arr[0]["source"].s.empty());
    call("cameras.add", R"({"source":42})", false);
    call("cameras.setSource", R"({"id":"missing","source":"bad"})", false);
    assert(call("cameras.list", "{}").arr.size() == 1);
    call("cameras.setSource", R"({"id":"camera-1","source":"first.mp4"})");
    for (int i = 2; i < 32; ++i)
        assert(call("cameras.add", "{}")["id"].s == "camera-" + std::to_string(i));

    call("parcels.segment", R"({"channels":5,"pixelsBase64":""})", false);
    call("parcels.segment", R"({"channels":4,"pixelsBase64":"aa=="})", false);
    call("parcels.segment", std::string(1024*1024+1, ' '), false);
    std::string probe = blank;
    if (const char* path = std::getenv("VISION_POSITIVE_RGB_BASE64")) {
        std::ifstream input(path, std::ios::binary);
        std::string pixels{std::istreambuf_iterator<char>{input}, {}};
        assert(!pixels.empty());
        probe = "{\"channels\":3,\"pixelsBase64\":\"" + pixels + "\"}";
    }
    // A burst submits real frames through the bridge. All callbacks arrive once
    // on the pump thread; rejected frames identify overload, independently of validation.
    constexpr int burst = 16;
    int accepted = 0, busy = 0;
    std::vector<int> callbacks(burst);
    bool cameraListed = false;
    bool cameraBeforeFrame = false;
    {
        std::lock_guard<std::mutex> lock(gateMutex);
        holdWorker = true;
    }
    for (int i = 0; i < burst; ++i) {
        plugins::call("vision-sdk", "parcels.segment", probe, [&, i](const plugins::Result& r) {
            assert(std::this_thread::get_id() == gameThread && ++callbacks[i] == 1);
            if (r.ok) ++accepted;
            else { assert(r.error == "Parcel inference busy"); ++busy; }
        });
        if (i == 0) {
            {
                std::unique_lock<std::mutex> lock(gateMutex);
                assert(gateChanged.wait_for(lock,std::chrono::seconds(5),[]{ return workerAtGate; }));
            }
            plugins::call("vision-sdk", "cameras.list", "{}", [&](const plugins::Result& r) {
                assert(r.ok && std::this_thread::get_id() == gameThread);
                cameraListed = true;
                cameraBeforeFrame = accepted == 0;
            });
        }
    }
    assert(!cameraListed && accepted == 0 && busy == 0);
    pumpUntil([&]{ return cameraListed && busy == burst-1; });
    assert(accepted == 0 && cameraBeforeFrame);
    {
        std::lock_guard<std::mutex> lock(gateMutex);
        holdWorker = false;
    }
    gateChanged.notify_one();
    pumpUntil([&]{ return accepted == 1; });
    call("parcels.segment", blank); // A frame submitted after completion is accepted again.
    lua_State* state = luaL_newstate();
    luaL_openlibs(state);
    auto run = [&](const char* code) {
        if (luaL_dostring(state, code) != LUA_OK) {
            std::fprintf(stderr, "%s\n", lua_tostring(state, -1));
            std::abort();
        }
    };
    {
        aiverse::client::ClientServices services;
        auto luaAlive = std::make_shared<bool>(true);
        services.attach(state, luaAlive, [](const char*, const aiverse::Json&){});
        run(R"(
            assert(plugins.available("vision-sdk"))
            plugins.call("vision-sdk", "parcels.segment", {channels=3,pixelsBase64=string.rep("A",369664)}, function(ok, frame)
                blankOK = ok and frame.width == 304 and frame.height == 304 and #frame.objects == 0 and #frame.maskRuns == 0
            end)
            plugins.call("vision-sdk", "cameras.list", nil, function(ok, data)
                listOK = ok and #data == 31 and data[1].source == "first.mp4"
            end)
            plugins.call("vision-sdk", "cameras.add", {source="last.mp4"}, function(ok, data)
                addOK = ok and data.id == "camera-32"
            end)
        )");
        auto luaReady = [&](const char* name) {
            lua_getglobal(state, name);
            const bool ready = !lua_isnil(state,-1);
            lua_pop(state,1);
            return ready;
        };
        pumpUntil([&]{ return luaReady("blankOK") && luaReady("listOK") && luaReady("addOK"); });
        run("assert(listOK and addOK and blankOK)");
        if (const char* path = std::getenv("VISION_POSITIVE_RGB_BASE64")) {
            std::ifstream input(path, std::ios::binary);
            std::string pixels{std::istreambuf_iterator<char>{input}, {}};
            assert(!pixels.empty());
            const auto cpp = call("parcels.segment", "{\"channels\":3,\"pixelsBase64\":\"" + pixels + "\"}");
            assert(!cpp["objects"].arr.empty() && !cpp["maskRuns"].arr.empty());
            lua_pushlstring(state,pixels.data(),pixels.size());
            lua_setglobal(state,"positivePixels");
            run(R"(
                plugins.call("vision-sdk", "parcels.segment", {channels=3, pixelsBase64=positivePixels}, function(ok, frame)
                    if ok then positiveFrame = frame end
                end)
            )");
            pumpUntil([&]{ return luaReady("positiveFrame"); });
            lua_pushinteger(state,cpp["objects"].arr.size());
            lua_setglobal(state,"expectedBoxes");
            lua_pushinteger(state,cpp["maskRuns"].arr.size());
            lua_setglobal(state,"expectedRuns");
            run("assert(#positiveFrame.objects == expectedBoxes and #positiveFrame.maskRuns == expectedRuns)");
        }
        if (const char* path = std::getenv("VISION_PRINTED_RGB_BASE64")) {
            std::ifstream input(path, std::ios::binary);
            std::string pixels{std::istreambuf_iterator<char>{input}, {}};
            const std::string args = "{\"channels\":3,\"pixelsBase64\":\"" + pixels + "\"";
            assert(call("parcels.segment",args+"}")["objects"].arr.empty());
            const auto checked = call("parcels.segment",args+",\"printedCartons\":true}");
            // This fixture has four proposals in repeated-carton mode.
            assert(checked["objects"].arr.size() == 4 && !checked["maskRuns"].arr.empty());
            lua_pushinteger(state, checked["objects"].arr.size());
            lua_setglobal(state, "expectedPrintedBoxes");
            lua_pushinteger(state, checked["maskRuns"].arr.size());
            lua_setglobal(state, "expectedPrintedRuns");
            call("parcels.segment",args+",\"printedCartons\":1}", false);
            lua_pushlstring(state,pixels.data(),pixels.size());
            lua_setglobal(state,"printedPixels");
            run(R"(
                plugins.call("vision-sdk", "parcels.segment", {channels=3, pixelsBase64=printedPixels, printedCartons=true},
                    function(ok, frame)
                        printedOK = ok and #frame.objects == expectedPrintedBoxes and #frame.maskRuns == expectedPrintedRuns
                    end)
            )");
            pumpUntil([&]{ return luaReady("printedOK"); });
            run("assert(printedOK)");
        }
        assert(call("cameras.list", "{}").arr.back()["source"].s == "last.mp4");
        // Match GameClient::shutdownLua with an accepted Lua request still running.
        {
            std::lock_guard<std::mutex> lock(gateMutex);
            holdWorker = true;
            workerAtGate = false;
        }
        run(R"(
            plugins.call("vision-sdk", "parcels.segment", {channels=3,pixelsBase64=string.rep("A",369664)}, function()
                error("Lua callback after VM closure")
            end)
        )");
        {
            std::unique_lock<std::mutex> lock(gateMutex);
            assert(gateChanged.wait_for(lock,std::chrono::seconds(5),[]{ return workerAtGate; }));
        }
        *luaAlive = false;
        services.detach();
        lua_close(state);
        {
            std::lock_guard<std::mutex> lock(gateMutex);
            holdWorker = false;
        }
        gateChanged.notify_one();
    }
    // A successful post-close request proves the worker drained the previous job.
    // Pump both replies while the old VM no longer exists.
    bool postCloseDone = false, submitted = false;
    pumpUntil([&]{
        if (!submitted && !postCloseDone) {
            submitted = true;
            plugins::call("vision-sdk", "parcels.segment", blank, [&](const plugins::Result& r) {
                submitted = false;
                postCloseDone = r.ok;
                assert(r.ok || r.error == "Parcel inference busy");
            });
        }
        return postCloseDone;
    });
    bool drained = false;
    plugins::call("vision-sdk", "parcels.segment", probe, [&](const plugins::Result& r) {
        assert(r.ok && !drained && std::this_thread::get_id() == gameThread);
        drained = true;
    });
    plugins::unregisterPlugin("vision-sdk");
    assert(!plugins::available("vision-sdk"));
    pumpUntil([&]{ return drained; });
    std::puts("C++ and UI Lua shared 32 sources; background frames, overload and unregister passed");
}
