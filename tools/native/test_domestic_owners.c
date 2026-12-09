/* Standalone Windows harness. The install calls use a null executable base,
   so they must return before touching executable memory. */
#include "fl26swiss.c"
#undef NDEBUG
#include <assert.h>

static unsigned char loaded[0x314], other_record[0x314];
static const unsigned char* loaded_record = loaded;
static int loaded_matches;
static unsigned lookups;

static const unsigned char* fixture_record(uint16_t reg)
{
  assert(reg == 68);
  lookups++;
  return loaded_record;
}

static int fixture_matches(uint16_t reg)
{
  assert(reg == 68);
  return loaded_matches;
}

static int door(uint16_t reg, int confirmed)
{
  return fl26_swiss_domestic_door(reg, fixture_record, fixture_matches, confirmed);
}

static void test_handoff(void)
{
  *(uint16_t*)loaded = 68;
  *(uint32_t*)(loaded + 0x80) = 56;
  *(uint16_t*)(loaded + 0x76) = 0xffff;
  *(uint32_t*)(loaded + 0x84) = 3;
  *(uint16_t*)(loaded + 0x2fc) = 0xffff;
  assert(!door(69, 0) && !door(510, 0) && lookups == 0);
  assert(!door(68, 1));                                  /* confirmation without refusal */
  assert(door(68, 0) == DOMESTIC_DOOR_REFUSE);
  assert(door(68, 1) == DOMESTIC_HANDOFF_READY && !door(68, 1)); /* synchronous and one-use */
  assert(door(68, 0) && door(68, 1));                    /* fresh attempt after rollover */
  assert(door(68, 0) && !door(69, 0) && !door(68, 1));   /* an intervening door invalidates it */
  memcpy(other_record, loaded, sizeof loaded);
  assert(door(68, 0));
  loaded_record = other_record;
  assert(!door(68, 1));                                 /* loaded object changed */
  loaded_record = NULL;
  assert(!door(68, 0));
  loaded_record = loaded;
  *(uint32_t*)(loaded + 0x80) = 55;
  assert(!door(68, 0));
  *(uint32_t*)(loaded + 0x80) = 56;
  *(uint16_t*)loaded = 67;
  assert(!door(68, 0));
  *(uint16_t*)loaded = 68;
  loaded[0x76] = 68;
  assert(!door(68, 0));                                 /* replica */
  loaded[0x76] = 0xff;
  loaded[0x84] = 2;
  assert(!door(68, 0));                                 /* non-knockout */
  loaded[0x84] = 3;
  loaded[0x30c] = 32;
  assert(!door(68, 0));                                 /* staged-empty marker missing */
  loaded[0x30c] = 0;
  loaded[0x30a] = 4;
  assert(!door(68, 0));                                 /* entrants already listed */
  loaded[0x30a] = 0;
  loaded[0x305] = 1;
  assert(!door(68, 0));                                 /* season flag */
  loaded[0x305] = 0;
  loaded[0x302] = 8;
  assert(!door(68, 0));                                 /* existing fixture index */
  loaded[0x302] = 0;
  *(uint16_t*)(loaded + 0x2fc) = 2027;
  assert(!door(68, 0));                                 /* season already entered */
  *(uint16_t*)(loaded + 0x2fc) = 0xffff;
  loaded_matches = -1;
  assert(!door(68, 0));                                 /* unavailable match table */
  loaded_matches = 1;
  assert(!door(68, 0));                                 /* already has matches */
  loaded_matches = 0;
  assert(door(68, 0));
  loaded_matches = 1;
  assert(!door(68, 1));                                 /* recheck before handoff */
  loaded_matches = 0;
  assert(door(68, 0) && door(68, 1));
}

int main(int argc, char** argv)
{
  const uint16_t claims[] = {1, 2, 56, 68, 1, 301, 510, 0};
  const uint16_t reversed[] = {1, 2, 301, 510, 0, 56, 68, 1};
  const uint16_t duplicate_cid[] = {1, 2, 56, 68, 1, 56, 510, 0};
  const uint16_t duplicate_reg[] = {1, 2, 56, 68, 1, 301, 68, 0};
  const uint16_t changed[] = {1, 2, 56, 68, 0, 301, 510, 0};
  const uint16_t wrong_version[] = {2, 1, 56, 68, 1};
  const uint16_t wrong_id[] = {1, 1, 56, 1024, 1};
  const uint16_t wrong_flag[] = {1, 1, 56, 68, 2};
  const uint16_t legacy_reg[] = {1027};
  assert(argc == 2);
  if (!strcmp(argv[1], "late")) {
    g_base = 1;                         /* install has already begun */
    assert(fl26_swiss_domestic_owners(claims, 8) == -1);
    assert(!g_domestic_declared && !g_domestic_count);
  } else if (!strcmp(argv[1], "legacy-conflict")) {
    g_nccup = 1;
    g_ccup[0].ko = 68;
    assert(fl26_swiss_domestic_owners(claims, 8) == -1);
    g_nccup = 0;
    g_kc.on = 1; g_kc.reg = 510;
    assert(fl26_swiss_domestic_owners(claims, 8) == -1);
    assert(!g_domestic_count);
    assert(fl26_swiss_install(0, legacy_reg, 1) == DOMESTIC_STAGED_ONLY);
  } else if (!strcmp(argv[1], "partial")) {
    assert(fl26_swiss_domestic_owners(claims, 7) == -1);
    assert(!g_domestic_count && !g_domestic_owners[68][0]);
    assert(fl26_swiss_install(0, legacy_reg, 1) == DOMESTIC_STAGED_ONLY);
  } else {
    assert(!strcmp(argv[1], "fl26") || !strcmp(argv[1], "fl27"));
    g_native_uefa = !strcmp(argv[1], "fl27");
    assert(fl26_swiss_install(0, NULL, 0) == 9);   /* legacy preflight unchanged */
    assert(fl26_swiss_domestic_owners(claims, 8) == 2);
    test_handoff();
    assert(door(68, 0) == DOMESTIC_DOOR_REFUSE);
    assert(fl26_swiss_domestic_owners(claims, 8) == 2 && !door(68, 1));
    assert(g_domestic_owners[68][0] == 56 && g_domestic_owners[68][1] == 1);
    assert(g_domestic_owners[510][0] == 301 && g_domestic_owners[510][1] == 0);
    assert(!g_domestic_owners[69][0]);            /* untouched stock */
    assert(fl26_swiss_domestic_owners(reversed, 8) == 2);
    assert(fl26_swiss_domestic_owners(duplicate_cid, 8) == -1);
    assert(fl26_swiss_domestic_owners(duplicate_reg, 8) == -1);
    assert(fl26_swiss_domestic_owners(changed, 8) == -1);
    assert(fl26_swiss_domestic_owners(wrong_version, 5) == -1);
    assert(fl26_swiss_domestic_owners(wrong_id, 5) == -1);
    assert(fl26_swiss_domestic_owners(wrong_flag, 5) == -1);
    assert(fl26_swiss_domestic_owners(NULL, 0) == -1);  /* no clearing or world switch */
    assert(fl26_swiss_ccup(NULL, 0) == 0);     /* unrelated continental registration is no longer globally blocked */
    assert(fl26_swiss_kcup(NULL, 0) == 0);
    assert(g_domestic_count == 2 && !g_nccup && !g_kc.on);
    assert(fl26_swiss_install(0, legacy_reg, 1) == DOMESTIC_STAGED_ONLY);
    fl26_swiss_ko_tick();                         /* no career or season callbacks are active */
    assert(fl26_swiss_domestic_owners(claims, 8) == 2);
    assert(!g_base && !g_nreg && !g_tramp_date);
  }
  printf("Domestic ownership: %s passed\n", argv[1]);
  return 0;
}
