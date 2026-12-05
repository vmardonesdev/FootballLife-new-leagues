/* Included only by the explicitly built Advanced lab registration module.
   One match, one callback, and no retry or rollback of a partial native write. */
static uint64_t domestic_poc_hash_range(const unsigned char* table, size_t rows,
                                        size_t stride, size_t excluded, size_t count)
{
  uint64_t hash = UINT64_C(14695981039346656037);
  for (size_t i = 0; i < rows; ++i) {
    if (i >= excluded && i - excluded < count) continue;
    const unsigned char* row = table + i * stride;
    for (size_t j = 0; j < stride; ++j)
      hash = (hash ^ row[j]) * UINT64_C(1099511628211);
  }
  return hash;
}

#ifndef DOMESTIC_POC_KNOCKOUT
static uint64_t domestic_poc_hash_except(const unsigned char* table, size_t rows,
                                         size_t stride, size_t excluded)
{
  return domestic_poc_hash_range(table, rows, stride, excluded, 1);
}
#endif

static int domestic_poc_direct_signatures(void)
{
  static const unsigned char create[] = {0x44,0x89,0x4c,0x24,0x20,0x53,0x57,0x41,0x56,0x41,0x57,0x48,0x83,0xec,0x48};
  static const unsigned char schedule[] = {0x48,0x89,0x4c,0x24,0x08,0x53,0x41,0x54,0x41,0x55,0x41,0x56,0x48,0x83,0xec,0x38};
  static const unsigned char start[] = {0x48,0x89,0x5c,0x24,0x18,0x56,0x48,0x83,0xec,0x20,0x0f,0xb7,0xf1};
  return g_tramp_setcl
      && !memcmp((const void*)(g_base + CREATE_RVA), create, sizeof create)
      && !memcmp((const void*)(g_base + KC_SCHED_RVA), schedule, sizeof schedule)
      && !memcmp((const void*)(g_base + START_RVA), start, sizeof start)
      && !memcmp((const void*)(g_base + SCHED_BUILD_RVA), SIG_SCHED_BUILD, sizeof SIG_SCHED_BUILD)
      && !memcmp((const void*)(g_base + 0x1350347), "\x44\x89\x24\x83", 4);
}

static int domestic_poc_free_day(const unsigned char* calendar, const unsigned char* matches,
                                  unsigned cap, int now, const uint32_t* clubs, unsigned count)
{
  for (int day = now + 7; day <= now + 35 && day / 365 == now / 365; ++day) {
    const unsigned char* entry = calendar + (size_t)(day % 365) * lay_day_size();
    if (*(const uint16_t*)(entry + lay_day_count())) continue;
    int empty = 1;
    for (int i = 0; i < lay_day_ids(); ++i)
      if (lay_day_id(entry, i) != 0xffff) { empty = 0; break; }
    if (!empty) continue;
    for (unsigned i = 0; i < cap; ++i) {
      const unsigned char* m = matches + (size_t)i * MATCH_STRIDE;
      if ((uint16_t)kc_mid(m) == 0xffff) continue;
      int scheduled = ko_mdate(m);
      if (scheduled < day - 2 || scheduled > day + 2) continue;
      uint32_t home = *(const uint32_t*)(m + 0x14), away = *(const uint32_t*)(m + 0x18);
      if (scheduled == day) { empty = 0; break; }
      for (unsigned c = 0; c < count; ++c)
        if (same_club(home, clubs[c]) || same_club(away, clubs[c])) { empty = 0; break; }
      if (!empty) break;
    }
    if (empty) return day;
  }
  return -1;
}

#ifndef DOMESTIC_POC_KNOCKOUT
static const char* domestic_poc_direct(int now)
{
  enum { cid = 131, reg = 255, kind = 0x2e };
  unsigned char* row = get_rec(reg);
  int knockout;
  if (!domestic_empty_master(row, reg, cid) || ccup_of(reg, &knockout) >= 0 || g_kc.on)
    return "master identity or ownership";
  if (!domestic_poc_direct_signatures() || !sched_first_day()) return "native signatures or first callback";

  unsigned char* own = ((owner_fn)(uintptr_t)(g_base + OWNER_RVA))();
  unsigned char* block = own ? *(unsigned char**)(own + 0x48) : 0;
  uint32_t match_cap;
  const unsigned char* matches = car_matches(&match_cap);
  if (!block || !matches || match_cap <= 65536 || lay_today() <= lay_calendar()
      || (lay_today() - lay_calendar()) % 365 || lay_day_ids() <= 0 || lay_day_size() > 40000)
    return "match or calendar layout";
  uint32_t clubs[] = { club_of_id(71582), club_of_id(71583) };
  uint32_t user = *(const uint32_t*)(block + USER_CLUB_OFF);
  uint32_t* schedule_owner = (uint32_t*)(block + SCHED_OWNER_OFF);
  if (user >> 14 != 71581 || !real_club(user) || *schedule_owner != user
      || clubs[0] >> 14 != 71582 || clubs[1] >> 14 != 71583
      || !real_club(clubs[0]) || !real_club(clubs[1])) return "canonical clubs or schedule owner";

  const unsigned char* round_bound = (const unsigned char*)(g_base + 0x1579e2e);
  const unsigned char* round_base = (const unsigned char*)(g_base + 0x1579e38);
  if (memcmp(round_bound, "\x81\xfb", 2) || memcmp(round_base, "\x48\x8d\xbe", 3)
      || *(const uint32_t*)(round_bound + 2) != RT_N || *(const uint32_t*)(round_base + 3) != RT_OFF
      || !RT_N || RT_N > 65536) return "round allocator layout";
  const unsigned char* rounds = block + RT_OFF;
  unsigned round_index = RT_N, match_index = match_cap;
  for (unsigned i = 0; i < RT_N; ++i) {
    const unsigned char* round = rounds + (size_t)i * RT_REC;
    if (*(const uint16_t*)round == reg) return "existing round";
    if (round_index == RT_N && *(const uint16_t*)round == 0xffff
        && (*(const uint32_t*)(round + 0x204) >> 26) == 0x37) round_index = i;
  }
  for (unsigned i = 0; i < match_cap; ++i) {
    const unsigned char* m = matches + (size_t)i * MATCH_STRIDE;
    if ((uint16_t)kc_mid(m) != 0xffff) {
      if (*(const uint16_t*)(m + 4) == reg) return "existing match";
    } else if (match_index == match_cap && i >= 65536 && i < 131071) match_index = i;
  }
  if (round_index == RT_N || match_index == match_cap
      || (uint16_t)kc_mid(matches + (size_t)(match_index & 0xffff) * MATCH_STRIDE) != 0xffff)
    return "allocator capacity or match ID collision";

  const unsigned char* calendar = block + lay_calendar();
  int date = domestic_poc_free_day(calendar, matches, match_cap, now, clubs, 2);
  if (date < 0) return "conflict-free date";
  int day = date % 365;
  const unsigned char* entry = calendar + (size_t)day * lay_day_size();
  uint64_t match_hash = domestic_poc_hash_except(matches, match_cap, MATCH_STRIDE, match_index);
  uint64_t round_hash = domestic_poc_hash_except(rounds, RT_N, RT_REC, round_index);
  uint64_t calendar_hash = domestic_poc_hash_except(calendar, 365, lay_day_size(), day);
  logf("DOMESTIC_POC_DIRECT: preflight day %d target %d clubs %08x %08x match-index %u round-index %u",
       now % 365, day, clubs[0], clubs[1], match_index, round_index);

  if (!start_stage(0, reg)) return "stage start";
  if (get_rec(reg) != row || *(const uint16_t*)(row + 0x2fc) != 2026 || (row[0x305] & 1)
      || rec_count(row) || ko_round(reg, kind) || ccup_matches(reg)) return "started empty inactive master";
  u32vec vec = { clubs, clubs + 2, clubs + 2 };
  int made = ((kc_create_fn)(uintptr_t)(g_base + CREATE_RVA))(0, &vec, reg, kind, 2, 0);
  unsigned char* round = ko_round(reg, kind);
  uint32_t* slot = (uint32_t*)domestic_native_slot(round, reg, kind, 0, 1);
  unsigned char* match = slot ? ko_match(*(const uint16_t*)(slot + 2), reg) : 0;
  if (!made || round != rounds + (size_t)round_index * RT_REC
      || !match || match != matches + (size_t)match_index * MATCH_STRIDE
      || kc_mid(match) != match_index || ko_slots(round) != 1 || match[6] != kind
      || (match[7] & 0x70) != 0x20 || (row[0x305] & 1) || rec_count(row)
      || domestic_poc_hash_except(matches, match_cap, MATCH_STRIDE, match_index) != match_hash
      || domestic_poc_hash_except(rounds, RT_N, RT_REC, round_index) != round_hash
      || domestic_poc_hash_except(calendar, 365, lay_day_size(), day) != calendar_hash)
    return "maker, tie, single-leg or unrelated allocation";
  for (int d = 0; d < 365; ++d)
    for (int i = 0; i < lay_day_ids(); ++i)
      if (lay_day_id(calendar + (size_t)d * lay_day_size(), i) == match_index)
        return "maker already scheduled this fixture";
  if (*(const uint16_t*)(entry + lay_day_count()) || lay_day_id(entry, 0) != 0xffff)
    return "target calendar changed";

  /* kc_make_kind publishes known participants into the slot and match before dating. */
  slot[0] = *(uint32_t*)(match + 0x14) = clubs[0];
  slot[1] = *(uint32_t*)(match + 0x18) = clubs[1];
  unsigned char schedule_ctx[256] = {0};
  ((kc_sched_fn)(uintptr_t)(g_base + KC_SCHED_RVA))(schedule_ctx, day, match_index);
  if (ko_mdate(match) != date || lay_day_id(entry, 0) != match_index
      || *(const uint16_t*)(entry + lay_day_count()) != 1)
    return "native calendar publication";
  for (int i = 1; i < lay_day_ids(); ++i)
    if (lay_day_id(entry, i) != 0xffff) return "target calendar duplicate";
  if (domestic_poc_hash_except(calendar, 365, lay_day_size(), day) != calendar_hash
      || domestic_poc_hash_except(matches, match_cap, MATCH_STRIDE, match_index) != match_hash
      || domestic_poc_hash_except(rounds, RT_N, RT_REC, round_index) != round_hash)
    return "unrelated change after scheduling";
  logf("DOMESTIC_POC_DIRECT: fixture verified cid %u reg %u kind %#x tie 0 match %u day %d active %u",
       cid, reg, kind, match_index, day, row[0x305] & 1u);

  /* As in kc_make, publish the round participants, then request the user's schedule rebuild.
     This AI-only tie must stay off the user's personal schedule. */
  ((setclr_fn)(uintptr_t)g_tramp_setcl)(reg, &vec, 1);
  run_flush();
  if (get_rec(reg) != row || rec_count(row) != 2 || rec_clubs(row)[0] != clubs[0]
      || rec_clubs(row)[1] != clubs[1]) return "round club publication";
  sched_rebuild("Domestic isolated direct fixture");
  if (*schedule_owner != user || ko_mdate(match) != date || lay_day_id(entry, 0) != match_index
      || *(const uint16_t*)(entry + lay_day_count()) != 1 || slot[0] != clubs[0] || slot[1] != clubs[1]
      || domestic_poc_hash_except(calendar, 365, lay_day_size(), day) != calendar_hash
      || domestic_poc_hash_except(matches, match_cap, MATCH_STRIDE, match_index) != match_hash
      || domestic_poc_hash_except(rounds, RT_N, RT_REC, round_index) != round_hash)
    return "schedule rebuild or unrelated change after club publication";
  logf("DOMESTIC_POC_DIRECT: PASS match %u round %u day %d clubs %u %u owner %u active %u",
       match_index, round_index, day, clubs[0] >> 14, clubs[1] >> 14, user >> 14, row[0x305] & 1u);
  return 0;
}

static void domestic_poc_register(void)
{
  static int attempted;
  if (attempted || !g_tramp_daychk || g_domestic_declared || game_date() != 2026 * 365 + 213
      || !domestic_poc_source()) return;
  attempted = 1;
  if (!domestic_poc_profile()) return;
  const char* failure = domestic_poc_direct(2026 * 365 + 213);
  if (failure) logf("DOMESTIC_POC_DIRECT: STOP at %s; close without saving", failure);
}
#endif
