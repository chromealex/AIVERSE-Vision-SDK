// Offline diagnostic: stdin is one RGB24 raster followed by text rectangles.
// Emit one independent binary mask per rectangle in the supplied order.
#include "../../plugins/vision-sdk/src/ParcelSegmentation.cpp"

#include <cstdio>

int main() {
    using namespace aiverse::vision;
    std::vector<uint8_t> rgb(parcelSide * parcelSide * 3);
    if (std::fread(rgb.data(), 1, rgb.size(), stdin) != rgb.size()) return 1;
    ParcelBox box{};
    for (;;) {
        const int fields = std::scanf("%d%d%d%d", &box.x, &box.y, &box.w, &box.h);
        if (fields == EOF) break;
        if (fields != 4 || box.x < 0 || box.y < 0 || box.w <= 0 || box.h <= 0 ||
            box.w > parcelSide || box.h > parcelSide ||
            box.x > parcelSide-box.w || box.y > parcelSide-box.h) return 2;
        const auto crop = maskCrop(rgb.data(), 3, box);
        std::vector<uint8_t> mask(parcelSide * parcelSide);
        visitMask(crop, [&](int pos, float) { mask[pos] = 1; });
        if (std::fwrite(mask.data(), 1, mask.size(), stdout) != mask.size()) return 1;
    }
    return std::ferror(stdin) || std::fflush(stdout) != 0;
}
