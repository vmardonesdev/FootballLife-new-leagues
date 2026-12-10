#ifndef FL26_DOMESTIC_RUNTIME_H
#define FL26_DOMESTIC_RUNTIME_H

#include "fl26domestic_draw.h"

/* Builder contract v1. Every cup owns one competition/regulation, one graph
   template and one independent runner. The graph is re-identified with the
   sporting season; historical match records are never rewritten.
   Registration/date/cleanup behavior adapts the kcup implementation by
   Nissin in PR #156, commit 9ba3304b6df6f5e7be38db83981464b465bf4d3c. */
#define DR_VERSION 2
#define DR_MAX_CUPS 32
#define DR_MAX_DIVISIONS 8
#define DR_MAX_GRAPH 640
#define DR_MAX_ROUNDS DK_MAX_ROUNDS

typedef struct {
  uint16_t cid, reg, display_region, league_reg;
  uint32_t graph_words[DR_MAX_GRAPH];
  unsigned graph_len;
  uint8_t european, rounds, divisions;
  uint16_t division_reg[DR_MAX_DIVISIONS], top[DR_MAX_DIVISIONS];
  uint8_t entry[DR_MAX_DIVISIONS];
  uint8_t draw_random;
  uint32_t draw_seed;
  uint16_t day[DR_MAX_ROUNDS], second[DR_MAX_ROUNDS], fill[DR_MAX_ROUNDS];
  uint8_t rules[DR_MAX_ROUNDS];
  uint32_t edition, cleaned_edition;
  domestic_knockout graph;
  dk_runner runner;
  dk_round_plan plan[DK_MAX_ROUNDS];
  unsigned timeline;
  int initialized, registered, complete, failed;
} domestic_runtime_cup;

static domestic_runtime_cup g_domestic_runtime[DR_MAX_CUPS];
static unsigned g_domestic_runtime_count;

static int dr_abs_day(const domestic_runtime_cup* cup, uint32_t edition, unsigned day)
{
  return (int)(edition * 365 + day +
               (cup->european && day < 181 ? 365 : 0));
}

static uint32_t dr_edition(const domestic_runtime_cup* cup)
{
  int date = game_date();
  if (date < 0) return 0;
  int year = date / 365, day = date % 365;
  return (uint32_t)(year - (cup->european && day < 182));
}

static uint32_t dr_date_edition(const domestic_runtime_cup* cup, int date)
{
  if (date < 0) return 0;
  int year = date / 365, day = date % 365;
  return (uint32_t)(year - (cup->european && day < 182));
}

static int dr_slot_match_id(const uint32_t* slot, unsigned leg)
{
  const uint16_t* ids = (const uint16_t*)(slot + 2);
  if (ids[0] == 0xffff || (leg && ids[1] == 0xffff)) return -1;
  return ids[leg];
}

static unsigned dr_calendar_hits(const unsigned char* calendar, uint32_t id)
{
  unsigned hits = 0;
  if (!calendar) return 0;
  for (unsigned day = 0; day < 365; day++)
    for (int i = 0; i < lay_day_ids(); i++)
      hits += lay_day_id(calendar + (size_t)day * lay_day_size(), i) == id;
  return hits;
}

/* Retire only round slots and calendar links that still belong to this
   competition. Match records remain as native history. */
static int dr_retire_prior(domestic_runtime_cup* cup)
{
  if (!g_base) return 0;
  unsigned char* own = ((owner_fn)(uintptr_t)(g_base + OWNER_RVA))();
  unsigned char* block = own ? *(unsigned char**)(own + 0x48) : 0;
  if (!block) return 0;
  unsigned char* rounds = block + RT_OFF;
  unsigned char* calendar = block + lay_calendar();
  uint64_t kinds = domestic_native_kinds();
  uint32_t ids[DR_MAX_GRAPH];
  unsigned nids = 0, stale = 0;
  for (unsigned r = 0; r < RT_N; r++) {
    unsigned char* row = rounds + (size_t)r * RT_REC;
    if (*(uint16_t*)row != cup->reg) continue;
    unsigned kind = *(uint32_t*)(row + 0x204) >> 26;
    if (!(kinds & (UINT64_C(1) << kind)) || ko_slots(row) <= 0) continue;
    const uint32_t* first = ko_slot(row, 0);
    const uint16_t* first_ids = (const uint16_t*)(first + 2);
    unsigned char* match = first_ids[0] == 0xffff ? 0 : ko_match(first_ids[0], cup->reg);
    if (!match || dr_edition(cup) == dr_date_edition(cup, ko_mdate(match))) continue;
    stale++;
    for (int s = 0; s < ko_slots(row); s++) {
      const uint32_t* slot = ko_slot(row, s);
      for (unsigned leg = 0; leg < 2; leg++) {
        int slot_id = dr_slot_match_id(slot, leg);
        if (slot_id < 0) continue;
        const unsigned char* linked = ko_match((uint16_t)slot_id, cup->reg);
        if (!linked || *(uint16_t*)(linked + 4) != cup->reg || nids == DR_MAX_GRAPH ||
            dr_calendar_hits(calendar, kc_mid(linked)) != 1)
          return 0;
        uint32_t mid = kc_mid(linked);
        unsigned j = 0;
        while (j < nids && ids[j] != mid) j++;
        if (j == nids) ids[nids++] = mid;
      }
    }
  }
  if (!stale) return 1;
  for (unsigned d = 0; d < 365; d++) {
    unsigned char* entry = calendar + (size_t)d * lay_day_size();
    unsigned size = *(uint16_t*)(entry + lay_day_count()), out = 0;
    if (size > (unsigned)lay_day_ids()) return 0;
    for (unsigned i = 0; i < size; i++) {
      uint32_t id = lay_day_id(entry, i);
      unsigned j = 0;
      while (j < nids && ids[j] != id) j++;
      if (j == nids) lay_day_set(entry, out++, id);
    }
    *(uint16_t*)(entry + lay_day_count()) = (uint16_t)out;
    for (; out < size; out++) lay_day_set(entry, out, 0xffff);
  }
  for (unsigned r = 0; r < RT_N; r++) {
    unsigned char* row = rounds + (size_t)r * RT_REC;
    if (*(uint16_t*)row != cup->reg) continue;
    unsigned kind = *(uint32_t*)(row + 0x204) >> 26;
    if (!(kinds & (UINT64_C(1) << kind)) || ko_slots(row) <= 0) continue;
    const uint16_t* ids_ = (const uint16_t*)(ko_slot(row, 0) + 2);
    unsigned char* match = ids_[0] == 0xffff ? 0 : ko_match(ids_[0], cup->reg);
    if (!match) continue;
    uint32_t match_edition = dr_date_edition(cup, ko_mdate(match));
    if (match_edition == cup->edition) continue;
    for (int s = 0; s < ko_slots(row); s++) memset(ko_slot(row, s), 0xff, 32);
    *(uint32_t*)(row + 0x204) &= ~0x3ffffffu;
  }
  logf("fl26swiss: domestic runtime -- retired %u prior-edition round record(s) of reg %u, "
       "%u calendar link(s); matches kept", stale, (unsigned)cup->reg, nids);
  return 1;
}

static int dr_register(domestic_runtime_cup* cup)
{
  if (cup->registered) return 1;
  if (!get_rec(cup->reg)) {
    logf("fl26swiss: domestic runtime -- reg %u is not in this world", (unsigned)cup->reg);
    return 0;
  }
  int matches = ccup_matches(cup->reg);
  if (matches > 0) { cup->registered = 1; return 1; }
  if (matches < 0) return 0;
  unsigned char* existing = get_rec(cup->reg);
  if (existing && *(uint32_t*)(existing + 0x80) == cup->cid
      && *(uint16_t*)(existing + 0x2fc) != 0xffff && (existing[0x305] & 1)) {
    cup->registered = 1;
    return 1;
  }
  start_stage(0, cup->reg);
  unsigned char* rec = get_rec(cup->reg);
  if (!rec || *(uint32_t*)(rec + 0x80) != cup->cid) return 0;
  if (rec_count(rec)) {
    uint32_t none[1] = {0};
    u32vec empty = {none, none, none};
    ((setclr_fn)(uintptr_t)g_tramp_setcl)(cup->reg, &empty, 1);
    run_flush();
    rec = get_rec(cup->reg);
    if (!rec || rec_count(rec)) return 0;
  }
  uint16_t id = cup->reg;
  struct { uint16_t* b; uint16_t* e; uint16_t* c; } regs = {&id, &id + 1, &id + 1};
  ((regall_fn)(uintptr_t)(g_base + REGALL_RVA))(0, &regs);
  run_flush();
  rec = get_rec(cup->reg);
  if (!rec || *(uint32_t*)(rec + 0x80) != cup->cid || !(rec[0x305] & 1)
      || ccup_matches(cup->reg) != 0) return 0;
  cup->registered = 1;
  logf("fl26swiss: domestic runtime -- reg %u registered empty for edition %u",
       (unsigned)cup->reg, cup->edition);
  return 1;
}

/* A later edition keeps the proven bracket shape but takes its field from the
   current divisions. stc_league filters last season's kept table by current
   membership, then appends any current members absent from it. */
static int dr_refresh_clubs(domestic_runtime_cup* cup, uint32_t* words, uint32_t edition)
{
  unsigned count = words[4], cursor = 5;
  if (count < 2 || count > DK_MAX_CLUBS) return 0;
  uint32_t selected[DK_MAX_CLUBS];
  uint8_t entries[DK_MAX_CLUBS];
  unsigned used = 0;
  for (unsigned d = 0; d < cup->divisions; d++) {
    uint32_t teams[DK_MAX_CLUBS];
    unsigned n = stc_league(cup->division_reg[d], teams, DK_MAX_CLUBS);
    unsigned top = cup->top[d];
    if (n < top || top > count - used) {
      logf("domestic diagnostic: division %u has %u clubs, expected %u",
           (unsigned)cup->division_reg[d], n, top);
      return 0;
    }
    for (unsigned i = 0; i < top; i++) {
      if (has_club(selected, used, teams[i])) return 0;
      selected[used] = teams[i];
      entries[used] = cup->entry[d];
      used++;
    }
  }
  if (used != count) return 0;
  if (cup->draw_random) dr_draw_shuffle(selected, entries, count, cup->draw_seed, edition);
  for (unsigned i = 0; i < count; i++) words[cursor++] = selected[i] >> 14;
  if (words[0] >= 2) {
    unsigned entry_cursor = 5 + count;
    for (unsigned i = 0; i < count; i++) {
      if (!entries[i]) return 0;
      words[entry_cursor + i] = entries[i];
    }
  }
  return 1;
}

static int dr_initialize(domestic_runtime_cup* cup)
{
  if (cup->failed || !g_base) return 0;
  uint32_t edition = dr_edition(cup);
  if (!edition) return 0;
  if (cup->initialized && cup->timeline == (unsigned)g_timeline && cup->edition == edition)
    return 1;
  if (cup->initialized && cup->timeline == (unsigned)g_timeline && cup->edition != edition)
    return 1; /* the next day-tick retires the old edition */
  uint32_t words[DR_MAX_GRAPH];
  memcpy(words, cup->graph_words, cup->graph_len * sizeof *words);
  words[3] = edition;
  if (!dr_refresh_clubs(cup, words, edition)) {
    logf("domestic diagnostic: participant refresh failed");
    return 0;
  }
  domestic_knockout graph = {0};
  if (!domestic_knockout_init(&graph, words, cup->graph_len)) {
    logf("domestic diagnostic: knockout graph rejected");
    return 0;
  }
  uint32_t days[DK_MAX_ROUNDS];
  for (unsigned r = 0; r < cup->rounds; r++) {
    days[r] = (uint32_t)dr_abs_day(cup, edition, cup->day[r]);
    if (cup->second[r] && days[r] >= (uint32_t)dr_abs_day(cup, edition, cup->second[r])) return 0;
  }
  dk_round_plan plan[DK_MAX_ROUNDS] = {{0}};
  if (!dk_plan_rounds(&graph, days, domestic_native_kinds(), plan)) {
    logf("domestic diagnostic: round planning failed");
    return 0;
  }
  for (unsigned r = 0; r < cup->rounds; r++) plan[r].rules = cup->rules[r];
  if (cup->second[0]) {
    for (unsigned r = 0; r < cup->rounds; r++) {
      plan[r].second_day = cup->second[r]
                           ? (uint32_t)dr_abs_day(cup, edition, cup->second[r]) : 0;
      if (plan[r].second_day && !(plan[r].rules & DK_RULE_EXPLICIT)) return 0;
    }
  }
  dk_runner runner = {0};
  if (!dk_runner_init(&runner, &graph, plan, cup->rounds)) {
    logf("domestic diagnostic: runner initialization failed");
    return 0;
  }
  cup->graph = graph;
  cup->runner = runner;
  cup->plan[0] = plan[0];
  for (unsigned r = 1; r < cup->rounds; r++) cup->plan[r] = plan[r];
  cup->edition = edition;
  cup->timeline = (unsigned)g_timeline;
  cup->initialized = 1;
  cup->registered = 0;
  cup->complete = 0;
  return 1;
}

static int dr_new_edition(domestic_runtime_cup* cup)
{
  if (!dr_retire_prior(cup)) return 0;
  memset(&cup->graph, 0, sizeof cup->graph);
  memset(&cup->runner, 0, sizeof cup->runner);
  memset(cup->plan, 0, sizeof cup->plan);
  cup->initialized = 0;
  return dr_initialize(cup);
}

static int dr_round_started(const domestic_runtime_cup* cup, unsigned round)
{
  if (round >= cup->rounds) return 0;
  for (unsigned c = 0; c < DK_MAX_CHUNKS; c++) {
    uint8_t kind = c ? cup->plan[round].extra[c - 1] : cup->plan[round].kind;
    if (!kind) continue;
    unsigned char* row = ko_round(cup->reg, kind);
    if (row && *(uint16_t*)row == cup->reg && ko_slots(row) > 0) return 1;
  }
  return 0;
}

static void domestic_runtime_tick(void)
{
  if (!g_tramp_daychk || !g_domestic_runtime_count || !g_base || game_date() < 0) return;
  for (unsigned i = 0; i < g_domestic_runtime_count; i++) {
    domestic_runtime_cup* cup = &g_domestic_runtime[i];
    if (cup->failed) continue;
    if (cup->initialized && cup->timeline != (unsigned)g_timeline) {
      memset(&cup->runner, 0, sizeof cup->runner);
      cup->initialized = 0;
      cup->registered = 0;
      cup->complete = 0;
      cup->cleaned_edition = 0;
    }
    uint32_t edition = dr_edition(cup);
    /* Do not initialize before the first contracted edition. */
    if (edition && edition < cup->graph_words[3]) continue;
    if (!edition || !dr_initialize(cup)) {
      cup->failed = 1;
      logf("fl26swiss: domestic runtime -- reg %u could not initialize edition %u",
           (unsigned)cup->reg, edition);
      continue;
    }
    if (cup->edition != edition) {
      if (!dr_new_edition(cup)) {
        cup->failed = 1;
        logf("fl26swiss: domestic runtime -- reg %u stopped before edition %u cleanup",
             (unsigned)cup->reg, edition);
      } else {
        cup->cleaned_edition = edition;
      }
      continue;
    }
    if (cup->cleaned_edition != edition) {
      if (!dr_retire_prior(cup)) {
        cup->failed = 1;
        logf("fl26swiss: domestic runtime -- reg %u stopped at stale edition cleanup",
             (unsigned)cup->reg);
        continue;
      }
      cup->cleaned_edition = edition;
    }
    if (cup->complete) continue;
    if (!dr_register(cup)) {
      cup->failed = 1;
      logf("fl26swiss: domestic runtime -- reg %u registration did not establish an active empty master",
           (unsigned)cup->reg);
      continue;
    }
    unsigned round = cup->runner.completed;
    if (round < cup->rounds) {
      int now = game_date();
      int first = dr_abs_day(cup, cup->edition, cup->fill[round]);
      int match_day = dr_abs_day(cup, cup->edition, cup->day[round]);
      if (!dr_round_started(cup, round) && (now < first || now >= match_day)) continue;
    }
    int status = dk_step(&cup->runner, &DOMESTIC_NATIVE_IO, 1);
    if (status == DK_ERROR) {
      cup->failed = 1;
      logf("fl26swiss: domestic runtime -- reg %u stopped in round %u at a fixture or recovery mismatch",
           (unsigned)cup->reg, cup->runner.completed + 1);
      continue;
    }
    if (status == DK_CHANGED) {
      unsigned char* rec = get_rec(cup->reg);
      uint32_t field[128];
      unsigned n = 0;
      if (rec) {
        uint32_t* clubs = rec_clubs(rec), count = rec_count(rec);
        for (unsigned k = 0; k < count && n < 128; k++)
          if (clubs[k] >> 14) field[n++] = canon_club(clubs[k]);
      }
      u32vec vec = {field, field + n, field + n};
      if (g_tramp_setcl) {
        ((setclr_fn)(uintptr_t)g_tramp_setcl)(cup->reg, &vec, 1);
        run_flush();
      }
      sched_rebuild("Advanced domestic cup round");
      logf("fl26swiss: domestic runtime -- reg %u edition %u round %u staged",
           (unsigned)cup->reg, cup->edition, cup->runner.completed + 1);
    } else if (status == DK_FINISHED) {
      cup->complete = 1;
      uint32_t champion = dk_champion(&cup->runner.cup);
      cupwin_t* winner = cupwin_of(cup->reg);
      if (!winner && champion && g_ncupwin < 32) {
        winner = &g_cupwin[g_ncupwin++];
        winner->reg = cup->reg;
      }
      if (winner && champion) {
        winner->day = abs_day();
        winner->club = champion;
        state_store();
      }
      logf("fl26swiss: domestic runtime -- reg %u edition %u champion %u",
           (unsigned)cup->reg, cup->edition, champion);
    }
  }
}

static int domestic_runtime_dates(uint64_t reg, void* raw, uint64_t* result)
{
  uint16_t id = (uint16_t)reg;
  domestic_runtime_cup* cup = 0;
  for (unsigned i = 0; i < g_domestic_runtime_count; i++)
    if (g_domestic_runtime[i].reg == id) cup = &g_domestic_runtime[i];
  if (!cup || !dr_initialize(cup)) return 0;
  uint32_t edition = dr_edition(cup);
  if (cup->edition != edition) {
    if (!dr_new_edition(cup)) return 0;
    cup->cleaned_edition = edition;
  }
  date_t records[38];
  unsigned count = 0;
  for (unsigned r = 0; r < cup->rounds; r++) {
    unsigned ties = dk_ties(&cup->graph, r);
    for (unsigned c = 0; c < dk_chunk_count(ties); c++) {
      uint8_t kind = c ? cup->plan[r].extra[c - 1] : cup->plan[r].kind;
      unsigned add = cup->second[r] ? 2 : 1;
      if (count + add > sizeof records / sizeof *records) return 0;
      if (cup->second[r]) {
        records[count++] = (date_t){cup->day[r], kind, 0};
        records[count++] = (date_t){cup->second[r], kind, 1};
      } else {
        records[count++] = (date_t){cup->day[r], kind, 2};
      }
    }
  }
  *result = ((date_fn)(uintptr_t)g_tramp_date)((reg & ~(uint64_t)0xffff) | 17, raw);
  vec_t* vec = (vec_t*)raw;
  uintptr_t b = (uintptr_t)vec->b, e = (uintptr_t)vec->e, cap = (uintptr_t)vec->c;
  int valid = b && !(b % _Alignof(date_t)) && b <= e && e <= cap
      && !((e - b) % sizeof(date_t)) && !((cap - b) % sizeof(date_t));
  if (!valid || (e - b) / sizeof(date_t) < count) {
    if (valid) vec->e = vec->b;
    logf("fl26swiss: domestic runtime -- reg %u date vector cannot hold %u record(s)",
         (unsigned)id, count);
    return 1;
  }
  memcpy(vec->b, records, count * sizeof *records);
  vec->e = vec->b + count * sizeof *records;
  static unsigned said[DR_MAX_CUPS];
  if (!said[cup - g_domestic_runtime]++)
    logf("fl26swiss: domestic runtime -- reg %u edition %u dated with %u record(s)",
         (unsigned)id, cup->edition, count);
  return 1;
}

static void domestic_runtime_category(void* cat, uint16_t** vec, int before, uintptr_t ra)
{
  (void)ra;
  if (!cat || !vec || !g_base || before) return;
  uintptr_t begin = (uintptr_t)vec[0], end = (uintptr_t)vec[1], cap = (uintptr_t)vec[2];
  if (!begin || begin > end || end > cap || ((begin | end | cap) & 1)) return;
  unsigned region = *(uint32_t*)cat;
  for (unsigned i = 0; i < g_domestic_runtime_count; i++) {
    domestic_runtime_cup* cup = &g_domestic_runtime[i];
    if (!cup->display_region || cup->display_region != region) continue;
    uint16_t* begin = vec[0], *end = vec[1];
    int found = 0;
    for (uint16_t* p = begin; p && p < end; p++) found += *p == cup->reg;
    if (found) continue;
    unsigned char* master = find_rec(cup->reg);
    if (!master || *(uint32_t*)(master + 0x80) != cup->cid
        || !(master[0x305] & 1)
        || (*(uint32_t*)(master + 0x308) & 0x1f800000u) == 0x11000000u) continue;
    static const unsigned char push[] = {0x48,0x89,0x5c,0x24,0x08,0x57,0x48,0x83,0xec,0x20};
    if (memcmp((const void*)(g_base + PUSH16_RVA), push, sizeof push)) {
      logf("fl26swiss: domestic runtime -- Competition Info vector signature differs");
      return;
    }
    uint16_t id = cup->reg;
    ((push16_fn)(uintptr_t)(g_base + PUSH16_RVA))(vec, &id);
    logf("fl26swiss: domestic runtime -- reg %u shown in Competition Info region %u",
         (unsigned)cup->reg, region);
  }
}

__declspec(dllexport) int fl26_swiss_domestic_cups(const uint32_t* words, int count)
{
  if (g_base || !words || count < 11 || g_domestic_runtime_count == DR_MAX_CUPS) return -1;
  unsigned version = words[0], cid = words[1], reg = words[2], display = words[3], league = words[4];
  unsigned european = words[5], rounds = words[6], divisions = words[7];
  unsigned draw_random = words[8];
  if (version != DR_VERSION || !cid || cid >= DOMESTIC_ID_LIMIT || !reg || reg >= DOMESTIC_ID_LIMIT
      || !display || !league || league >= DOMESTIC_ID_LIMIT || european > 1
      || !rounds || rounds > DK_MAX_ROUNDS || !divisions || divisions > DR_MAX_DIVISIONS
      || draw_random > 1 || (!draw_random && words[9] != 0))
    return -1;
  unsigned cursor = 10, arrays = 3 * divisions + 4 * rounds;
  if (count < (int)(cursor + arrays + 5)) return -1;
  domestic_runtime_cup pending = {0};
  pending.cid = (uint16_t)cid;
  pending.reg = (uint16_t)reg;
  pending.display_region = (uint16_t)display;
  pending.league_reg = (uint16_t)league;
  pending.european = (uint8_t)european;
  pending.rounds = (uint8_t)rounds;
  pending.divisions = (uint8_t)divisions;
  pending.draw_random = (uint8_t)draw_random;
  pending.draw_seed = words[9];
  for (unsigned i = 0; i < divisions; i++) {
    unsigned dreg = words[cursor++], top = words[cursor++], entry = words[cursor++];
    if (!dreg || dreg >= DOMESTIC_ID_LIMIT || !top || top > DK_MAX_CLUBS
        || !entry || entry > rounds) return -1;
    pending.division_reg[i] = (uint16_t)dreg;
    pending.top[i] = (uint16_t)top;
    pending.entry[i] = (uint8_t)entry;
  }
  for (unsigned i = 0; i < rounds; i++) {
    unsigned day = words[cursor++], second = words[cursor++], fill = words[cursor++], rules = words[cursor++];
    if (day >= 365 || second >= 365 || fill >= 365 || rules >= 32 || (second && second <= day))
      return -1;
    pending.day[i] = (uint16_t)day;
    pending.second[i] = (uint16_t)second;
    pending.fill[i] = (uint16_t)fill;
    pending.rules[i] = (uint8_t)rules;
  }
  pending.graph_len = count - cursor;
  if (!pending.graph_len || pending.graph_len > DR_MAX_GRAPH) return -1;
  for (unsigned i = 0; i < pending.graph_len; i++) {
    if (words[cursor + i] > 0xffffffffu) return -1;
    pending.graph_words[i] = words[cursor + i];
  }
  if (g_domestic_owners[reg][0] != cid) return -1;
  for (unsigned i = 0; i < g_domestic_runtime_count; i++)
    if (g_domestic_runtime[i].reg == reg || g_domestic_runtime[i].cid == cid) return -1;
  domestic_knockout graph = {0};
  if (!domestic_knockout_init(&graph, pending.graph_words, pending.graph_len)
      || graph.cid != cid || graph.reg != reg || graph.rounds != rounds)
    return -1;
  unsigned selected = 0;
  for (unsigned i = 0; i < divisions; i++) selected += pending.top[i];
  if (selected != graph.count) return -1;
  g_domestic_runtime[g_domestic_runtime_count++] = pending;
  logf("fl26swiss: domestic runtime -- accepted %s reg %u cid %u, %u round(s), %u division(s)",
       display == 26 ? "generated" : "staged", reg, cid, rounds, divisions);
  return 1;
}

static int domestic_runtime_ready(void)
{
  if (g_domestic_declared && !g_domestic_count) return 0;
  if (!g_domestic_count) return 1;
  if (g_domestic_runtime_count != (unsigned)g_domestic_count) return 0;
  for (unsigned reg = 0; reg < DOMESTIC_ID_LIMIT; reg++) {
    if (!g_domestic_owners[reg][0]) continue;
    int found = 0;
    for (unsigned i = 0; i < g_domestic_runtime_count; i++)
      if (g_domestic_runtime[i].reg == reg
          && g_domestic_runtime[i].cid == g_domestic_owners[reg][0]) found = 1;
    if (!found) return 0;
  }
  return 1;
}

#endif
