#ifndef FL26_DOMESTIC_GROUPS_H
#define FL26_DOMESTIC_GROUPS_H

/* Included after the stock ccup group helpers and the dormant runner. */
#define DG_MAX_SIZE 8
#define DG_MAX_DAYS (2 * (DG_MAX_SIZE - 1))
#define DG_MAX_GAMES (CCUP_MAX_ENTRY * (DG_MAX_SIZE - 1))

typedef struct { uint32_t day; uint8_t group, home, away; } dg_game;
typedef struct {
  uint32_t match, edition, day, home, away;
  uint16_t cid, reg;
  uint8_t status, home_goals, away_goals;
} dg_result;

typedef struct {
  domestic_knockout bracket; /* placeholders until current-edition qualifiers are confirmed */
  uint32_t clubs[CCUP_MAX_GROUPS][DG_MAX_SIZE], last_day;
  dg_game games[DG_MAX_GAMES];
  uint16_t master, games_count;
  uint8_t groups, size, qualifiers;
} dg_stage;

static inline uint16_t dg_group_reg(const dg_stage* stage, unsigned group)
{
  return (uint16_t)(stage->master + (group + 1) * 1024); /* ccup replica convention */
}

/* The packet supplies group-major clubs followed by the usual knockout tie
   references. The caller supplies absolute matchdays, in order within each group. */
static inline int dg_init(dg_stage* stage, const uint32_t* words, unsigned len,
                          const uint32_t* days, unsigned days_count)
{
  if (stage->bracket.edition || !words || len < 9 || words[0] != 1 || !days) return 0;
  unsigned master = words[4], groups = words[5], size = words[6], legs = words[7], qualifiers = words[8];
  if (!master || master >= 1024 || master == words[2] || !groups || groups > CCUP_MAX_GROUPS
      || size < 2 || size > DG_MAX_SIZE || legs < 1 || legs > 2 || !qualifiers || qualifiers > size) return 0;
  unsigned field = groups * size, advancing = groups * qualifiers;
  unsigned slots = size + size % 2, per_leg = slots - 1, group_days = legs * per_leg;
  if (field > CCUP_MAX_ENTRY || advancing < 2 || len < 9 + field || days_count != groups * group_days) return 0;
  for (unsigned i = 0; i < field; i++) {
    if (!words[9 + i] || words[9 + i] >= (1u << 18)) return 0;
    for (unsigned j = 0; j < i; j++) if (words[9 + j] == words[9 + i]) return 0;
  }
  dg_stage next = {.master = (uint16_t)master, .groups = (uint8_t)groups, .size = (uint8_t)size,
                   .qualifiers = (uint8_t)qualifiers};
  unsigned per;
  if (!ccup_league_groups(words + 9, field, groups, next.clubs, &per) || per != size) return 0;
  uint32_t packet[5 + CCUP_MAX_ENTRY + DK_MAX_ROUNDS + 2 * (CCUP_MAX_ENTRY - 1)] = {
    1, words[1], words[2], words[3], advancing
  };
  unsigned graph_words = len - 9 - field;
  if (graph_words > sizeof packet / sizeof *packet - 5 - advancing) return 0;
  for (unsigned i = 0; i < advancing; i++) packet[5 + i] = i + 1;
  memcpy(packet + 5 + advancing, words + 9 + field, graph_words * sizeof *words);
  if (!dk_init(&next.bracket, packet, 5 + advancing + graph_words)) return 0;

  for (unsigned g = 0; g < groups; g++) {
    const uint32_t* dates = days + g * group_days;
    for (unsigned d = 0; d < group_days; d++) {
      if (dates[d] / 365 < 1990 || dates[d] / 365 > 2200 || (d && dates[d] <= dates[d - 1])) return 0;
      if (dates[d] > next.last_day) next.last_day = dates[d];
    }
    /* Circle rotation with one fixed position. An odd group rotates a bye. */
    uint8_t order[DG_MAX_SIZE];
    for (unsigned i = 0; i < slots; i++) order[i] = (uint8_t)i;
    for (unsigned d = 0; d < per_leg; d++) {
      for (unsigned t = 0; t < slots / 2; t++) {
        unsigned a = order[t], b = order[slots - t - 1];
        if (a == size || b == size) continue;
        int swap = (d + t) % 2;
        uint8_t home = (uint8_t)(swap ? b : a), away = (uint8_t)(swap ? a : b);
        next.games[next.games_count++] = (dg_game){dates[d], (uint8_t)g, home, away};
        if (legs == 2)
          next.games[next.games_count++] = (dg_game){dates[d + per_leg], (uint8_t)g, away, home};
      }
      uint8_t last = order[slots - 1];
      for (unsigned i = slots - 1; i > 1; i--) order[i] = order[i - 1];
      order[1] = last;
    }
  }
  *stage = next;
  return 1;
}

typedef struct { uint32_t club; int points, difference, goals; } dg_row;

/* The stock count_table ordering plus canonical club ID for an exact tie. */
static inline int dg_better(dg_row a, dg_row b)
{
  if (a.points != b.points) return a.points > b.points;
  if (a.difference != b.difference) return a.difference > b.difference;
  if (a.goals != b.goals) return a.goals > b.goals;
  return a.club < b.club;
}

static inline int dg_qualify(const dg_stage* stage, const dg_result* rows, unsigned n,
                             uint32_t now, uint32_t* out)
{
  if (!stage->bracket.edition || (n && !rows) || n > stage->games_count) return DK_ERROR;
  uint8_t seen[DG_MAX_GAMES] = {0};
  dg_row table[CCUP_MAX_GROUPS][DG_MAX_SIZE] = {{{0}}};
  for (unsigned g = 0; g < stage->groups; g++)
    for (unsigned i = 0; i < stage->size; i++) table[g][i].club = stage->clubs[g][i];
  unsigned played = 0;
  for (unsigned r = 0; r < n; r++) {
    const dg_result* row = &rows[r];
    if (row->cid != stage->bracket.cid || row->edition != stage->bracket.edition
        || (row->status != DK_PENDING && row->status != DK_PLAYED)) return DK_ERROR;
    for (unsigned j = 0; j < r; j++) if (rows[j].match == row->match) return DK_ERROR;
    unsigned i = 0;
    for (; i < stage->games_count; i++) {
      const dg_game* f = &stage->games[i];
      if (row->reg == dg_group_reg(stage, f->group) && row->day == f->day
          && row->home == stage->clubs[f->group][f->home] && row->away == stage->clubs[f->group][f->away]) break;
    }
    if (i == stage->games_count || seen[i]) return DK_ERROR;
    seen[i] = 1;
    if (row->status == DK_PENDING) {
      if (row->home_goals || row->away_goals) return DK_ERROR;
      continue;
    }
    if (row->day > now) return DK_ERROR;
    const dg_game* f = &stage->games[i];
    dg_row *home = &table[f->group][f->home], *away = &table[f->group][f->away];
    int diff = (int)row->home_goals - row->away_goals;
    home->points += diff > 0 ? 3 : diff == 0;
    away->points += diff < 0 ? 3 : diff == 0;
    home->difference += diff;
    away->difference -= diff;
    home->goals += row->home_goals;
    away->goals += row->away_goals;
    played++;
  }
  if (played != stage->games_count) return DK_WAIT;
  for (unsigned g = 0; g < stage->groups; g++) {
    dg_row* t = table[g];
    for (unsigned i = 1; i < stage->size; i++)
      for (unsigned j = i; j && dg_better(t[j], t[j - 1]); j--) {
        dg_row tmp = t[j]; t[j] = t[j - 1]; t[j - 1] = tmp;
      }
  }
  /* All first places precede all second places, etc., in group order. */
  unsigned k = 0;
  for (unsigned place = 0; place < stage->qualifiers; place++)
    for (unsigned g = 0; g < stage->groups; g++) {
      uint32_t club = table[g][place].club;
      for (unsigned j = 0; j < k; j++) if (out[j] == club) return DK_ERROR;
      out[k++] = club;
    }
  return DK_FINISHED;
}

static inline int dg_progress(const dg_stage* stage, dk_runner* run, const dg_result* rows, unsigned n,
                               uint32_t today, const dk_round_plan* plan, const dk_runtime* io, int create)
{
  if (!plan || plan[0].day < stage->last_day + (plan[0].rules ? 3 : 1)) return DK_ERROR;
  domestic_knockout qualified = stage->bracket;
  int status = dg_qualify(stage, rows, n, today, qualified.clubs);
  if (status != DK_FINISHED) return run->cup.edition ? DK_ERROR : status;
  if (run->cup.edition) {
    if (!dk_same_graph(&run->cup, &qualified)
        || memcmp(run->plan, plan, run->cup.rounds * sizeof *plan)) return DK_ERROR;
    return dk_step(run, io, create);
  }
  dk_runner next = {0};
  if (!dk_runner_init(&next, &qualified, plan, qualified.rounds)) return DK_ERROR;
  status = dk_recover(&next, io);
  if (status == DK_ERROR) return DK_ERROR;
  *run = next;
  return status == DK_FINISHED ? DK_FINISHED : DK_CHANGED;
}

#endif
