// Feed interleaved 304x304 RGB frames on stdin; emit one JSON row per frame.
// The masks use the same zero-based offsets and one-based owners as the plugin reply.
#include "../../plugins/vision-sdk/src/ParcelSegmentation.h"
#include <chrono>
#include <cstdio>
#include <deque>
#include <future>
#include <string_view>
#include <utility>

using namespace aiverse::vision;

#ifdef VISION_WEAK_PARCEL_REVIEW
namespace aiverse::vision {
ParcelFrame segmentWeakParcels(const uint8_t*, size_t, int, bool);
}
constexpr auto replayFrame = segmentWeakParcels;
#elif defined(VISION_PRINTED_PEER_REVIEW)
namespace aiverse::vision {
ParcelFrame printedPeerFrame(const uint8_t*, size_t, int, bool);
}
constexpr auto replayFrame = printedPeerFrame;
#else
constexpr auto replayFrame = static_cast<ParcelFrame(*)(const uint8_t*, size_t, int, bool)>(segmentParcels);
#endif

static void emit(const ParcelFrame& frame) {
    std::printf("{\"objects\":[");
    bool comma = false;
    for (const auto& box : frame.boxes) {
        std::printf("%s[%d,%d,%d,%d]",comma?",":"",box.x,box.y,box.w,box.h);
        comma = true;
    }
    std::printf("],\"maskRuns\":[");
    comma = false;
    for (size_t i = 0; i < frame.owners.size();) {
        const size_t start = i;
        const auto id = frame.owners[i++];
        while (i < frame.owners.size() && frame.owners[i] == id) ++i;
        if (id) {
            std::printf("%s[%zu,%zu,%u]",comma?",":"",start,i-start,id);
            comma = true;
        }
    }
    std::puts("]}");
}

int main(int argc, char** argv) {
    unsigned workers = 1;
    bool printed = false;
    bool timing = false;
    for (int i = 1; i < argc; ++i) {
        const std::string_view flag(argv[i]);
        if (flag == "--printed-cartons") printed = true;
        else if (flag == "--timing") timing = true;
        else if (flag == "--workers" && i+1 < argc && std::string_view(argv[i+1]).size() == 1 &&
                 argv[i+1][0] >= '1' && argv[i+1][0] <= '8')
            workers = static_cast<unsigned>(argv[++i][0] - '0');
        else {
            std::fputs("Usage: parcel_rasters [--workers 1..8] [--printed-cartons] [--timing]\n", stderr);
            return 2;
        }
    }
    if (timing && workers != 1) {
        std::fputs("--timing requires one sequential worker\n", stderr);
        return 2;
    }
    constexpr size_t bytes = parcelSide * parcelSide * 3;
    std::vector<uint8_t> pixels(bytes);
    std::deque<std::future<ParcelFrame>> pending;
    auto emitOldest = [&] {
        emit(pending.front().get());
        pending.pop_front();
    };
    while (const size_t n = std::fread(pixels.data(), 1, bytes, stdin)) {
        if (n != bytes) return 1;
        if (timing) {
            const auto start = std::chrono::steady_clock::now();
            auto frame = replayFrame(pixels.data(), bytes, 3, printed);
            const auto elapsed = std::chrono::steady_clock::now() - start;
            std::fprintf(stderr, "%.6f\n", std::chrono::duration<double, std::milli>(elapsed).count());
            emit(frame);
        } else if (workers == 1) {
            emit(replayFrame(pixels.data(), bytes, 3, printed));
        } else {
            pending.push_back(std::async(std::launch::async, [frame = std::move(pixels), printed] {
                return replayFrame(frame.data(), frame.size(), 3, printed);
            }));
            if (pending.size() == workers) emitOldest();
            pixels.resize(bytes);
        }
    }
    while (!pending.empty()) emitOldest();
    return std::ferror(stdin) || std::fflush(stdout) != 0;
}
