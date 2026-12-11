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

int main() {
    namespace plugins = aiverse::plugins;
    plugins::configure("{}");
    assert(plugins::available("vision-sdk"));
    auto call = [](const char* method, const std::string& args, bool expected = true) {
        bool received = false;
        plugins::json::Value data;
        plugins::call("vision-sdk", method, args, [&](const plugins::Result& r) {
            assert(!received && r.ok == expected);
            if (r.ok) assert(plugins::json::parse(r.data, data));
            received = true;
        });
        assert(!received);
        plugins::pump();
        assert(received);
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
        services.attach(state, std::make_shared<bool>(true), [](const char*, const aiverse::Json&){});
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
        plugins::pump();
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
            plugins::pump();
            lua_pushinteger(state,cpp["objects"].arr.size());
            lua_setglobal(state,"expectedBoxes");
            lua_pushinteger(state,cpp["maskRuns"].arr.size());
            lua_setglobal(state,"expectedRuns");
            run("assert(#positiveFrame.objects == expectedBoxes and #positiveFrame.maskRuns == expectedRuns)");
        }
        assert(call("cameras.list", "{}").arr.back()["source"].s == "last.mp4");
        services.detach();
    }
    lua_close(state);
    std::puts("C++ and UI Lua shared 32 source entries");
}
