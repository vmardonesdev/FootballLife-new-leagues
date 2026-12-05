/* Shared planner packets and disposable result and fixture storage. */
#include "fl26swiss.c"
#undef NDEBUG
#include <assert.h>

#define EDITION 2027

typedef struct {
  dg_stage groups;
  dk_round_plan calendar[DK_MAX_ROUNDS];
  dg_result group_rows[DG_MAX_GAMES];
  dk_fixture ties[DK_MAX_ROUNDS][DK_MAX_ROUND_TIES];
  unsigned created;
} test_cup;

static test_cup cups[2];

static int find_round(test_cup* cup, dk_round_key key, unsigned n)
{
  domestic_knockout* ko = &cup->groups.bracket;
  if (key.cid != ko->cid || key.reg != ko->reg || key.edition != ko->edition) return -1;
  for (unsigned r = 0; r < ko->rounds; r++)
    if (key.round.kind == cup->calendar[r].kind && key.round.day == cup->calendar[r].day
        && n == dk_ties(ko, r)) return (int)r;
  return -1;
}

static int read_round(void* ctx, dk_round_key key, unsigned n, dk_fixture* out)
{
  test_cup* cup = ctx;
  int r = find_round(cup, key, n);
  if (r < 0) return 0;
  memcpy(out, cup->ties[r], n * sizeof *out);
  return 1;
}

static void create_tie(void* ctx, dk_round_key key, unsigned n, unsigned slot, uint32_t (*pair)[2])
{
  test_cup* cup = ctx;
  int r = find_round(cup, key, n);
  assert(r >= 0 && slot < n && cup->ties[r][slot].status == DK_ABSENT);
  cup->ties[r][slot] = (dk_fixture){1000 + cup->created++, key.round.day, pair[slot][0], pair[slot][1], 0, DK_PENDING};
}

static void load_cup(test_cup* cup, unsigned expected_count)
{
  uint32_t words[5 + 4 + CCUP_MAX_ENTRY + DK_MAX_ROUNDS + 2 * (CCUP_MAX_ENTRY - 1)];
  unsigned len;
  assert(scanf("%u", &len) == 1 && len > 9 && len <= sizeof words / sizeof *words);
  for (unsigned i = 0; i < len; i++) assert(scanf("%u", &words[i]) == 1);
  unsigned groups = words[5], size = words[6], legs = words[7];
  unsigned per_leg = size - 1 + size % 2, group_days = per_leg * legs;
  uint32_t dates[CCUP_MAX_GROUPS * DG_MAX_DAYS];
  for (unsigned g = 0; g < groups; g++)
    for (unsigned d = 0; d < group_days; d++)
      dates[g * group_days + d] = EDITION * 365 + 90 + 7 * d + g;
  unsigned master = words[4];
  words[4] = 68; /* occupied by the first cup's knockout */
  assert(!domestic_group_init(&cup->groups, words, len, dates, groups * group_days));
  words[4] = master;
  unsigned club = words[10];
  words[10] = words[9];
  assert(!domestic_group_init(&cup->groups, words, len, dates, groups * group_days));
  words[10] = club;
  assert(!domestic_group_init(&cup->groups, words, len, dates, groups * group_days - 1));
  assert(domestic_group_init(&cup->groups, words, len, dates, groups * group_days));
  dg_stage* stage = &cup->groups;
  assert(stage->groups * stage->size == expected_count);
  assert(stage->games_count == groups * size * (size - 1) / 2 * legs);
  uint8_t pairs[CCUP_MAX_GROUPS][DG_MAX_SIZE][DG_MAX_SIZE] = {{{0}}};
  uint8_t booked[CCUP_MAX_GROUPS][DG_MAX_DAYS][DG_MAX_SIZE] = {{{0}}};
  for (unsigned i = 0; i < stage->games_count; i++) {
    dg_game f = stage->games[i];
    unsigned d = (f.day - dates[f.group * group_days]) / 7;
    assert(d < group_days && f.away != f.home);
    assert(!booked[f.group][d][f.home]++ && !booked[f.group][d][f.away]++);
    assert(!pairs[f.group][f.home][f.away]++);
    cup->group_rows[i] = (dg_result){i, EDITION, f.day,
         stage->clubs[f.group][f.home], stage->clubs[f.group][f.away],
         stage->bracket.cid, dg_group_reg(stage, f.group), DK_PLAYED, 0, 0};
  }
  for (unsigned g = 0; g < groups; g++)
    for (unsigned a = 0; a < size; a++)
      for (unsigned b = a + 1; b < size; b++) assert(pairs[g][a][b] + pairs[g][b][a] == legs);
  for (unsigned r = 0; r < stage->bracket.rounds; r++) dates[r] = stage->last_day + 7 + 7 * r;
  assert(dk_plan_rounds(&stage->bracket, dates, domestic_native_kinds(), cup->calendar));
}

int main(void)
{
  const uint16_t owners[] = {1, 2, 56, 68, 1, 301, 510, 0};
  assert(fl26_swiss_domestic_owners(owners, sizeof owners / sizeof *owners) == 2);
  assert(fl26_swiss_install(0, 0, 0) == DOMESTIC_STAGED_ONLY);
  unsigned fields[2];
  assert(scanf("%u%u", &fields[0], &fields[1]) == 2);
  dk_runner runs[2] = {0};
  const dk_runtime io[] = {{read_round, create_tie, &cups[0]}, {read_round, create_tie, &cups[1]}};
  for (unsigned i = 0; i < 2; i++) load_cup(&cups[i], fields[i]);
  test_cup* cup = &cups[0];
  dg_stage* stage = &cup->groups;
  unsigned n = stage->games_count;
  uint32_t qualifiers[CCUP_MAX_ENTRY];
  assert(dg_qualify(stage, cup->group_rows, n, stage->last_day, qualifiers) == DK_FINISHED);
  for (unsigned place = 0; place < stage->qualifiers; place++)
    for (unsigned g = 0; g < stage->groups; g++)
      assert(qualifiers[place * stage->groups + g] == stage->clubs[g][place]); /* tied on all stats */
  assert(dg_better((dg_row){4, 3, 2, 3}, (dg_row){1, 1, 4, 5}));
  assert(dg_better((dg_row){4, 3, 2, 3}, (dg_row){1, 3, 1, 5}));
  assert(dg_better((dg_row){4, 3, 2, 3}, (dg_row){1, 3, 2, 2}));

  dg_result saved = cup->group_rows[n - 1];
  cup->group_rows[n - 1].edition--;
  assert(dg_progress(stage, &runs[0], cup->group_rows, n, stage->last_day, cup->calendar, &io[0], 1) == DK_ERROR);
  cup->group_rows[n - 1] = cup->group_rows[0];
  cup->group_rows[n - 1].match += DG_MAX_GAMES; /* duplicate fixture with a new match ID */
  assert(dg_qualify(stage, cup->group_rows, n, stage->last_day, qualifiers) == DK_ERROR);
  cup->group_rows[n - 1] = saved;
  assert(dg_qualify(stage, cups[1].group_rows, 1, stage->last_day, qualifiers) == DK_ERROR);
  assert(dg_qualify(stage, cup->group_rows, n, stage->last_day - 1, qualifiers) == DK_ERROR);

  cup->group_rows[n - 1].status = DK_PENDING;
  assert(dg_progress(stage, &runs[0], cup->group_rows, n, stage->last_day, cup->calendar, &io[0], 1) == DK_WAIT);
  dk_runner restarted = {0};
  assert(dg_progress(stage, &restarted, cup->group_rows, n - 1, stage->last_day, cup->calendar, &io[0], 1) == DK_WAIT);
  assert(!cup->created && !restarted.cup.edition);
  dg_stage* other = &cups[1].groups;
  assert(dg_progress(other, &runs[1], cups[1].group_rows, other->games_count, other->last_day,
                     cups[1].calendar, &io[1], 1) == DK_CHANGED);
  assert(dg_progress(other, &runs[1], cups[1].group_rows, other->games_count, other->last_day,
                     cups[1].calendar, &io[1], 1) == DK_CHANGED);
  assert(!cup->created && cups[1].created == 1);
  cup->group_rows[n - 1] = saved;
  assert(dg_progress(stage, &runs[0], cup->group_rows, n, stage->last_day, cup->calendar, &io[0], 1) == DK_CHANGED);
  assert(!cup->created && runs[0].cup.count == stage->groups * stage->qualifiers);
  assert(dg_progress(stage, &runs[0], cup->group_rows, n, stage->last_day, cup->calendar, &io[0], 1) == DK_CHANGED);
  assert(dg_progress(stage, &restarted, cup->group_rows, n, stage->last_day, cup->calendar, &io[0], 1) == DK_CHANGED);
  assert(cup->created == 1 && restarted.seen[0]);
  runs[0] = restarted;
  assert(dg_progress(stage, &runs[0], cup->group_rows, n - 1, stage->last_day, cup->calendar, &io[0], 1) == DK_ERROR);

  for (unsigned i = 0; i < 2; i++) {
    cup = &cups[i];
    stage = &cup->groups;
    for (unsigned r = 0; r < runs[i].cup.rounds; r++) {
      unsigned ties = dk_ties(&runs[i].cup, r);
      for (unsigned t = 0; t < ties; t++) {
        dk_fixture* f = &cup->ties[r][t];
        if (f->status == DK_ABSENT)
          assert(dg_progress(stage, &runs[i], cup->group_rows, stage->games_count, stage->last_day,
                             cup->calendar, &io[i], 1) == DK_CHANGED);
        assert(f->status == DK_PENDING);
        f->status = DK_PLAYED; f->winner = f->home;
      }
      assert(dg_progress(stage, &runs[i], cup->group_rows, stage->games_count, stage->last_day,
                         cup->calendar, &io[i], 1) == (r + 1 == runs[i].cup.rounds ? DK_FINISHED : DK_CHANGED));
    }
    dk_runner reloaded = {0};
    assert(dg_progress(stage, &reloaded, cup->group_rows, stage->games_count, stage->last_day,
                       cup->calendar, &io[i], 1) == DK_FINISHED);
    assert(cup->created == stage->bracket.count - 1 && dk_champion(&reloaded.cup));
    printf("%u clubs: %u group games, %u qualifiers and %u knockout matches\n",
           fields[i], stage->games_count, stage->bracket.count, cup->created);
  }
  puts("Group schedule, edition checks, interrupted handoff and independent recovery passed");
  return 0;
}
