// Compile against the patched DXVK source with -I<dxvk>/src/d3d9.
#include "d3d9_bc.h"
#define CHECK(condition) do { if (!(condition)) return __LINE__; } while (0)

int main() {
  using namespace dxvk::bc;
  uint8_t out[128] = {};
  uint8_t src[64] = { 0, 248, 224, 7, 0xe4 };
  block(1, src, out);
  CHECK(out[0] == 255 && !out[1] && out[5] == 255 && out[8] == 170 && out[13] == 170);
  src[1] = 0;
  block(1, src, out);
  CHECK(out[11] == 255 && !out[15]);

  uint8_t alpha[16] = { 0x70, 0xff, 0, 0, 0, 0, 0, 0, 0, 0, 255, 255, 255 };
  block(2, alpha, out);
  CHECK(!out[3] && out[7] == 119 && out[11] == 255 && out[0] == 170);
  alpha[0] = 210;
  alpha[1] = 0;
  alpha[2] = 2 | (7 << 3);
  block(3, alpha, out);
  CHECK(out[3] == 180 && out[7] == 30);
  alpha[0] = 0;
  alpha[1] = 100;
  alpha[2] = 6 | (7 << 3);
  block(4, alpha, out);
  CHECK(!out[0] && out[4] == 255 && out[3] == 255);
  alpha[8] = 77;
  alpha[10] = 0;
  block(5, alpha, out);
  CHECK(out[1] == 77 && out[4] == 255 && !out[6]);

  // A 5x1x2 tail with row padding, distinct slices and a guard byte.
  src[8] = 31;
  src[33] = 248;
  src[40] = 224;
  src[41] = 7;
  out[40] = 99;
  decode(1, src, 24, 32, out, 5, 1, 2);
  CHECK(out[18] == 255 && out[20] == 255 && out[37] == 255 && out[40] == 99);
  // Check full-block uploads against the scalar block API. Include
  // padded input rows, multiple slices and partial mip edges.
  uint8_t input[512], image[2*12*12*4 + 1], ref[64];
  unsigned state = 17;
  for (auto& byte : input) {
    state = state * 1664525u + 1013904223u;
    byte = state >> 24;
  }
  for (unsigned m = 1; m <= 5; m++) {
    unsigned bytes = m == 1 || m == 4 ? 8 : 16;
    for (unsigned w = 1; w <= 12; w++) for (unsigned h = 1; h <= 12; h++) {
      image[8*w*h] = 123;
      decode(m, input, 56, 192, image, w, h, 2);
      CHECK(image[8*w*h] == 123);
      for (unsigned z = 0; z < 2; z++) for (unsigned y = 0; y < h; y += 4)
        for (unsigned x = 0; x < w; x += 4) {
          block(m, input + z*192 + y/4*56 + x/4*bytes, ref);
          for (unsigned j = 0; j < 4 && y+j < h; j++)
            for (unsigned i = 0; i < 4 && x+i < w; i++)
              for (unsigned c = 0; c < 4; c++)
                CHECK(image[((z*h+y+j)*w+x+i)*4+c] == ref[(4*j+i)*4+c]);
        }
    }
  }
  return 0;
}
