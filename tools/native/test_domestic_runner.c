/* Exercise the runner with an authoritative scratch fixture table. */
#include "fl26swiss.c"
#undef NDEBUG
#include <assert.h>

#define EDITION 2027
#define OPENING 0x20
#define FINAL_KIND 0x35

typedef struct {
  uint16_t cid, reg;
  dk_round_plan plan[DK_MAX_ROUNDS];
  uint8_t ties[DK_MAX_ROUNDS];
  dk_fixture fixtures[DK_MAX_ROUNDS][DK_MAX_LOGICAL_TIES];
  unsigned creations, orphan, lose_write;
} fixture_cup;

typedef struct { fixture_cup cups[2]; unsigned next_match; } fixture_db;

static fixture_cup* mock_find(void* ctx, dk_round_key key)
{
  fixture_db* db = ctx;
  for (unsigned i = 0; i < 2; i++)
    if (db->cups[i].reg == key.reg && db->cups[i].cid == key.cid) return &db->cups[i];
  return 0;
}

static dk_fixture* mock_chunk(fixture_cup* src, unsigned kind, unsigned n)
{
  if (!src || src->orphan) return 0;
  for (unsigned r = 0; r < DK_MAX_ROUNDS; r++)
    for (unsigned c = 0; c < dk_chunk_count(src->ties[r]); c++) {
      if (kind != (c ? src->plan[r].extra[c - 1] : src->plan[r].kind)) continue;
      unsigned off = c * DK_MAX_ROUND_TIES;
      assert(n == dk_chunk_ties(src->ties[r] - off));
      return src->fixtures[r] + off;
    }
  return 0;
}

static int mock_read(void* ctx, dk_round_key key, unsigned n, dk_fixture* out)
{
  dk_fixture* chunk = mock_chunk(mock_find(ctx, key), key.round.kind, n);
  if (!chunk) return 0;
  memcpy(out, chunk, n * sizeof *out);
  return 1;
}

static void mock_create(void* ctx, dk_round_key key, unsigned n, unsigned index, uint32_t (*pairs)[2])
{
  fixture_db* db = ctx;
  fixture_cup* src = mock_find(ctx, key);
  assert(src && !src->orphan && index < n);
  dk_fixture* chunk = mock_chunk(src, key.round.kind, n);
  assert(chunk);
  dk_fixture* f = &chunk[index];
  assert(f->status == DK_ABSENT);
  src->creations++;
  if (src->lose_write) { src->lose_write = 0; return; }
  *f = (dk_fixture){++db->next_match, key.round.day, pairs[index][0], pairs[index][1], 0, DK_PENDING};
}

static void finish(dk_fixture* f)
{
  assert(f->status == DK_PENDING);
  f->winner = f->home;
  f->status = DK_PLAYED;
}

static dk_runner fresh(unsigned cid, unsigned reg, unsigned edition)
{
  const uint32_t words[] = {1, cid, reg, edition, 4, 11, 12, 13, 14, 2, 1, 4, 2, 3, 1, 5, 6};
  dk_round_plan dates[] = {{edition * 365 + 95, OPENING}, {edition * 365 + 102, FINAL_KIND}};
  domestic_knockout graph = {0};
  dk_runner r = {0};
  assert(domestic_knockout_init(&graph, words, sizeof words / sizeof words[0]));
  assert(dk_runner_init(&r, &graph, dates, 2));
  return r;
}

/* Map only the handful of executable sites used by the adapter. The edit block
   contains four match records, two regulations and a four-slot calendar. */
#define FAKE_CAL 0x2000
static unsigned char fake_block[0x2000 + 365 * (0x94 + 16) + 16];
static unsigned char fake_owner[0x50], fake_master[0x314], fake_league[0x314], fake_round[0x208];
static unsigned char fake_group_master[0x314], fake_group[0x314];
static unsigned native_created, width;
static int round_exists;

static unsigned char* native_page(unsigned rva)
{
  void* page = (void*)(uintptr_t)(g_base + (rva & ~0xfffu));
  assert(VirtualAlloc(page, 0x1000, MEM_COMMIT, PAGE_EXECUTE_READWRITE) == page);
  return (unsigned char*)(uintptr_t)(g_base + rva);
}

static void native_patch(unsigned rva, const char* op, unsigned len, uint32_t value)
{
  unsigned char* p = native_page(rva);
  memcpy(p, op, len);
  memcpy(p + len, &value, sizeof value);
}

static void native_stub(unsigned rva, uintptr_t target)
{
  unsigned char* p = native_page(rva);
  p[0] = 0x48; p[1] = 0xb8; memcpy(p + 2, &target, sizeof target);
  p[10] = 0xff; p[11] = 0xe0;
}

static void* fake_getowner(void) { return fake_owner; }
static void* fake_getrec(void* blk, uint64_t id)
{
  if (blk != fake_block) return 0;
  if (id == 68) return fake_master;
  if (id == 370) return fake_group_master;
  if (id == 1394) return fake_group;
  return 0;
}
static void* fake_findrec(void* blk, uint64_t id) { return blk == fake_block && id == 1 ? fake_league : 0; }

static unsigned char* fake_match(void* blk, uint64_t id)
{
  uint32_t base = width == 4 ? 65536 : 0;
  return blk == fake_block && id >= base && id < base + 4
      ? fake_block + (id - base) * MATCH_STRIDE : 0;
}

static unsigned char* fake_findround(const uint16_t* reg, const uint32_t* kind)
{
  return round_exists && *reg == 68 && *kind == OPENING ? fake_round : 0;
}

static char fake_make(void* ctx, void* raw, uint64_t reg, uint64_t kind, uint64_t leg, uint64_t tie)
{
  const u32vec* teams = raw;
  assert(!ctx && reg == 68 && kind == OPENING && (leg == 0 || leg == 1 || leg == 2)
         && tie < 2 && teams->e - teams->b == 4);
  uint32_t id = (width == 4 ? 65536 : 0) + native_created++;
  unsigned char* match = fake_match(fake_block, id);
  assert(match && kc_mid(match) == 0xffff);
  memset(match, 0, MATCH_STRIDE);
  *(uint32_t*)match = id;
  *(uint16_t*)(match + 4) = (uint16_t)reg;
  match[6] = (unsigned char)kind;
  uint32_t* slot = ko_slot(fake_round, (int)tie);
  uint16_t* ids = (uint16_t*)(slot + 2);
  assert(ids[leg == 1] == 0xffff);
  ids[leg == 1] = (uint16_t)id;
  slot[3] = (uint32_t)tie << 22;
  round_exists = 1;
  return 1;
}

static char fake_schedule(void* ctx, uint64_t day, uint64_t id)
{
  assert(ctx && (day == 95 || day == 102));
  unsigned char* match = fake_match(fake_block, id);
  assert(match && *(uint32_t*)(match + 0x14) && *(uint32_t*)(match + 0x18));
  *(uint16_t*)(match + 8) = EDITION;
  match[10] = 4; match[11] = day == 95 ? 6 : 13;
  unsigned char* date = fake_block + FAKE_CAL + day * lay_day_size();
  uint16_t* count = (uint16_t*)(date + lay_day_count());
  assert(*count < 4);
  lay_day_set(date, (*count)++, (uint32_t)id);
  return 1;
}

static void test_native_adapter(unsigned test_width)
{
  width = test_width;
  g_base = (uintptr_t)VirtualAlloc(0, 0x1600000, MEM_RESERVE, PAGE_EXECUTE_READWRITE);
  assert(g_base);
  native_stub(OWNER_RVA, (uintptr_t)fake_getowner);
  native_stub(GETREC_RVA, (uintptr_t)fake_getrec);
  native_stub(FINDREC_RVA, (uintptr_t)fake_findrec);
  native_stub(FIXFIND_RVA, (uintptr_t)fake_findround);
  native_stub(MATCH_RVA, (uintptr_t)fake_match);
  native_stub(CREATE_RVA, (uintptr_t)fake_make);
  native_stub(KC_SCHED_RVA, (uintptr_t)fake_schedule);
  native_patch(MATCH_BASE_SITE, "\x48\x8d\x88", 3, 0);
  native_patch(MATCH_CAP_SITE, "\x81\xff", 2, 4);
  native_patch(0x0aed7b8, "\x48\x81\xc1", 3, FAKE_CAL);
  native_patch(0x0aed7b0, "\x44\x0f\xb7\x89", 4, FAKE_CAL + 365 * (0x94 + 4 * width));
  native_patch(0x14b87dd, "\x41\xbe", 2, 4);
  if (width == 4) memcpy(native_page(0x1350347), "\x44\x89\x24\x83", 4);
  else (void)native_page(0x1350347);
  *(void**)(fake_owner + 0x48) = fake_block;
  *(uint16_t*)(fake_block + TODAY_OFF) = 80;
  *(uint16_t*)(fake_block + TODAY_OFF + 8) = EDITION;
  for (unsigned d = 0; d < 365; d++)
  {
    *(uint16_t*)(fake_block + FAKE_CAL + d * lay_day_size() + lay_day_count()) = 0;
    for (int k = 0; k < lay_day_ids(); k++)
      lay_day_set(fake_block + FAKE_CAL + d * lay_day_size(), k, 0xffff);
  }
  for (unsigned i = 0; i < 4; i++) *(uint32_t*)(fake_block + i * MATCH_STRIDE) = 0xffff;
  *(uint16_t*)fake_master = 68;
  *(uint16_t*)(fake_master + 0x76) = 0xffff;
  *(uint32_t*)(fake_master + 0x80) = 56;
  *(uint32_t*)(fake_master + 0x84) = 3;
  *(uint16_t*)(fake_master + 0x2fc) = EDITION;
  fake_master[0x305] = 1;
  fake_league[0x30a] = 4;
  for (unsigned i = 0; i < 4; i++) rec_clubs(fake_league)[i] = (11 + i) << 14 | i;
  memset(fake_round, 0xff, sizeof fake_round);
  *(uint16_t*)fake_round = 68;
  *(uint32_t*)(fake_round + 0x204) = (OPENING << 26) | 2;

  dk_runner run = fresh(56, 68, EDITION);
  const unsigned char* day = domestic_calendar_day(EDITION * 365 + 95);
  *(uint16_t*)(day + lay_day_count()) = 4;
  assert(dk_step(&run, &DOMESTIC_NATIVE_IO, 1) == DK_ERROR && !native_created);
  *(uint16_t*)(day + lay_day_count()) = 0;
  assert(dk_step(&run, &DOMESTIC_NATIVE_IO, 1) == DK_CHANGED && native_created == 1);
  assert(dk_recover(&run, &DOMESTIC_NATIVE_IO) == DK_WAIT && native_created == 1);

  /* An orphan of the right kind must stop creation, even when the desired slot is blank. */
  unsigned char* orphan = fake_block + 3 * MATCH_STRIDE;
  *(uint32_t*)orphan = (width == 4 ? 65536 : 0) + 3;
  *(uint16_t*)(orphan + 4) = 68; orphan[6] = OPENING;
  assert(dk_step(&run, &DOMESTIC_NATIVE_IO, 1) == DK_ERROR && native_created == 1);
  *(uint32_t*)orphan = 0xffff;
  assert(dk_step(&run, &DOMESTIC_NATIVE_IO, 1) == DK_CHANGED && native_created == 2);
  assert(dk_step(&run, &DOMESTIC_NATIVE_IO, 1) == DK_WAIT && native_created == 2);
  *(uint16_t*)(fake_block + 8) = EDITION - 1;
  assert(dk_recover(&run, &DOMESTIC_NATIVE_IO) == DK_ERROR);
  *(uint16_t*)(fake_block + 8) = EDITION;
  for (unsigned i = 0; i < 2; i++) {
    unsigned char* match = fake_block + i * MATCH_STRIDE;
    match[7] |= 0x40;
    match[0x1c] = 1;
  }
  assert(dk_recover(&run, &DOMESTIC_NATIVE_IO) == DK_ERROR && !run.completed);
  *(uint16_t*)(fake_block + TODAY_OFF) = 95;
  assert(dk_recover(&run, &DOMESTIC_NATIVE_IO) == DK_WAIT && run.completed == 1);
  assert(run.cup.winners[0] == 11 && run.cup.winners[1] == 12);

  /* Two legs use both slot IDs, reverse home advantage and retain both native matches. */
  memset(fake_round, 0xff, sizeof fake_round);
  *(uint16_t*)fake_round = 68;
  *(uint32_t*)(fake_round + 0x204) = (OPENING << 26) | 2;
  for (unsigned i = 0; i < 4; i++) *(uint32_t*)(fake_block + i * MATCH_STRIDE) = 0xffff;
  for (unsigned d = 0; d < 365; d++)
  {
    *(uint16_t*)(fake_block + FAKE_CAL + d * lay_day_size() + lay_day_count()) = 0;
    for (int k = 0; k < lay_day_ids(); k++)
      lay_day_set(fake_block + FAKE_CAL + d * lay_day_size(), k, 0xffff);
  }
  round_exists = 0;
  native_created = 0;
  *(uint16_t*)(fake_block + TODAY_OFF) = 80;
  const uint32_t two_words[] = {1, 56, 68, EDITION, 4, 11, 12, 13, 14, 2, 1, 4, 2, 3, 1, 5, 6};
  dk_round_plan two_dates[] = {
    {.day = EDITION * 365 + 95, .kind = OPENING,
     .second_day = EDITION * 365 + 102,
     .rules = DK_RULE_EXPLICIT | DK_RULE_EXTRA_TIME | DK_RULE_PENALTIES},
    {.day = EDITION * 365 + 110, .kind = FINAL_KIND,
     .rules = DK_RULE_EXPLICIT | DK_RULE_EXTRA_TIME | DK_RULE_PENALTIES}
  };
  domestic_knockout two_graph = {0};
  dk_runner two_run = {0};
  assert(domestic_knockout_init(&two_graph, two_words, sizeof two_words / sizeof *two_words));
  assert(dk_runner_init(&two_run, &two_graph, two_dates, 2));
  int two_status = DK_CHANGED;
  for (unsigned attempt = 0; attempt < 6 && two_status == DK_CHANGED; attempt++)
    two_status = dk_step(&two_run, &DOMESTIC_NATIVE_IO, 1);
  assert(two_status == DK_WAIT && native_created == 4 && two_run.completed == 0);
  for (unsigned t = 0; t < 2; t++) {
    uint32_t* slot = ko_slot(fake_round, (int)t);
    unsigned char* first_leg = ko_match(((uint16_t*)(slot + 2))[0], 68);
    unsigned char* second_leg = ko_match(((uint16_t*)(slot + 2))[1], 68);
    assert(first_leg && second_leg && first_leg != second_leg);
    first_leg[7] |= 0x40; first_leg[0x1c] = 1;
    second_leg[7] |= 0x40;
  }
  *(uint16_t*)(fake_block + TODAY_OFF) = 102;
  int two_recover = dk_recover(&two_run, &DOMESTIC_NATIVE_IO);
  assert(two_recover == DK_WAIT && two_run.completed == 1);
  assert(two_run.cup.winners[0] == 11 && two_run.cup.winners[1] == 12);
  assert(native_created == 4);

  const uint32_t words[] = {1, 56, 68, EDITION, 370, 1, 2, 1, 2, 11, 14, 1, 1, 2};
  const uint32_t day_number = EDITION * 365 + 95;
  dg_stage groups = {0};
  assert(domestic_group_init(&groups, words, sizeof words / sizeof *words, &day_number, 1));
  *(uint16_t*)fake_group_master = 370;
  *(uint16_t*)fake_group = 1394;
  *(uint32_t*)(fake_group_master + 0x80) = *(uint32_t*)(fake_group + 0x80) = 56;
  dg_result evidence[1];
  unsigned received = 0;
  *(uint32_t*)orphan = (width == 4 ? 65536 : 0) + 3;
  *(uint16_t*)(orphan + 4) = 1394;
  *(uint16_t*)(orphan + 8) = EDITION;
  orphan[10] = 4; orphan[11] = 6;
  *(uint32_t*)(orphan + 0x14) = 11u << 14;
  *(uint32_t*)(orphan + 0x18) = 14u << 14;
  orphan[7] = 0x40;
  orphan[0x1f] = 1;
  assert(domestic_group_read(&groups, evidence, &received) && received == 1);
  uint32_t qualifiers[2];
  assert(dg_qualify(&groups, evidence, received, day_number, qualifiers) == DK_FINISHED);
  assert(qualifiers[0] == 14 && qualifiers[1] == 11);
  *(uint16_t*)(orphan + 8) = EDITION - 1;
  assert(domestic_group_read(&groups, evidence, &received));
  assert(dg_qualify(&groups, evidence, received, day_number, qualifiers) == DK_ERROR);
  *(uint16_t*)(orphan + 4) = 370;
  assert(!domestic_group_read(&groups, evidence, &received));
  assert(VirtualFree((void*)(uintptr_t)g_base, 0, MEM_RELEASE));
  g_base = 0;
  printf("Scratch native creator, calendar and group/knockout results passed with %u-byte match IDs\n", width);
}

static void test_capacity(void)
{
  fixture_db db = {.cups = {{.cid = 56, .reg = 68}, {.cid = 301, .reg = 510}}};
  const dk_runtime io = {mock_read, mock_create, &db};
  dk_runner runs[2] = {0};
  uint8_t played[2][DK_MAX_CLUBS] = {{0}};
  uint64_t kinds = domestic_native_kinds();
  for (unsigned i = 0; i < 2; i++) {
    uint32_t words[5 + 2 * DK_MAX_CLUBS + DK_MAX_ROUNDS + 2 * (DK_MAX_CLUBS - 1)];
    unsigned len;
    assert(scanf("%u", &len) == 1 && len >= 5 && len <= sizeof words / sizeof *words);
    for (unsigned j = 0; j < len; j++) assert(scanf("%u", &words[j]) == 1);
    unsigned count = words[4], first_ref = 6 + 2 * count;
    assert(len > first_ref + 1 && (words[0] == 2 || words[0] == 3));
    domestic_knockout graph = {0};
    unsigned saved = words[first_ref];
    words[4 + count + saved] = 2; /* a late entrant in the opening tie */
    assert(!domestic_knockout_init(&graph, words, len));
    words[4 + count + saved] = 1;
    words[first_ref] = count + 1; /* winner from the same round */
    assert(!domestic_knockout_init(&graph, words, len));
    words[first_ref] = words[first_ref + 1];
    assert(!domestic_knockout_init(&graph, words, len));
    words[first_ref] = saved;
    unsigned first_entry = words[5 + count];
    words[5 + count] = DK_MAX_ROUNDS + 1;
    assert(!domestic_knockout_init(&graph, words, len));
    words[5 + count] = first_entry;
    assert(!domestic_knockout_init(&graph, words, len - 1));
    words[4] = DK_MAX_CLUBS + 1;
    assert(!domestic_knockout_init(&graph, words, len));
    words[4] = count;
    assert(domestic_knockout_init(&graph, words, len));
    fixture_cup* cup = &db.cups[i];
    assert(graph.cid == cup->cid && graph.reg == cup->reg && graph.rounds > 1);
    uint32_t days[DK_MAX_ROUNDS];
    for (unsigned r = 0; r < graph.rounds; r++) {
      cup->ties[r] = (uint8_t)dk_ties(&graph, r);
      days[r] = EDITION * 365 + 95 + 7 * r;
    }
    assert(!dk_plan_rounds(&graph, days, kinds & ~(UINT64_C(1) << FINAL_KIND), cup->plan));
    assert(!dk_plan_rounds(&graph, days, UINT64_C(1) << FINAL_KIND, cup->plan));
    assert(dk_plan_rounds(&graph, days, kinds & ~(UINT64_C(1) << OPENING), cup->plan));
    assert(cup->plan[0].kind == 0x21);
    assert(dk_plan_rounds(&graph, days, kinds, cup->plan) && cup->plan[0].kind == OPENING);
    unsigned saved_kind = cup->plan[1].kind;
    cup->plan[1].kind = cup->plan[0].kind;
    assert(!dk_runner_init(&runs[i], &graph, cup->plan, graph.rounds));
    cup->plan[1].kind = (uint8_t)saved_kind;
    if (cup->ties[0] > DK_MAX_ROUND_TIES) {
      unsigned extra = cup->plan[0].extra[0];
      cup->plan[0].extra[0] = 0;
      assert(!dk_runner_init(&runs[i], &graph, cup->plan, graph.rounds));
      cup->plan[0].extra[0] = cup->plan[0].kind;
      assert(!dk_runner_init(&runs[i], &graph, cup->plan, graph.rounds));
      cup->plan[0].extra[0] = (uint8_t)extra;
    }
    if (cup->ties[0] == 36) {
      assert(cup->plan[0].extra[0] == 0x21 && cup->plan[0].extra[1] == 0x22 && !cup->plan[0].extra[2]);
      assert(dk_chunk_ties(cup->ties[0] - 2 * DK_MAX_ROUND_TIES) == 4);
    }
    assert(dk_runner_init(&runs[i], &graph, cup->plan, graph.rounds));
  }
  for (unsigned r = 0; r < DK_MAX_ROUNDS; r++) {
    for (unsigned i = 0; i < 2; i++) {
      dk_runner* run = &runs[i];
      if (r >= run->cup.rounds) continue;
      fixture_cup* cup = &db.cups[i];
      unsigned n = cup->ties[r], before = cup->creations;
      assert(run->completed == r);
      for (unsigned t = 0; t < n; t++) {
        if (i == 0 && ((r == 0 && t == DK_MAX_ROUND_TIES) || (r == 1 && t == 0))) {
          cup->lose_write = 1;
          assert(dk_step(run, &io, 1) == DK_ERROR);
          assert(dk_recover(run, &io) == DK_WAIT && run->completed == r);
          before++;
        }
        assert(dk_step(run, &io, 1) == DK_CHANGED && cup->creations == before + t + 1);
        dk_fixture* match = &cup->fixtures[r][t];
        assert(match->status == DK_PENDING && match->home != match->away);
        assert(match->home && match->home <= run->cup.count && match->away && match->away <= run->cup.count);
        assert(run->cup.entry[match->home - 1] <= r + 1 && run->cup.entry[match->away - 1] <= r + 1);
        played[i][match->home - 1] = played[i][match->away - 1] = 1;
        if (t + 1 < n) finish(match);
        if (!t || t + 1 == DK_MAX_ROUND_TIES)
          assert(dk_recover(run, &io) == DK_WAIT && run->completed == r);
      }
      if (n > DK_MAX_ROUND_TIES) {
        dk_fixture* second = &cup->fixtures[r][DK_MAX_ROUND_TIES];
        unsigned match = second->match;
        second->match = cup->fixtures[r][0].match;
        assert(dk_recover(run, &io) == DK_ERROR && run->completed == r);
        second->match = match;
      }
      assert(dk_step(run, &io, 1) == DK_WAIT && cup->creations == before + n);
      if (r + 1 < run->cup.rounds) {
        uint32_t pair[2];
        assert(dk_pair(&run->cup, run->cup.cid, run->cup.reg, EDITION, run->cup.end[r + 1], pair) == 0);
        assert(cup->fixtures[r + 1][0].status == DK_ABSENT);
      }
      finish(&cup->fixtures[r][n - 1]);
      assert(dk_recover(run, &io) == (r + 1 < run->cup.rounds ? DK_WAIT : DK_FINISHED));
      assert(run->completed == r + 1 && cup->creations == before + n);
    }
  }
  for (unsigned i = 0; i < 2; i++) {
    dk_runner* run = &runs[i];
    fixture_cup* cup = &db.cups[i];
    for (unsigned j = 0; j < run->cup.count; j++) assert(played[i][j]);
    assert(dk_champion(&run->cup) && dk_step(run, &io, 1) == DK_FINISHED);
    unsigned attempts = run->cup.count - 1 + (i == 0) + (i == 0 && cup->ties[0] > DK_MAX_ROUND_TIES);
    assert(cup->creations == attempts);
    printf("%u clubs: %u opening ties, %u rounds, %u confirmed fixtures\n",
           run->cup.count, cup->ties[0], run->cup.rounds, run->cup.count - 1);

    domestic_knockout graph = run->cup;
    graph.edition++;
    for (unsigned r = 0; r < graph.rounds; r++) cup->plan[r].day += 365;
    dk_runner next = {0};
    assert(dk_runner_init(&next, &graph, cup->plan, graph.rounds));
    unsigned last_opening = cup->ties[0] - 1;
    dk_fixture stale = cup->fixtures[0][last_opening];
    dk_fixture future = cup->fixtures[1][DK_MAX_ROUND_TIES];
    memset(cup->fixtures, 0, sizeof cup->fixtures);
    cup->fixtures[0][last_opening] = stale;
    assert(dk_recover(&next, &io) == DK_ERROR && !next.completed && cup->creations == attempts);
    cup->fixtures[0][last_opening] = (dk_fixture){0};
    if (cup->ties[1] > DK_MAX_ROUND_TIES) {
      future.day += 365;
      cup->fixtures[1][DK_MAX_ROUND_TIES] = future;
      assert(dk_recover(&next, &io) == DK_ERROR && !next.completed);
      cup->fixtures[1][DK_MAX_ROUND_TIES] = (dk_fixture){0};
    }
    assert(dk_recover(&next, &io) == DK_WAIT && !next.completed);
    assert(dk_step(&next, &io, 1) == DK_CHANGED && cup->creations == attempts + 1);
  }
  puts("Independent knockout runners, kind collisions, interrupted recovery and rollover passed");
}

int main(int argc, char** argv)
{
  const uint16_t owners[] = {1, 2, 56, 68, 1, 301, 510, 0};
  assert(fl26_swiss_domestic_owners(owners, sizeof owners / sizeof owners[0]) == 2);
  if (argc > 1 && !strcmp(argv[1], "capacity")) {
    test_capacity();
    return 0;
  }
  fixture_db db = {.cups = {{.cid = 56, .reg = 68, .plan = {{.kind = OPENING}, {.kind = FINAL_KIND}}, .ties = {2, 1}},
                            {.cid = 301, .reg = 510, .plan = {{.kind = OPENING}, {.kind = FINAL_KIND}}, .ties = {2, 1}}}};
  const dk_runtime io = {mock_read, mock_create, &db};
  fixture_cup *a = &db.cups[0], *b = &db.cups[1];
  dk_runner one = fresh(56, 68, EDITION), two = fresh(301, 510, EDITION);
  assert(dk_step(&one, &DOMESTIC_NATIVE_IO, 1) == DK_ERROR); /* dormant engine backend */
  assert(dk_step(&one, &io, 1) == DK_CHANGED && a->creations == 1);
  assert(dk_step(&two, &io, 1) == DK_CHANGED && b->creations == 1);
  assert(!one.completed && !two.completed);

  /* Restart after a partial create. Re-read the existing tie and create only the missing one. */
  assert(dk_recover(&one, &io) == DK_WAIT && a->creations == 1);
  assert(dk_step(&one, &io, 1) == DK_CHANGED && a->creations == 2);
  assert(dk_step(&one, &io, 1) == DK_WAIT && a->creations == 2);
  assert(b->fixtures[0][1].status == DK_ABSENT);
  finish(&a->fixtures[0][0]);
  a->fixtures[0][1].winner = 99;  /* pending cannot carry a winner */
  assert(dk_step(&one, &io, 1) == DK_ERROR && !one.cup.winners[0]);
  a->fixtures[0][1].winner = 0;
  assert(dk_step(&one, &io, 1) == DK_WAIT && !one.completed && one.cup.winners[0] == 11);
  dk_fixture saved = a->fixtures[0][0];
  a->fixtures[0][0].winner = 14; /* another legitimate participant, but conflicts with accepted result */
  assert(dk_step(&one, &io, 1) == DK_ERROR && one.cup.winners[0] == 11);
  a->fixtures[0][0] = (dk_fixture){0};
  assert(dk_step(&one, &io, 1) == DK_ERROR && a->creations == 2);
  a->fixtures[0][0] = saved;
  finish(&a->fixtures[0][1]);
  assert(dk_recover(&one, &io) == DK_WAIT && one.completed == 1 && a->creations == 2);

  /* A failed write can retry only after proven absence. An orphan blocks further writes. */
  a->lose_write = 1;
  assert(dk_step(&one, &io, 1) == DK_ERROR && a->creations == 3);
  a->orphan = 1;
  assert(dk_step(&one, &io, 1) == DK_ERROR && a->creations == 3);
  a->orphan = 0;
  assert(dk_step(&one, &io, 1) == DK_CHANGED && a->creations == 4);
  assert(dk_step(&one, &io, 1) == DK_WAIT && a->creations == 4);
  finish(&a->fixtures[1][0]);
  a->fixtures[1][0].winner = 99;
  assert(dk_step(&one, &io, 1) == DK_ERROR && !dk_champion(&one.cup));
  a->fixtures[1][0].winner = a->fixtures[1][0].home;
  assert(dk_step(&one, &io, 1) == DK_FINISHED && dk_champion(&one.cup) == 11);
  assert(dk_step(&one, &io, 1) == DK_FINISHED && a->creations == 4);
  assert(dk_recover(&one, &io) == DK_FINISHED && one.completed == 2 && dk_champion(&one.cup) == 11);
  assert(!two.completed && !dk_champion(&two.cup) && b->creations == 1);

  /* Recovery rejects a later round without its feeders and a conflicting match ID. */
  b->fixtures[1][0] = a->fixtures[1][0];
  assert(dk_recover(&two, &io) == DK_ERROR && !two.completed);
  b->fixtures[1][0] = (dk_fixture){0};
  assert(dk_step(&two, &io, 1) == DK_CHANGED);
  uint32_t mid = b->fixtures[0][1].match;
  b->fixtures[0][1].match = b->fixtures[0][0].match;
  assert(dk_step(&two, &io, 1) == DK_ERROR);
  b->fixtures[0][1].match = mid;
  finish(&b->fixtures[0][0]);
  finish(&b->fixtures[0][1]);
  assert(dk_step(&two, &io, 1) == DK_CHANGED && two.completed == 1);
  assert(dk_step(&two, &io, 1) == DK_CHANGED);
  finish(&b->fixtures[1][0]);
  assert(dk_step(&two, &io, 1) == DK_FINISHED && dk_champion(&two.cup) == 11);

  /* A new edition has a new runner. Old records are conflicts until the caller confirms teardown. */
  dk_runner next = fresh(56, 68, EDITION + 1);
  assert(dk_recover(&next, &io) == DK_ERROR && !next.completed && a->creations == 4);
  memset(a->fixtures, 0, sizeof a->fixtures);
  assert(dk_recover(&next, &io) == DK_WAIT && !next.completed);
  assert(dk_step(&next, &io, 1) == DK_CHANGED && a->creations == 5);
  assert(a->fixtures[0][0].day == (EDITION + 1) * 365 + 95 && dk_champion(&one.cup) == 11);
  test_native_adapter(argc > 1 && !strcmp(argv[1], "wide") ? 4 : 2);
  puts("Domestic runner: partial fixtures, interruption, recovery, finals, isolation and rollover passed");
  return 0;
}
