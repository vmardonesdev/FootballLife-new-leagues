#ifndef FL26_DOMESTIC_RUNNER_H
#define FL26_DOMESTIC_RUNNER_H

#include "fl26domestic_knockout.h"

enum { DK_ABSENT, DK_PENDING, DK_PLAYED };
enum { DK_ERROR = -1, DK_WAIT, DK_CHANGED, DK_FINISHED };

typedef struct { uint32_t day; uint8_t kind; } dk_round_plan;
typedef struct {
  uint16_t cid, reg;
  uint32_t edition;
  dk_round_plan round;
} dk_round_key;
typedef struct { uint32_t match, day, home, away, winner; uint8_t status; } dk_fixture;
typedef struct {
  int (*read)(void*, dk_round_key, unsigned, dk_fixture*);
  void (*create)(void*, dk_round_key, unsigned, unsigned, uint32_t (*)[2]);
  void* ctx;
} dk_runtime;

typedef struct {
  domestic_knockout cup;
  dk_round_plan plan[DK_MAX_ROUNDS];
  uint32_t match[DK_MAX_CLUBS - 1];
  uint64_t seen;
  unsigned completed;
} dk_runner;

static inline int dk_runner_init(dk_runner* run, const domestic_knockout* cup,
                                 const dk_round_plan* plan, unsigned rounds)
{
  if (run->cup.edition || !cup->edition || !plan || !rounds || rounds != cup->rounds
      || rounds > DK_MAX_ROUNDS) return 0;
  uint64_t kinds = 0;
  for (unsigned i = 0; i < rounds; i++) {
    if (plan[i].day / 365 < 1990 || plan[i].day / 365 > 2200
        || (i && plan[i].day <= plan[i - 1].day) || !plan[i].kind || plan[i].kind >= 64
        || (kinds & (UINT64_C(1) << plan[i].kind))) return 0;
    kinds |= UINT64_C(1) << plan[i].kind;
  }
  run->cup = *cup;
  memset(run->cup.winners, 0, sizeof run->cup.winners); /* rebuild from fixture evidence */
  memcpy(run->plan, plan, rounds * sizeof *plan);
  run->completed = 0;
  return 1;
}

static inline dk_round_key dk_key(const dk_runner* run, unsigned round)
{
  return (dk_round_key){run->cup.cid, run->cup.reg, run->cup.edition, run->plan[round]};
}

/* Reconcile one round as a unit. A missing tie is actionable only when the
   backend has verified absence, including the absence of unlinked records. */
static inline int dk_step(dk_runner* run, const dk_runtime* io, int allow_create)
{
  if (!run->cup.edition || !io || !io->read || (allow_create && !io->create)) return DK_ERROR;
  unsigned r = run->completed;
  if (r == run->cup.rounds) return DK_FINISHED;
  unsigned start = run->cup.end[r], n = run->cup.end[r + 1] - start;
  dk_round_key key = dk_key(run, r);
  uint32_t pairs[DK_MAX_ROUND_TIES][2];
  for (unsigned i = 0; i < n; i++)
    if (dk_pair(&run->cup, key.cid, key.reg, key.edition, start + i, pairs[i]) != 1) return DK_ERROR;

  dk_fixture rows[DK_MAX_ROUND_TIES] = {{0}};
  unsigned requested = n;
  for (;;) {
    if (!io->read(io->ctx, key, n, rows)) return DK_ERROR;
    dk_runner observed = *run;
    unsigned first_missing = n, pending = 0;
    for (unsigned i = 0; i < n; i++) {
      const dk_fixture* f = &rows[i];
      unsigned tie = start + i;
      uint64_t bit = UINT64_C(1) << tie;
      if (f->status == DK_ABSENT) {
        if (observed.seen & bit) return DK_ERROR; /* rewind must enter through recovery */
        if (first_missing == n) first_missing = i;
      } else {
        if (f->status > DK_PLAYED || f->day != key.round.day
            || f->home != pairs[i][0] || f->away != pairs[i][1]) return DK_ERROR;
        if ((observed.seen & bit) && observed.match[tie] != f->match) return DK_ERROR;
        for (unsigned j = 0; j < start + n; j++)
          if (j != tie && (observed.seen & (UINT64_C(1) << j)) && observed.match[j] == f->match) return DK_ERROR;
        observed.seen |= bit;
        observed.match[tie] = f->match;
      }
      if (f->status == DK_PLAYED) {
        if (!dk_result(&observed.cup, key.cid, key.reg, key.edition, tie, f->winner)) return DK_ERROR;
      } else {
        if (observed.cup.winners[tie] || f->winner) return DK_ERROR;
        pending++;
      }
    }
    if (requested != n && rows[requested].status == DK_ABSENT) return DK_ERROR;
    *run = observed;
    if (!pending) {
      run->completed++;
      return run->completed == run->cup.rounds ? DK_FINISHED : DK_CHANGED;
    }
    if (requested != n) return DK_CHANGED;
    if (first_missing == n || !allow_create) return DK_WAIT;
    requested = first_missing;
    io->create(io->ctx, key, n, requested, pairs);
    /* The creator's return value isn't evidence. Read back before any next write. */
    memset(rows, 0, sizeof rows);
  }
}

/* Reload/rewind uses a fresh runner and the identical edition packet and days.
   Commit the recovered state only when every observed round is consistent. */
static inline int dk_recover(dk_runner* run, const dk_runtime* io)
{
  dk_runner next = {0};
  if (!dk_runner_init(&next, &run->cup, run->plan, run->cup.rounds)) return DK_ERROR;
  int status;
  do { status = dk_step(&next, io, 0); } while (status == DK_CHANGED);
  if (status == DK_ERROR) return DK_ERROR;
  if (status == DK_WAIT) {
    for (unsigned r = next.completed + 1; r < next.cup.rounds; r++) {
      dk_fixture rows[DK_MAX_ROUND_TIES] = {{0}};
      unsigned n = next.cup.end[r + 1] - next.cup.end[r];
      if (!io->read(io->ctx, dk_key(&next, r), n, rows)) return DK_ERROR;
      for (unsigned i = 0; i < n; i++)
        if (rows[i].status != DK_ABSENT) return DK_ERROR;
    }
  }
  *run = next;
  return status;
}

#endif
