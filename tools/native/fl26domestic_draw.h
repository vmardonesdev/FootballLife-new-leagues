#ifndef FL26_DOMESTIC_DRAW_H
#define FL26_DOMESTIC_DRAW_H

#include <stdint.h>

static inline uint64_t dr_mix64(uint64_t value)
{
  value += UINT64_C(0x9e3779b97f4a7c15);
  value = (value ^ (value >> 30)) * UINT64_C(0xbf58476d1ce4e5b9);
  value = (value ^ (value >> 27)) * UINT64_C(0x94d049bb133111eb);
  return value ^ (value >> 31);
}

/* Stable permutation within each entry band. Rebuilding it after save/load
   gives the same bracket for one edition; the next edition draws again. */
static inline uint64_t dr_draw_rank(uint32_t seed, uint32_t edition, uint32_t club)
{
  return dr_mix64(((uint64_t)seed << 32) ^ edition ^ ((uint64_t)club << 1));
}

static inline void dr_draw_shuffle(uint32_t* clubs, const uint8_t* entry,
                                   unsigned count, uint32_t seed, uint32_t edition)
{
  uint8_t last_stage = 0;
  for (unsigned index = 0; index < count; index++)
    if (entry[index] > last_stage) last_stage = entry[index];
  for (uint8_t stage = 1; stage <= last_stage; stage++) {
    int first = -1;
    for (unsigned index = 0; index < count; index++) {
      if (entry[index] != stage) continue;
      if (first < 0) first = (int)index;
      else {
        uint32_t club = clubs[index];
        uint64_t rank = dr_draw_rank(seed, edition, club);
        int j = (int)index;
        while (j > first) {
          unsigned prior = (unsigned)j - 1;
          while (entry[prior] != stage) prior--;
          uint64_t before = dr_draw_rank(seed, edition, clubs[prior]);
          if (before < rank || (before == rank && clubs[prior] < club)) break;
          clubs[j] = clubs[prior];
          j = (int)prior;
        }
        clubs[j] = club;
      }
    }
    if (stage == UINT8_MAX) break;
  }
}

#endif
