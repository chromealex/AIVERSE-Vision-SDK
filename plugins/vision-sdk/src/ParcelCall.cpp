#include "ParcelCall.h"
#include "ParcelSegmentation.h"
#include "engine/platform/PluginJson.h"
#include <array>

namespace aiverse::vision {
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
} // namespace

void parcelCall(const std::string& argsJson, plugins::Reply reply) {
    Value args;
    if (!plugins::json::parse(argsJson,args) || !args.isObject() ||
        args["pixelsBase64"].type != Value::Type::String || args["channels"].type != Value::Type::Number ||
        (args["channels"].s != "3" && args["channels"].s != "4")) {
        reply.fail("Expected pixelsBase64 and integer channels (3 or 4)");
        return;
    }
    const int channels = args["channels"].s == "3" ? 3 : 4;
    std::vector<uint8_t> pixels;
    if (!decode(args["pixelsBase64"].s, parcelSide*parcelSide*channels,pixels)) {
        reply.fail("Expected padded base64 for one 304 by 304 raster");
        return;
    }
    const auto frame = segmentParcels(pixels.data(),pixels.size(),channels);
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
    reply.ok(plugins::json::dump(result));
}
}
