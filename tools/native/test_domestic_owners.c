/* Standalone Windows harness. The install calls use a null executable base,
   so they must return before touching executable memory. */
#include "fl26swiss.c"
#include <assert.h>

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
    assert(fl26_swiss_ccup(NULL, 0) == -1);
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
