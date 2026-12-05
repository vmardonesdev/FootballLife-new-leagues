/* An explicitly compiled, registration-only FL27 lab probe. No stock door,
   calendar writes, runner activation, or edits to any other regulation. */
static int domestic_poc_profile(void)
{
  wchar_t exe[MAX_PATH * 2];
  const wchar_t suffix[] = L"\\out\\domestic-poc-lab\\FL27\\FL_2027.exe";
  DWORD n = GetModuleFileNameW(0, exe, MAX_PATH * 2);
  size_t len = sizeof(suffix) / sizeof(*suffix) - 1;
  if (!n || n >= MAX_PATH * 2 || n < len || _wcsicmp(exe + n - len, suffix)) return 0;
  wchar_t* basename = wcsrchr(exe, L'\\');
  wcscpy(basename + 1, L"sys.ini");
  if (GetPrivateProfileIntW(L"Settings", L"SteamID", 0, exe) != 20279902) return 0;
  char save[1024];
  const char route[] = "\\SPGAME\\Football Life\\20279902\\save";
  if (!fl26_save_dir(save, sizeof save)) return 0;
  n = (DWORD)strlen(save);
  if (n < sizeof(route) - 1 || strcmp(save + n - (sizeof(route) - 1), route)) return 0;
  char marker[1100];
  snprintf(marker, sizeof marker, "%s\\..\\domestic-poc-owner.txt", save);
  FILE* fp = fl26_u8open(marker, L"rb");
  if (!fp) return 0;
  int present = fgetc(fp) != EOF;
  fclose(fp);
  return present;
}

static int domestic_poc_source(void)
{
  static const uint32_t clubs[] = {71581,71582,71583,71584,71585,71586,71588,71589};
  unsigned char* row = get_rec(11);
  if (!row || *(uint32_t*)(row + 0x80) != 130 || rec_count(row) != 8) return 0;
  unsigned seen = 0;
  for (unsigned i = 0; i < 8; ++i) {
    unsigned j = 0;
    while (j < 8 && (rec_clubs(row)[i] >> 14) != clubs[j]) ++j;
    if (j == 8 || (seen & (1u << j))) return 0;
    seen |= 1u << j;
  }
  return 1;
}

#if defined(DOMESTIC_POC_DIRECT) || defined(DOMESTIC_POC_KNOCKOUT)
#include "fl26domestic_poc_direct.h"
#ifdef DOMESTIC_POC_KNOCKOUT
#include "fl26domestic_poc_knockout.h"
#endif
#else
static void domestic_poc_register(void)
{
  static int checked, attempted;
  if (attempted || !g_tramp_daychk || g_domestic_declared) return;
  if (!checked) checked = domestic_poc_profile() ? 1 : -1;
  if (checked < 0) return;
  int now = game_date();
  if (now < 2026 * 365 + 181 || now > 2026 * 365 + 240 || !domestic_poc_source()) return;
  const uint16_t cid = 131, reg = 255;
  unsigned char* row = get_rec(reg);
  int knockout;
  attempted = 1;  /* A progressed or failed attempt is never retried in this process. */
  if (!domestic_empty_master(row, reg, cid) || ccup_matches(reg) != 0 || ccup_of(reg, &knockout) >= 0
      || (g_kc.on && g_kc.reg == reg)) {
    logf("DOMESTIC_POC_REGISTER: precondition failed for cid %u reg %u", cid, reg);
    return;
  }

  char started = start_stage(0, reg);
  row = get_rec(reg);
  if (!row || *(uint32_t*)(row + 0x80) != cid || rec_count(row) || ccup_matches(reg) != 0) {
    logf("DOMESTIC_POC_REGISTER: unexpected start state for reg %u; register_all withheld", reg);
    return;
  }
  uint16_t rid = reg;
  struct { uint16_t* b; uint16_t* e; uint16_t* c; } regs = {&rid, &rid + 1, &rid + 1};
  ((regall_fn)(uintptr_t)(g_base + REGALL_RVA))(0, &regs);
  run_flush();
  row = get_rec(reg);
  int matches = ccup_matches(reg);
  int active = row && *(uint32_t*)(row + 0x80) == cid
      && *(uint16_t*)(row + 0x2fc) != 0xffff && (row[0x305] & 1) && !rec_count(row);
  logf("DOMESTIC_POC_REGISTER: cid %u reg %u start %d active %d matches %d (%s)",
       cid, reg, (int)started, active, matches, active && matches == 0 ? "registered empty" : "not established");
}
#endif
