/* Isolated FL27 131/255 experiment. No runtime owner, stock suppression or
   production activation. A failed batch is terminal; reload a clean save. */
enum { POC_CID = 131, POC_REG = 255, POC_USER = 71581 };
static const uint8_t POC_KINDS[] = {0x33, 0x34, 0x35};
static const unsigned POC_TIES[] = {4, 2, 1};
static int poc_date_fault;

static int poc_season(int date)
{
  return date < 0 ? -1 : date / 365 - (date % 365 < 182);
}

static int poc_knockout_profile(void)
{
  static int profile;
  if (!profile) profile = domestic_poc_profile() ? 1 : -1;
  return profile > 0;
}

#ifdef DOMESTIC_POC_CI
static int poc_ci_hits(uint16_t** vec)
{
  if (!vec) return -1;
  uintptr_t begin = (uintptr_t)vec[0], end = (uintptr_t)vec[1], capacity = (uintptr_t)vec[2];
  if (begin > end || end > capacity || (!begin && capacity)
      || ((begin | end | capacity) & 1) || (capacity - begin) / 2 > 65536) return -1;
  int hits = 0;
  for (const uint16_t* entry = vec[0]; entry != vec[1]; ++entry) hits += *entry == POC_REG;
  return hits;
}

static void poc_ci_phase(uint16_t reg, const unsigned char* row, uintptr_t ra, int hidden)
{
  if (reg != POC_REG || *(const uint32_t*)(row + 0x80) != POC_CID || !poc_knockout_profile()) return;
  static unsigned logged;
  if (logged++ >= 12) return;
  logf("DOMESTIC_POC_CI: phase reg %u cid %u region %u phase %#x caller %#llx hidden %d",
       reg, POC_CID, row[0x2fe], *(const uint32_t*)(row + 0x308) & 0x1f800000u,
       (unsigned long long)(ra - g_base), hidden);
}

static void poc_ci_category(void* cat, uint16_t** vec, int before, uintptr_t ra)
{
  unsigned region = *(const uint32_t*)cat;
  if (!poc_knockout_profile() || g_domestic_declared || g_kc.on) return;
  unsigned char* master = find_rec(POC_REG);
  unsigned char* league = find_rec(11);
  if (!master || !league || *(uint16_t*)master != POC_REG || *(uint32_t*)(master + 0x80) != POC_CID
      || *(uint32_t*)(master + 0x84) != 3 || *(uint16_t*)(master + 0x76) != 0xffff
      || *(uint32_t*)(league + 0x80) != 130 || master[0x2fe] != 26 || league[0x2fe] != 29)
    return;
  int filtered = poc_ci_hits(vec);
  uint32_t phase = *(uint32_t*)(master + 0x308) & 0x1f800000u;
  int tie, pre = lpre_of(POC_REG, &tie);
  if (region == league[0x2fe] && before == 0 && filtered == 0 && (master[0x305] & 1)
      && phase != 0x11000000u && ci_helper_lpre(POC_CID, ci_live_comp) < 0
      && (pre < 0 || tie < 0) && (!g_lc_enabled || !lc_hide_category_reg(&g_lc, POC_REG))) {
    static const unsigned char region_read[] = {0x0f,0xb6,0x81,0xfe,0x02,0,0,0x0f,0x1f,0x44,0,0};
    static const unsigned char push[] = {0x48,0x89,0x5c,0x24,0x08,0x57,0x48,0x83,0xec,0x20};
    if (memcmp((const void*)(g_base + 0x14ce2d4), region_read, sizeof region_read)
        || memcmp((const void*)(g_base + PUSH16_RVA), push, sizeof push)) {
      logf("DOMESTIC_POC_CI: category correction withheld, installed region or vector signature differs");
      return;
    }
    /* The caller owns this vector. Append one regulation through the native
       vector API to present the cup under the entrants' league category. */
    unsigned previous = vec[0] ? (unsigned)(vec[1] - vec[0]) : 0;
    uint64_t prefix = domestic_poc_hash_range((const unsigned char*)vec[0], previous, 2, 0, 0);
    uint16_t id = POC_REG;
    ((push16_fn)(uintptr_t)(g_base + PUSH16_RVA))(vec, &id);
    if (poc_ci_hits(vec) != 1 || (unsigned)(vec[1] - vec[0]) != previous + 1
        || domestic_poc_hash_range((const unsigned char*)vec[0], previous, 2, 0, 0) != prefix)
      logf("DOMESTIC_POC_CI: category append failed");
  }
  static unsigned logged;
  if (logged++ < 16)
    logf("DOMESTIC_POC_CI: category %u reg %u cid %u native-region %u legacy-region %u phase %#x "
         "before %d filtered %d returned %d caller %#llx",
         region, POC_REG, POC_CID, master[0x2fe], (*(uint32_t*)(master + 0x30c) >> 7) & 0x3fu,
         phase, before, filtered, poc_ci_hits(vec), (unsigned long long)(ra - g_base));
}
#endif

/* The date hook reads the actual match dates, including after a load.
   The engine allocates and frees the caller's vector, as in kc_dates. */
static int poc_knockout_dates(uint64_t reg, vec_t* vec, uint64_t* result)
{
  if ((uint16_t)reg != POC_REG || !g_tramp_date || g_domestic_declared || g_kc.on
      || !poc_knockout_profile()) return 0;
  unsigned char* master = get_rec(POC_REG);
  if (!master || *(uint32_t*)(master + 0x80) != POC_CID || *(uint32_t*)(master + 0x84) != 3
      || *(uint16_t*)(master + 0x76) != 0xffff) return 0;
  int year = game_date() / 365;
  if (year < 2026 || year > 2027 || *(uint16_t*)(master + 0x2fc) != 2026) return 0;

  date_t records[sizeof POC_KINDS] = {0};
  unsigned count = 0;
  for (unsigned r = 0; r < sizeof POC_KINDS; ++r) {
    unsigned kind = POC_KINDS[r], n = POC_TIES[r];
    unsigned char* round = ko_round(POC_REG, kind);
    if (!round || ko_slots(round) != (int)n) break; /* before or within a batch */
    int day = -1;
    for (unsigned i = 0; i < n; ++i) {
      const uint32_t* slot = domestic_native_slot(round, POC_REG, kind, i, n);
      unsigned char* match = slot ? ko_match(*(const uint16_t*)(slot + 2), POC_REG) : 0;
      int date = match ? ko_mdate(match) : -1;
      if (!match || match[6] != kind || (match[7] & 0x30) != 0x20
          || date / 365 != year || (day >= 0 && day != date % 365)) {
        day = -1;
        break;
      }
      day = date % 365;
    }
    if (day < 0) break; /* the last tie may not be dated yet */
    if (count && (unsigned)day <= records[count - 1].day) break;
    records[count++] = (date_t){(unsigned)day, kind, 2};
  }
  if (!count) return 0;

  *result = ((date_fn)(uintptr_t)g_tramp_date)((reg & ~(uint64_t)0xffff) | 17, vec);
  uintptr_t b = (uintptr_t)vec->b, e = (uintptr_t)vec->e, c = (uintptr_t)vec->c;
  int valid = b && !(b % _Alignof(date_t)) && b <= e && e <= c
      && !((e - b) % sizeof(date_t)) && !((c - b) % sizeof(date_t));
  if (!valid || (e - b) / sizeof(date_t) < count) {
    if (valid) vec->e = vec->b; /* retain the engine's storage for its destructor */
    poc_date_fault = 1;
    logf("DOMESTIC_POC_KO: date vector rejected for regulation %u (%u requested)", POC_REG, count);
    return 1;
  }
  memcpy(vec->b, records, count * sizeof *records);
  vec->e = vec->b + count * sizeof *records;
  static int last_timeline = -1;
  static unsigned last_count, calls;
  if (last_timeline != g_timeline || last_count != count) {
    last_timeline = g_timeline;
    last_count = count;
    calls = 0;
  }
  if (++calls <= 2) {
    logf("DOMESTIC_POC_KO: dates reg %u year %d query %u used %u borrowed %u capacity %u tail %u/%u/%u",
         POC_REG, year, calls, count, (unsigned)((e - b) / sizeof(date_t)),
         (unsigned)((c - b) / sizeof(date_t)), records[count - 1].day,
         records[count - 1].round, records[count - 1].kind);
  }
  return 1;
}

typedef struct {
  unsigned char* block;
  unsigned char* master;
  const unsigned char* matches;
  const unsigned char* rounds;
  const unsigned char* calendar;
  uint32_t match_cap;
} poc_native;

static int poc_knockout_tables(poc_native* p)
{
  unsigned char* own = ((owner_fn)(uintptr_t)(g_base + OWNER_RVA))();
  if (!own || !(p->block = *(unsigned char**)(own + 0x48))) return 0;
  p->master = get_rec(POC_REG);
  p->matches = car_matches(&p->match_cap);
  const unsigned char* bound = (const unsigned char*)(g_base + 0x1579e2e);
  const unsigned char* base = (const unsigned char*)(g_base + 0x1579e38);
  if (!p->master || *(uint16_t*)p->master != POC_REG
      || *(uint32_t*)(p->master + 0x80) != POC_CID || *(uint32_t*)(p->master + 0x84) != 3
      || *(uint16_t*)(p->master + 0x76) != 0xffff || !p->matches || p->match_cap <= 65536
      || lay_today() <= lay_calendar() || (lay_today() - lay_calendar()) % 365
      || lay_day_ids() < 4 || lay_day_size() > 40000
      || memcmp(bound, "\x81\xfb", 2) || memcmp(base, "\x48\x8d\xbe", 3)
      || *(const uint32_t*)(bound + 2) != RT_N || *(const uint32_t*)(base + 3) != RT_OFF
      || !RT_N || RT_N > 65536) return 0;
  p->rounds = p->block + RT_OFF;
  p->calendar = p->block + lay_calendar();
  return 1;
}

static unsigned poc_calendar_hits(const poc_native* p, uint32_t id)
{
  unsigned hits = 0;
  for (unsigned day = 0; day < 365; ++day)
    for (int i = 0; i < lay_day_ids(); ++i)
      hits += lay_day_id(p->calendar + (size_t)day * lay_day_size(), i) == id;
  return hits;
}

static int poc_retire_rounds(const poc_native* p, const unsigned indices[3],
                             const dk_fixture old[7], unsigned champion)
{
  unsigned days[3] = {old[0].day % 365, old[4].day % 365, old[6].day % 365};
  for (unsigned r = 0; r < 3; ++r) {
    const unsigned char* day = p->calendar + (size_t)days[r] * lay_day_size();
    unsigned size = *(const uint16_t*)(day + lay_day_count());
    if (size > (unsigned)lay_day_ids()) return 0;
    for (int i = 0; i < lay_day_ids(); ++i)
      if ((lay_day_id(day, i) == 0xffff) != (i >= (int)size)) return 0;
    unsigned first = r == 0 ? 0 : r == 1 ? 4 : 6;
    for (unsigned i = first; i < first + POC_TIES[r]; ++i) {
      unsigned j = 0;
      for (; j < size && lay_day_id(day, j) != old[i].match; ++j) {}
      if (j == size || poc_calendar_hits(p, old[i].match) != 1) return 0;
    }
  }
  uint64_t match_hash = domestic_poc_hash_range(p->matches, p->match_cap, MATCH_STRIDE, 0, 0);
  for (unsigned r = 0; r < 3; ++r) {
    unsigned char* day = (unsigned char*)p->calendar + (size_t)days[r] * lay_day_size();
    uint16_t* size = (uint16_t*)(day + lay_day_count());
    unsigned first = r == 0 ? 0 : r == 1 ? 4 : 6;
    unsigned out = 0, count = *size;
    for (unsigned i = 0; i < count; ++i) {
      uint32_t id = lay_day_id(day, i);
      unsigned j = first;
      while (j < first + POC_TIES[r] && old[j].match != id) ++j;
      if (j == first + POC_TIES[r]) lay_day_set(day, out++, id);
    }
    *size = (uint16_t)out;
    for (; out < count; ++out) lay_day_set(day, out, 0xffff);
    unsigned char* row = (unsigned char*)p->rounds + (size_t)indices[r] * RT_REC;
    for (unsigned i = 0; i < POC_TIES[r]; ++i) memset(ko_slot(row, i), 0xff, 32);
    *(uint32_t*)(row + 0x204) &= ~0x3ffffffu;
  }
  for (unsigned i = 0; i < 7; ++i) if (poc_calendar_hits(p, old[i].match)) return 0;
  if (domestic_poc_hash_range(p->matches, p->match_cap, MATCH_STRIDE, 0, 0) != match_hash) return 0;
  logf("DOMESTIC_POC_KO: retired edition 2026, three round counts and seven full-ID calendar links cleared; "
       "historical matches unchanged, champion %u", champion);
  return 1;
}

static const char* poc_knockout_make(const poc_native* p, int now, unsigned r,
                                    unsigned n, uint32_t pairs[4][2])
{
  const unsigned kind = POC_KINDS[r];
  uint32_t user = *(uint32_t*)(p->block + USER_CLUB_OFF);
  uint32_t* owner = (uint32_t*)(p->block + SCHED_OWNER_OFF);
  uint32_t clubs[8], published[8];
  if (user >> 14 != POC_USER || !real_club(user) || *owner != user) return "user schedule owner";
  for (unsigned i = 0; i < n; ++i)
    for (unsigned side = 0; side < 2; ++side) {
      uint32_t h = club_of_id(pairs[i][side]);
      if (h >> 14 != pairs[i][side] || !real_club(h)) return "canonical round entrant";
      clubs[2 * i + side] = h;
    }
  int date = domestic_poc_free_day(p->calendar, p->matches, p->match_cap, now, clubs, 2 * n);
  if (date < 0) return "conflict-free round date";
  unsigned day = (unsigned)(date % 365);
  const unsigned char* calendar_day = p->calendar + (size_t)day * lay_day_size();
  unsigned first = 65536, end = p->match_cap < 131071 ? p->match_cap : 131071;
  while (first < end && (uint16_t)kc_mid(p->matches + (size_t)first * MATCH_STRIDE) != 0xffff) ++first;
  if (first + n > end) return "round match capacity";
  for (unsigned i = first; i < first + n; ++i)
    if ((uint16_t)kc_mid(p->matches + (size_t)i * MATCH_STRIDE) != 0xffff
        || (uint16_t)kc_mid(p->matches + (size_t)(i & 0xffff) * MATCH_STRIDE) != 0xffff)
      return "match allocation range or twin";
  unsigned round_index = 0;
  unsigned char* retained = ko_round(POC_REG, kind);
  if (retained) {
    uintptr_t offset = (uintptr_t)retained - (uintptr_t)p->rounds;
    if (offset % RT_REC || offset / RT_REC >= RT_N || ko_slots(retained))
      return "retained round allocation";
    round_index = (unsigned)(offset / RT_REC);
  } else {
    for (; round_index < RT_N; ++round_index) {
      const unsigned char* row = p->rounds + (size_t)round_index * RT_REC;
      if (*(const uint16_t*)row == 0xffff && (*(const uint32_t*)(row + 0x204) >> 26) == 0x37) break;
    }
  }
  if (round_index == RT_N) return "round allocation capacity";

  uint64_t m_hash = domestic_poc_hash_range(p->matches, p->match_cap, MATCH_STRIDE, first, n);
  uint64_t r_hash = domestic_poc_hash_range(p->rounds, RT_N, RT_REC, round_index, 1);
  uint64_t c_hash = domestic_poc_hash_range(p->calendar, 365, lay_day_size(), day, 1);
  if (!r && now / 365 == 2026) {
    if (!domestic_empty_master(p->master, POC_REG, POC_CID) || !start_stage(0, POC_REG)
        || get_rec(POC_REG) != p->master || *(uint16_t*)(p->master + 0x2fc) != now / 365
        || rec_count(p->master) || (p->master[0x305] & 1) || ccup_matches(POC_REG))
      return "started empty master";
  }
  logf("DOMESTIC_POC_KO: batch begin round %u day %u count %u match %u round-slot %u active %u",
       r + 1, day, n, first, round_index, p->master[0x305] & 1u);
  u32vec vec = {clubs, clubs + 2 * n, clubs + 2 * n};
  unsigned char schedule_ctx[256] = {0};
  for (unsigned i = 0; i < n; ++i) {
    if (!((kc_create_fn)(uintptr_t)(g_base + CREATE_RVA))(0, &vec, POC_REG, kind, 2, i))
      return "native maker refused";
    unsigned char* round = ko_round(POC_REG, kind);
    uint32_t* slot = (uint32_t*)domestic_native_slot(round, POC_REG, kind, i, n);
    unsigned char* match = slot ? ko_match(*(const uint16_t*)(slot + 2), POC_REG) : 0;
    if (round != p->rounds + (size_t)round_index * RT_REC || ko_slots(round) != (int)(i + 1)
        || !match || match != p->matches + (size_t)(first + i) * MATCH_STRIDE
        || kc_mid(match) != first + i || match[6] != kind || (match[7] & 0x70) != 0x20
        || poc_calendar_hits(p, first + i)) return "partial or unexpected maker allocation";
    slot[0] = *(uint32_t*)(match + 0x14) = clubs[2 * i];
    slot[1] = *(uint32_t*)(match + 0x18) = clubs[2 * i + 1];
    ((kc_sched_fn)(uintptr_t)(g_base + KC_SCHED_RVA))(schedule_ctx, day, first + i);
    if (ko_mdate(match) != date || poc_calendar_hits(p, first + i) != 1
        || *(const uint16_t*)(calendar_day + lay_day_count()) != i + 1)
      return "partial or duplicate calendar publication";
  }

  /* kcup publishes the user first, then the other round clubs in order. */
  unsigned count = 0;
  for (unsigned i = 0; i < 2 * n; ++i) if (clubs[i] == user) published[count++] = user;
  for (unsigned i = 0; i < 2 * n; ++i) if (clubs[i] != user) published[count++] = clubs[i];
  u32vec field = {published, published + count, published + count};
  ((setclr_fn)(uintptr_t)g_tramp_setcl)(POC_REG, &field, 1);
  run_flush();
  if (get_rec(POC_REG) != p->master || rec_count(p->master) != count
      || memcmp(rec_clubs(p->master), published, count * sizeof *published))
    return "round club publication";
  sched_rebuild("Domestic PoC knockout round");
  dk_fixture rows[4];
  dk_round_key key = {POC_CID, POC_REG, (uint32_t)(now / 365), {.day = date, .kind = kind}, 0};
  if (!domestic_native_read_bound(key, n, rows, now / 365 == 2027 ? 2026 : 0)
      || domestic_poc_hash_range(p->matches, p->match_cap, MATCH_STRIDE, first, n) != m_hash
      || domestic_poc_hash_range(p->rounds, RT_N, RT_REC, round_index, 1) != r_hash
      || domestic_poc_hash_range(p->calendar, 365, lay_day_size(), day, 1) != c_hash
      || *(const uint16_t*)(calendar_day + lay_day_count()) != n)
    return "batch readback or unrelated state change";
  for (unsigned i = 0; i < n; ++i) {
    if (rows[i].status != DK_PENDING || rows[i].home != pairs[i][0] || rows[i].away != pairs[i][1]
        || poc_calendar_hits(p, rows[i].match) != 1) return "fixture identities after rebuild";
    logf("DOMESTIC_POC_KO: round %u tie %u match %u day %u %u v %u",
         r + 1, i, rows[i].match, day, rows[i].home, rows[i].away);
  }
  logf("DOMESTIC_POC_KO: round %u ready, %u clubs, master active %u, schedule owner %08x",
       r + 1, count, p->master[0x305] & 1u, *owner);
  return 0;
}

static const char* poc_knockout_tick(int now)
{
  static unsigned prior_complete, prior_champion;
  unsigned year = (unsigned)poc_season(now);
  uint32_t packet[] = {
    1, POC_CID, POC_REG, year, 8, 71581,71582,71583,71584,71585,71586,71588,71589,
    4, 1,8, 4,5, 2,7, 3,6, 2, 9,10, 11,12, 1, 13,14
  };
  poc_native native = {0};
  domestic_knockout cup = {0};
  if (!poc_knockout_tables(&native) || !dk_init(&cup, packet, sizeof packet / sizeof *packet))
    return "native layout or eight-club graph";
  unsigned counts[3] = {0}, indices[3];
  unsigned total = 0;
  int edition = 0;
  unsigned seen = 0;
  for (unsigned i = 0; i < RT_N; ++i) {
    unsigned char* row = (unsigned char*)native.rounds + (size_t)i * RT_REC;
    if (*(uint16_t*)row != POC_REG) continue;
    unsigned kind = *(uint32_t*)(row + 0x204) >> 26;
    unsigned r = 0;
    while (r < 3 && POC_KINDS[r] != kind) ++r;
    if (r == 3 || (seen & (1u << r))) return "duplicate or unknown native round";
    seen |= 1u << r;
    if (!ko_slots(row) && year == 2027) continue;
    if (ko_slots(row) != (int)dk_ties(&cup, r)) return "partial native round";
    const uint32_t* slot = domestic_native_slot(row, POC_REG, kind, 0, POC_TIES[r]);
    const unsigned char* match = slot ? ko_match(*(const uint16_t*)(slot + 2), POC_REG) : 0;
    int season = match ? poc_season(ko_mdate(match)) : -1;
    if ((season != 2026 && season != 2027) || (edition && season != edition))
      return "mixed or invalid edition round links";
    edition = season;
    counts[r] = (unsigned)ko_slots(row);
    indices[r] = i;
    total += counts[r];
  }
  if (year == 2027 && !edition && now % 365 < 213) return 0;
  int retiring = year == 2027 && edition == 2026;
  if (retiring && now % 365 < 213) return 0;
  unsigned historical = 0, current = 0;
  for (unsigned i = 0; i < native.match_cap; ++i) {
    const unsigned char* m = native.matches + (size_t)i * MATCH_STRIDE;
    uint32_t id = kc_mid(m);
    if ((uint16_t)id == 0xffff || *(const uint16_t*)(m + 4) != POC_REG) continue;
    int season = poc_season(ko_mdate(m));
    if (year == 2027 && season == 2026) {
      if (!(m[7] & 0x40) || id != i || id < 65536 || ++historical > 7
          || (!retiring && poc_calendar_hits(&native, id))) return "invalid historical match or stale calendar link";
    } else if (season == (int)year) ++current;
    else return "invalid match edition";
  }
  if (year == 2027 && historical != 7) return "historical match count";
  if ((retiring ? historical : current) != total || (retiring && current))
    return "orphan match or incomplete round";
  unsigned start = *(uint16_t*)(native.master + 0x2fc);
  if (year == 2027 && (start != 2026 || !(native.master[0x305] & 1))) return "retained master identity";
  if (year == 2026 && ((!edition && start != 0xffff) || (edition && start != 2026)))
    return "first-edition start identity";
  if (retiring) cup.edition = year = 2026;
  int last_date = 0;
  dk_fixture old[7];
  for (unsigned r = 0; r < 3; ++r) {
    unsigned n = dk_ties(&cup, r);
    uint32_t pairs[4][2];
    for (unsigned i = 0; i < n; ++i)
      if (dk_pair(&cup, POC_CID, POC_REG, year, cup.end[r] + i, pairs[i]) != 1)
        return "unresolved feeder";
    if (!counts[r]) {
      for (unsigned later = r + 1; later < 3; ++later)
        if (counts[later]) return "later round appeared before its feeder";
      if (retiring) return "incomplete historical bracket";
      if (now / 365 != (int)year || (r && now <= last_date)) return 0;
      return poc_knockout_make(&native, now, r, n, pairs);
    }
    unsigned char* round = (unsigned char*)native.rounds + (size_t)indices[r] * RT_REC;
    const uint32_t* slot = domestic_native_slot(round, POC_REG, POC_KINDS[r], 0, n);
    const unsigned char* match = slot ? ko_match(*(const uint16_t*)(slot + 2), POC_REG) : 0;
    int date = match ? ko_mdate(match) : -1;
    dk_fixture rows[4];
    dk_round_key key = {POC_CID, POC_REG, year, {.day = date, .kind = POC_KINDS[r]}, 0};
    if (poc_season(date) != (int)year || date <= last_date
        || !domestic_native_read_bound(key, n, rows, year == 2027 ? 2026 : 0))
      return "inconsistent saved fixture dates or links";
    last_date = date;
    unsigned played = 0;
    for (unsigned i = 0; i < n; ++i) {
      if (rows[i].status == DK_ABSENT || rows[i].home != pairs[i][0] || rows[i].away != pairs[i][1]
          || poc_calendar_hits(&native, rows[i].match) != 1) return "fixture recovery mismatch";
      if (rows[i].status == DK_PLAYED) {
        if (!dk_result(&cup, POC_CID, POC_REG, year, cup.end[r] + i, rows[i].winner))
          return "winner does not belong to its tie";
        ++played;
      }
      if (retiring) old[cup.end[r] + i] = rows[i];
    }
    if (played != n) {
      if (retiring) return "unplayed historical bracket";
      for (unsigned later = r + 1; later < 3; ++later)
        if (counts[later]) return "later round appeared before results";
      if (now > date + 1) return "scheduled round still pending after its day";
      if (prior_complete != r) {
        prior_complete = r;
        logf("DOMESTIC_POC_KO: recovered round %u day %d with %u/%u results", r + 1, date % 365, played, n);
      }
      return 0;
    }
  }
  unsigned champion = dk_champion(&cup);
  if (retiring) {
    if (!champion || !poc_retire_rounds(&native, indices, old, champion)) return "stale round or calendar retirement";
    return poc_knockout_tick(now);
  }
  if (champion && (prior_champion != champion || prior_complete != 3)) {
    prior_complete = 3;
    prior_champion = champion;
    logf("DOMESTIC_POC_KO: champion %u edition %u verified from all seven results", champion, year);
  }
  return champion ? 0 : "missing final winner";
}

static void domestic_poc_register(void)
{
  static int failed, last = -1, timeline = -1;
  if (failed || !g_tramp_daychk || g_domestic_declared || g_kc.on) return;
  int now = game_date();
  if (!poc_knockout_profile() || now < 2026 * 365 + 213 || now >= 2028 * 365 || !domestic_poc_source()
      || (last == now && timeline == g_timeline)) return;
  last = now;
  timeline = g_timeline;
  int knockout;
  const char* failure = "signature or stock cup conflict";
  if (domestic_poc_direct_signatures() && ccup_of(POC_REG, &knockout) < 0)
    failure = poc_date_fault ? "date vector capacity" : poc_knockout_tick(now);
  if (!failure && poc_date_fault) failure = "date vector capacity during rebuild";
  if (failure) {
    failed = 1;
    logf("DOMESTIC_POC_KO: STOP at %s; close without saving", failure);
  }
}
