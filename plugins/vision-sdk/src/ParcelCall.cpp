#include "ParcelCall.h"
#include "ParcelSegmentation.h"
#include "engine/platform/PluginJson.h"
#include <array>
#include <condition_variable>
#include <mutex>
#include <optional>
#include <thread>
#include <utility>

namespace aiverse::vision {
void prepareParcelWorkerModels();
#ifdef AIVERSE_VISION_WORKER_TEST
void awaitParcelTestGate();
#endif

namespace {
using plugins::json::Value;
bool decode(const std::string& text, size_t byteCount, std::vector<uint8_t>& out) {
    if (text.size() != 4*((byteCount+2)/3)) return false;
    static const auto digits = [] {
        std::array<int,256> table;
        table.fill(-1);
        std::string alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        for (size_t i = 0; i < alphabet.size(); ++i) table[static_cast<unsigned char>(alphabet[i])] = int(i);
        return table;
    }();
    const size_t padded = (3-byteCount%3)%3;
    unsigned bits = 0;
    int count = 0;
    out.reserve(byteCount);
    for (size_t i = 0; i < text.size()-padded; ++i) {
        const int digit = digits[static_cast<unsigned char>(text[i])];
        if (digit < 0) return false;
        bits = (bits << 6) | unsigned(digit);
        count += 6;
        if (count >= 8) {
            count -= 8;
            out.push_back(uint8_t(bits >> count));
            bits &= (1u << count)-1;
        }
    }
    return out.size() == byteCount && !bits && text.compare(text.size()-padded,padded,std::string(padded,'=')) == 0;
}

plugins::Result inferMessage(const std::string& argsJson) {
    Value args;
    if (!plugins::json::parse(argsJson,args) || !args.isObject() ||
        args["pixelsBase64"].type != Value::Type::String || args["channels"].type != Value::Type::Number ||
        (args["channels"].s != "3" && args["channels"].s != "4")) {
        return {false, {}, "Expected pixelsBase64 and integer channels (3 or 4)"};
    }
    const int channels = args["channels"].s == "3" ? 3 : 4;
    std::vector<uint8_t> pixels;
    if (!decode(args["pixelsBase64"].s, parcelSide*parcelSide*channels,pixels)) {
        return {false, {}, "Expected padded base64 for one 304 by 304 raster"};
    }
    const auto* printed = args.find("printedCartons");
    if (printed && printed->type != Value::Type::Bool) return {false, {}, "Expected boolean printedCartons"};
    const auto frame = segmentParcels(pixels.data(),pixels.size(),channels,printed && printed->b);
    auto objects = Value::array(), runs = Value::array();
    for (const auto& b : frame.boxes) {
        auto box = Value::object();
        box.set("x",Value::number(b.x)).set("y",Value::number(b.y))
           .set("w",Value::number(b.w)).set("h",Value::number(b.h));
        objects.push(std::move(box));
    }
    for (size_t i = 0; i < frame.owners.size();) {
        const auto id = frame.owners[i];
        const size_t start = i++;
        while (i < frame.owners.size() && frame.owners[i] == id) ++i;
        if (!id) continue;
        auto run = Value::array();
        run.push(Value::number(start)).push(Value::number(i-start)).push(Value::number(id));
        runs.push(std::move(run));
    }
    auto result = Value::object();
    result.set("width",Value::number(parcelSide)).set("height",Value::number(parcelSide))
          .set("objects",std::move(objects)).set("maskRuns",std::move(runs));
    return {true, plugins::json::dump(result), {}};
}

#if !defined(__EMSCRIPTEN__) || defined(__EMSCRIPTEN_PTHREADS__)
class ParcelWorker {
    struct Frame {
        std::string args;
        plugins::Reply reply;
    };

    std::mutex mutex_;
    std::condition_variable wake_;
    std::optional<Frame> next_;
    bool running_ = false;
    bool stopping_ = false;
    std::thread thread_;

    void run() {
        for (;;) {
            Frame frame;
            {
                std::unique_lock<std::mutex> lock(mutex_);
                wake_.wait(lock, [&]{ return stopping_ || next_.has_value(); });
                if (!next_) return;
                frame = std::move(*next_);
                next_.reset();
            }
            plugins::Result result;
            try {
#ifdef AIVERSE_VISION_WORKER_TEST
                awaitParcelTestGate();
#endif
                result = inferMessage(frame.args);
            } catch (const std::exception& e) {
                result.error = e.what();
            } catch (...) {
                result.error = "Parcel inference failed";
            }
            {
                std::lock_guard<std::mutex> lock(mutex_);
                running_ = false;
            }
            // Reply only enqueues data. Lua and user callbacks run later in plugins::pump().
            if (result.ok) frame.reply.ok(result.data);
            else frame.reply.fail(result.error);
        }
    }

public:
    ParcelWorker() : thread_([this]{ run(); }) {}

    ~ParcelWorker() {
        {
            std::lock_guard<std::mutex> lock(mutex_);
            stopping_ = true;
        }
        wake_.notify_one();
        thread_.join();
    }

    bool submit(const std::string& args, plugins::Reply reply) {
        {
            std::lock_guard<std::mutex> lock(mutex_);
            if (running_) return false;
            next_.emplace(Frame{args, reply});
            running_ = true;
        }
        wake_.notify_one();
        return true;
    }
};
#endif
} // namespace

void parcelCall(const std::string& argsJson, plugins::Reply reply) {
#if defined(__EMSCRIPTEN__) && !defined(__EMSCRIPTEN_PTHREADS__)
    reply.fail("parcels.segment requires a WebAssembly build with thread support");
#else
    // A standard RGBA request is < 494 KiB. Bound copied request memory including
    // JSON whitespace before starting work or retaining the caller's payload.
    if (argsJson.size() > 1024 * 1024) {
        reply.fail("Parcel request exceeds 1 MiB");
        return;
    }
    try {
        prepareParcelWorkerModels();
        // Engine unregisterPlugin erases the plugin while holding the bridge lock.
        // An accepted frame only owns its arguments and reply. Worker teardown is
        // process-owned: it can never join a thread from that locked plugin destructor.
        static ParcelWorker worker;
        if (!worker.submit(argsJson, reply)) reply.fail("Parcel inference busy");
    } catch (const std::exception& e) {
        reply.fail(e.what());
    }
#endif
}
}
