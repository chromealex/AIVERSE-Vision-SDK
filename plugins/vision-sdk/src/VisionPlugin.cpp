#include "ParcelCall.h"
#include "engine/platform/PluginJson.h"
#include "engine/platform/Plugins.h"

#include <algorithm>
#include <mutex>
#include <string>
#include <vector>

namespace {
namespace plugins = aiverse::plugins;
using plugins::json::Value;

struct Camera {
    std::string id;
    std::string source;
    Value json() const {
        return Value::object().set("id", Value::string(id)).set("source", Value::string(source));
    }
};

class VisionPlugin final : public plugins::NativePlugin {
    std::mutex mutex_;
    std::vector<Camera> cameras_{{"camera-1", ""}};

public:
    void call(const std::string& method, const std::string& argsJson, plugins::Reply reply) override {
        if (method == "init" || method == "lifecycle") {
            reply.ok();
            return;
        }
        if (method == "parcels.segment") {
            aiverse::vision::parcelCall(argsJson, reply);
            return;
        }
        std::lock_guard<std::mutex> lock(mutex_);
        if (method == "cameras.list") {
            auto result = Value::array();
            for (const auto& camera : cameras_) result.push(camera.json());
            reply.ok(plugins::json::dump(result));
            return;
        }
        if (method != "cameras.add" && method != "cameras.setSource") {
            reply.fail("Unknown Vision SDK method: " + method);
            return;
        }
        Value args;
        if (!plugins::json::parse(argsJson, args) || !args.isObject()) {
            reply.fail("Expected a camera options object");
            return;
        }
        const auto* source = args.find("source");
        if (source && source->type != Value::Type::String) {
            reply.fail("Expected source to be a string");
            return;
        }
        if (method == "cameras.add") {
            cameras_.push_back({"camera-" + std::to_string(cameras_.size() + 1), source ? source->s : ""});
            reply.ok(plugins::json::dump(cameras_.back().json()));
            return;
        }
        const auto& id = args["id"];
        if (!source || id.type != Value::Type::String) {
            reply.fail("Expected a camera id and source string");
            return;
        }
        auto camera = std::find_if(cameras_.begin(), cameras_.end(),
            [&](const Camera& entry) { return entry.id == id.s; });
        if (camera == cameras_.end()) {
            reply.fail("Unknown camera id");
            return;
        }
        camera->source = source->s;
        reply.ok(plugins::json::dump(camera->json()));
    }
};

AIVERSE_PLUGIN("vision-sdk", VisionPlugin);
}
