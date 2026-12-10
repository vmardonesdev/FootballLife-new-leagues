/* Exercise the actual fixture-door wrapper with a scratch trampoline. */
#include "fl26join.c"
#undef NDEBUG
#include <assert.h>

static void* no_owner;
static unsigned stock_calls, confirmed;
static int reject_handoff;

static uint64_t stock_door(void* ctx, uint64_t id)
{
  (void)ctx;
  assert(id == 69 || id == 68);
  stock_calls++;
  return 1;
}

static int replacement(uint16_t reg, domestic_record_fn record, domestic_matches_fn matches, int confirm)
{
  assert(record == find_record && matches == league_matches);
  if (reg != 68) return 0;
  if (!confirm) return !reject_handoff;
  confirmed++;
  return confirmed == 1 ? DOMESTIC_HANDOFF_READY : DOMESTIC_DOOR_PASS;
}

static int foreign(uint16_t reg, domestic_record_fn r, domestic_matches_fn m, int confirmed)
{
  (void)reg; (void)r; (void)m; (void)confirmed;
  return 0;
}

int main(void)
{
  typedef uint64_t (*fixture_door_fn)(void*, uint64_t);
  assert(!fl26_join_domestic_guard(NULL) && !fl26_join_domestic_guard(replacement));
  g_base = (uintptr_t)&no_owner - OWNER_RVA;
  g_tramp_door = (unsigned char*)(uintptr_t)stock_door;
  g_door_ready = 1;                     /* emulate a successfully installed legacy Join door */
  assert(fl26_join_domestic_guard(NULL) && !g_domestic_door);
  fixture_door_fn volatile door = (fixture_door_fn)(uintptr_t)door_handler;
  assert(door(NULL, 68) == 1 && stock_calls == 1);
  assert(fl26_join_domestic_guard(replacement) && fl26_join_domestic_guard(replacement));
  assert(!fl26_join_domestic_guard(foreign) && g_domestic_door == replacement);
  assert(door(NULL, 69) == 1 && stock_calls == 2 && !confirmed);
  assert(door(NULL, 68) == 0 && stock_calls == 2 && confirmed == 1);
  assert(door(NULL, 68) == 0 && stock_calls == 2 && confirmed == 2);
  reject_handoff = 1;
  assert(door(NULL, 68) == 1 && stock_calls == 3 && confirmed == 2);
  puts("Join door: staged suppression, confirmation, failure, and legacy forwarding passed");
  return 0;
}
