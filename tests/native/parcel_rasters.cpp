// Feed interleaved 304x304 RGB frames on stdin; emit one JSON row per frame.
// The masks use the same zero-based offsets and one-based owners as the plugin reply.
#include "../../plugins/vision-sdk/src/ParcelSegmentation.h"
#include <cstdio>

int main() {
    using namespace aiverse::vision;
    std::vector<uint8_t> pixels(parcelSide*parcelSide*3);
    while (size_t n = std::fread(pixels.data(),1,pixels.size(),stdin)) {
        if (n != pixels.size()) return 1;
        auto frame = segmentParcels(pixels.data(),n,3);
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
}
