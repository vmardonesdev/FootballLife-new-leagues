/* Exercise explicit match evidence through the dormant knockout runner. */
#include "fl26swiss.c"
#undef NDEBUG
#include <assert.h>

enum { FIRST = 0x20, FINAL = 0x35, EDITION = 2027 };
static dk_fixture rows[2][2];
static unsigned writes;

static int mock_read(void* ctx, dk_round_key key, unsigned n, dk_fixture* out)
{
  (void)ctx;
  assert(key.cid == 56 && key.reg == 68 && key.edition == EDITION);
  unsigned r = key.round.kind == FINAL;
  assert(n == 2 - r);
  memcpy(out, rows[r], n * sizeof *out);
  return 1;
}

static void mock_create(void* ctx, dk_round_key key, unsigned n, unsigned slot, uint32_t (*pairs)[2])
{
  (void)ctx;
  assert(slot < n);
  dk_fixture* f = &rows[key.round.kind == FINAL][slot];
  if (key.leg) {
    assert(key.round.second_day && f->status != DK_ABSENT && f->second.status == DK_ABSENT);
    f->second = (dk_leg){++writes, key.round.second_day, pairs[slot][1], pairs[slot][0], DK_PENDING};
    f->second.score.neutral = (key.round.rules & DK_RULE_NEUTRAL) != 0;
  } else {
    assert(f->status == DK_ABSENT);
    *f = (dk_fixture){++writes, key.round.day, pairs[slot][0], pairs[slot][1], 0, DK_PENDING};
    f->score.neutral = (key.round.rules & DK_RULE_NEUTRAL) != 0;
  }
}

int main(void)
{
  const uint16_t owners[] = {1, 1, 56, 68, 1};
  assert(fl26_swiss_domestic_owners(owners, sizeof owners / sizeof *owners) == 1);
  const uint32_t packet[] = {1, 56, 68, EDITION, 4, 11, 12, 13, 14, 2, 1, 4, 2, 3, 1, 5, 6};
  domestic_knockout graph = {0};
  assert(domestic_knockout_init(&graph, packet, sizeof packet / sizeof *packet));
  dk_round_plan days[] = {
    {.kind = FIRST}, {.kind = FINAL}
  };
  for (unsigned i = 0; i < 2; i++) assert(scanf("%u%u%u", &days[i].day, &days[i].second_day, &days[i].rules) == 3);
  assert(days[0].rules == (DK_RULE_EXPLICIT | DK_RULE_REVERSE | DK_RULE_PENALTIES));
  assert(days[1].rules == (DK_RULE_EXPLICIT | DK_RULE_NEUTRAL | DK_RULE_EXTRA_TIME | DK_RULE_PENALTIES));
  dk_runner run = {0};
  dk_runtime io = {mock_read, mock_create, 0};
  unsigned second_day = days[0].second_day;
  days[0].second_day = days[0].day + 2;
  assert(!dk_runner_init(&run, &graph, days, 2));
  days[0].second_day = second_day;
  assert(dk_runner_init(&run, &graph, days, 2));

  rows[0][0].second.status = DK_PENDING;
  assert(dk_recover(&run, &io) == DK_ERROR && writes == 0);
  rows[0][0].second.status = DK_ABSENT;
  assert(dk_step(&run, &io, 1) == DK_CHANGED && writes == 1);
  assert(rows[0][0].home == 14 && rows[0][0].away == 11);
  assert(dk_recover(&run, &io) == DK_WAIT && writes == 1);
  assert(dk_step(&run, &io, 1) == DK_CHANGED && writes == 2);
  assert(rows[0][0].second.home == 11 && rows[0][0].second.away == 14);
  rows[0][0].second.score.home = 1;
  assert(dk_recover(&run, &io) == DK_ERROR);
  rows[0][0].second.score.home = 0;
  assert(dk_step(&run, &io, 1) == DK_CHANGED && writes == 3);
  assert(dk_step(&run, &io, 1) == DK_CHANGED && writes == 4);

  dk_fixture* first = &rows[0][0];
  first->status = DK_PLAYED;
  first->score.away = 1;
  assert(dk_step(&run, &io, 1) == DK_WAIT && !run.completed && !run.cup.winners[0]);
  first->second.status = DK_PLAYED;
  first->second.score.away = 1;
  assert(dk_step(&run, &io, 1) == DK_ERROR && !run.completed); /* level, no adjudication */
  first->second.score.home_pen = 5;
  first->second.score.away_pen = 3;
  dk_fixture* next = &rows[0][1];
  next->status = next->second.status = DK_PLAYED;
  next->score.home = 2;
  next->second.score.home = 1;
  next->second.day--;
  assert(dk_recover(&run, &io) == DK_ERROR && !run.completed);
  next->second.day++;
  unsigned mid = next->second.match;
  next->second.match = first->match;
  assert(dk_recover(&run, &io) == DK_ERROR && !run.completed);
  next->second.match = mid;
  assert(dk_recover(&run, &io) == DK_WAIT && run.completed == 1 && writes == 4);
  assert(run.cup.winners[0] == 11 && run.cup.winners[1] == 13);
  assert(dk_step(&run, &io, 1) == DK_CHANGED && writes == 5);
  dk_fixture* final = &rows[1][0];
  assert(final->home == 11 && final->away == 13 && final->score.neutral);
  final->status = DK_PLAYED;
  final->score.home_pen = 4;
  assert(dk_step(&run, &io, 1) == DK_ERROR); /* extra time was required */
  final->score.extra_played = 1;
  final->score.home_pen = 0;
  assert(dk_step(&run, &io, 1) == DK_ERROR); /* level after extra time */
  assert(dk_played_winner(final, &(dk_round_plan){.rules = DK_RULE_EXPLICIT | DK_RULE_EXTRA_TIME}) == 0);
  assert(dk_played_winner(final, &(dk_round_plan){.rules = DK_RULE_EXPLICIT}) == 0);
  final->score.home_pen = 4;
  assert(dk_step(&run, &io, 1) == DK_FINISHED && dk_champion(&run.cup) == 11);
  assert(dk_recover(&run, &io) == DK_FINISHED && dk_champion(&run.cup) == 11 && writes == 5);
  memset(rows, 0, sizeof rows);
  run = (dk_runner){0};
  days[0].rules = DK_RULE_EXPLICIT | DK_RULE_NEUTRAL | DK_RULE_PENALTIES;
  assert(dk_runner_init(&run, &graph, days, 2));
  assert(dk_step(&run, &io, 1) == DK_CHANGED);
  assert(dk_step(&run, &io, 1) == DK_CHANGED);
  assert(rows[0][0].score.neutral && rows[0][0].second.score.neutral);
  assert(dk_recover(&run, &io) == DK_WAIT);
  rows[0][0].second.score.neutral = 0;
  assert(dk_recover(&run, &io) == DK_ERROR);
  puts("Two-legged aggregate recovery, reversed and neutral venues, and explicit extra-time and shootout rules passed");
  return 0;
}
