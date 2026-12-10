#include <assert.h>
#include <string.h>

#include "fl26domestic_draw.h"

int main(void)
{
  uint32_t first[16], again[16], next[16];
  uint8_t entries[16];
  for (unsigned i = 0; i < 16; i++) {
    first[i] = again[i] = next[i] = 1000 + i;
    entries[i] = i > 11 && i < 14 ? 1 : 2;
  }
  dr_draw_shuffle(first, entries, 16, 77, 2026);
  dr_draw_shuffle(again, entries, 16, 77, 2026);
  dr_draw_shuffle(next, entries, 16, 77, 2027);
  assert(!memcmp(first, again, sizeof first));
  assert(memcmp(first, next, sizeof first));
  for (unsigned i = 0; i < 16; i++) {
    if (entries[i] == 1) assert(first[i] >= 1012 && first[i] < 1014);
    else assert(first[i] >= 1000 && first[i] < 1012 || first[i] >= 1014 && first[i] < 1016);
  }
  return 0;
}
