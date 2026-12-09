/* Validate the Builder-to-native Advanced domestic cup contract without the game. */
#include "fl26swiss.c"
#undef NDEBUG
#include <assert.h>

static unsigned packet(uint32_t* words, unsigned cid, unsigned reg, unsigned display,
                       unsigned second, unsigned fill, unsigned rules)
{
  static const uint32_t graph[] = {
    1, 56, 68, 2026, 4, 11, 12, 13, 14,
    2, 1, 4, 2, 3, 1, 5, 6
  };
  unsigned n = 0;
  words[n++] = DR_VERSION; words[n++] = cid; words[n++] = reg; words[n++] = display;
  words[n++] = 67; words[n++] = 1; words[n++] = 2; words[n++] = 1;
  words[n++] = 1; words[n++] = 77;                  /* deterministic annual redraw */
  words[n++] = 67; words[n++] = 4; words[n++] = 1;
  words[n++] = 95; words[n++] = second; words[n++] = 80; words[n++] = rules;
  words[n++] = 110; words[n++] = 0; words[n++] = fill; words[n++] = rules;
  for (unsigned i = 0; i < sizeof graph / sizeof *graph; i++) {
    uint32_t word = graph[i];
    if (i == 1) word = cid;
    if (i == 2) word = reg;
    words[n++] = word;
  }
  return n;
}

int main(void)
{
  uint32_t cup[128], other[128], invalid[128];
  const uint16_t owners[] = {1, 2, 56, 68, 0, 301, 510, 0};
  assert(fl26_swiss_domestic_owners(owners, sizeof owners / sizeof *owners) == 2);
  unsigned probe = packet(invalid, 56, 68, 29, 0, 80, 25);
  invalid[8] = 0;
  assert(fl26_swiss_domestic_cups(invalid, probe) == -1); /* a fixed draw has no seed */
  unsigned n = packet(cup, 56, 68, 29, 0, 80, DK_RULE_EXPLICIT | DK_RULE_EXTRA_TIME | DK_RULE_PENALTIES);
  assert(fl26_swiss_domestic_cups(cup, n) == 1);
  unsigned m = packet(other, 301, 510, 17, 0, 96, 25);
  assert(fl26_swiss_domestic_cups(other, m) == 1);
  assert(g_domestic_runtime_count == 2 && domestic_runtime_ready());
  assert(fl26_swiss_domestic_cups(cup, n) == -1);     /* duplicate identity */

  memcpy(invalid, other, m * sizeof *invalid);
  invalid[2] = 68;
  assert(fl26_swiss_domestic_cups(invalid, m) == -1);

  packet(cup, 56, 68, 29, 95, 80, 25);
  assert(fl26_swiss_domestic_cups(cup, n) == -1);     /* return leg must follow the first */

  dk_round_plan two = {.second_day = 2027 * 365 + 102,
                       .rules = DK_RULE_EXPLICIT | DK_RULE_EXTRA_TIME | DK_RULE_PENALTIES};
  dk_fixture tie = {.home = 11, .away = 12, .status = DK_PLAYED,
                    .score = {.home = 2, .away = 0},
                    .second = {.home = 12, .away = 11, .status = DK_PLAYED,
                               .score = {.home = 1, .away = 0}}};
  assert(dk_played_winner(&tie, &two) == 11);         /* aggregate 2:1 */

  domestic_runtime_cup calendar = {.european = 0}, european = {.european = 1};
  assert(dr_abs_day(&calendar, 2026, 10) == 2026 * 365 + 10);
  assert(dr_abs_day(&european, 2026, 10) == 2027 * 365 + 10);
  assert(dr_date_edition(&european, 2026 * 365 + 250) == 2026);
  assert(dr_date_edition(&european, 2027 * 365 + 10) == 2026);
  assert(dr_date_edition(&calendar, 2027 * 365 + 10) == 2027);

  assert(fl26_swiss_install(0, NULL, 0) == 9);         /* complete contract reaches normal preflight */
  puts("Advanced domestic runtime contract, independent cups and date validation passed");
  return 0;
}
