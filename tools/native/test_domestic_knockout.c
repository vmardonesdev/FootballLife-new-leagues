/* Consume the Python planner's payloads without touching engine records. */
#include "fl26swiss.c"
#undef NDEBUG
#include <assert.h>

#define FIXTURES 6
#define WORDS_MAX (5 + DK_MAX_CLUBS + DK_MAX_ROUNDS + 2 * (DK_MAX_CLUBS - 1))

int main(void)
{
  const unsigned counts[] = {2, 16, 22, 32, 46, 48};
  uint32_t words[FIXTURES][WORDS_MAX];
  unsigned sizes[FIXTURES], packets;
  uint16_t owners[2 + 3 * FIXTURES] = {1, FIXTURES};
  domestic_knockout cups[FIXTURES] = {0};
  assert(scanf("%u", &packets) == 1 && packets == FIXTURES);
  for (unsigned i = 0; i < packets; i++) {
    assert(scanf("%u", &sizes[i]) == 1 && sizes[i] >= 8 && sizes[i] <= WORDS_MAX);
    for (unsigned j = 0; j < sizes[i]; j++) assert(scanf("%u", &words[i][j]) == 1);
    owners[2 + 3 * i] = (uint16_t)words[i][1];
    owners[3 + 3 * i] = (uint16_t)words[i][2];
    owners[4 + 3 * i] = 1;
  }
  assert(!domestic_knockout_init(&cups[0], words[0], sizes[0]));
  assert(fl26_swiss_domestic_owners(owners, sizeof owners / sizeof owners[0]) == FIXTURES);
  uint16_t legacy_regs[] = {1027};
  assert(fl26_swiss_install(0, legacy_regs, 1) == DOMESTIC_STAGED_ONLY);

  for (unsigned i = 0; i < packets; i++) {
    domestic_knockout* state = &cups[i];
    uint32_t* payload = words[i];
    uint32_t invalid[WORDS_MAX];
    memcpy(invalid, payload, sizes[i] * sizeof *invalid);
    invalid[1] = 1023;
    assert(!domestic_knockout_init(state, invalid, sizes[i]));
    invalid[1] = payload[1];
    invalid[4] = 64;
    assert(!domestic_knockout_init(state, invalid, sizes[i]));
    invalid[4] = payload[4];
    invalid[6] = invalid[5];
    assert(!domestic_knockout_init(state, invalid, sizes[i]));
    invalid[6] = payload[6];
    invalid[6 + counts[i]] = counts[i] + 1;   /* a winner in its own opening round */
    assert(!domestic_knockout_init(state, invalid, sizes[i]));
    invalid[6 + counts[i]] = invalid[7 + counts[i]];
    assert(!domestic_knockout_init(state, invalid, sizes[i]));
    assert(!domestic_knockout_init(state, payload, sizes[i] - 1));
    assert(!state->edition);
    assert(domestic_knockout_init(state, payload, sizes[i]));
    assert(state->count == counts[i] && state->end[state->rounds] == counts[i] - 1);
    uint32_t pair[2];
    assert(dk_pair(state, state->cid, state->reg, 2026, 0, pair) == -1);
    assert(dk_pair(state, state->cid, state->reg + 1, 2027, 0, pair) == -1);
    assert(dk_pair(state, state->cid + 1, state->reg, 2027, 0, pair) == -1);
    if (state->rounds > 1) {
      assert(dk_pair(state, state->cid, state->reg, 2027, state->end[1], pair) == 0);
      assert(!dk_result(state, state->cid, state->reg, 2027, state->end[1], 1));
    }
  }
  uint8_t eliminated[FIXTURES][DK_MAX_CLUBS + 1] = {{0}};
  for (unsigned tie = 0; tie < DK_MAX_CLUBS - 1; tie++) {
    for (unsigned i = 0; i < packets; i++) {
      domestic_knockout* cup = &cups[i];
      if (tie >= cup->count - 1u) continue;
      uint32_t pair[2];
      assert(!dk_champion(cup));
      assert(dk_pair(cup, cup->cid, cup->reg, 2027, tie, pair) == 1);
      uint32_t winner = pair[0] < pair[1] ? pair[0] : pair[1];
      uint32_t loser = pair[0] < pair[1] ? pair[1] : pair[0];
      assert(winner && winner < loser && loser <= counts[i]);
      assert(!eliminated[i][winner] && !eliminated[i][loser]);
      eliminated[i][loser] = 1;
      assert(!dk_result(cup, cup->cid, cup->reg, 2027, tie, 5000));
      assert(dk_result(cup, cup->cid, cup->reg, 2027, tie, winner));
      assert(dk_result(cup, cup->cid, cup->reg, 2027, tie, winner));
      assert(!dk_result(cup, cup->cid, cup->reg, 2027, tie, loser));
      assert(domestic_knockout_init(cup, words[i], sizes[i]) && cup->winners[tie] == winner);
      if (i + 1 < packets)
        assert(!cups[i + 1].winners[tie]);         /* the same club can play in multiple cups */
    }
  }
  for (unsigned i = 0; i < packets; i++) {
    assert(dk_champion(&cups[i]) == 1);
    for (unsigned club = 2; club <= counts[i]; club++) assert(eliminated[i][club]);
    words[i][3] = 2028;
    assert(!domestic_knockout_init(&cups[i], words[i], sizes[i]));
    assert(dk_champion(&cups[i]) == 1);
    printf("%u clubs: %u rounds, %u results and one champion\n", counts[i], cups[i].rounds, counts[i] - 1);
  }
  puts("Native knockout progression and ownership checks passed");
  return 0;
}
