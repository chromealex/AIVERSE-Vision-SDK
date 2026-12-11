// Verify the gate's discrete lookup against the original floating-point formula.
#include "../../plugins/vision-sdk/src/ParcelSegmentation.cpp"
#include <cstdio>
#include <limits>

static bool check(double scale) {
    const auto bins = aiverse::vision::textureChangeBins(scale);
    for (size_t i = 0; i < bins.size(); ++i) {
        const double change = (i * .25) / scale;
        const int expected = std::min(7, static_cast<int>(std::log2(1 + 24*change)));
        if (bins[i] != expected) {
            std::fprintf(stderr, "scale %.17g, magnitude %zu: got %d, expected %d\n",
                         scale, i, bins[i], expected);
            return false;
        }
    }
    return true;
}

int main() {
    // At and immediately around exact logarithm bin boundaries. Include the
    // minimum scale used for low-contrast frames and the maximum byte-image SD.
    if (!check(12.) || !check(127.5)) return 1;
    for (int bin = 1; bin <= 7; ++bin) {
        for (int i = 1; i <= 4080; i += 17) {
            const double scale = 6. * i / ((1 << bin)-1);
            if (scale < 12. || scale > 127.5) continue;
            if (!check(scale) || !check(std::nextafter(scale, 0.)) ||
                !check(std::nextafter(scale, std::numeric_limits<double>::infinity()))) return 1;
        }
    }
}
