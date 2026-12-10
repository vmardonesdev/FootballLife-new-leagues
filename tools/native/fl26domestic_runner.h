#ifndef FL26_DOMESTIC_RUNNER_H
#define FL26_DOMESTIC_RUNNER_H

#include "fl26domestic_knockout.h"

enum { DK_ABSENT, DK_PENDING, DK_PLAYED };
enum { DK_ERROR = -1, DK_WAIT, DK_CHANGED, DK_FINISHED };
enum { DK_RULE_EXPLICIT = 1, DK_RULE_REVERSE = 2, DK_RULE_NEUTRAL = 4,
       DK_RULE_EXTRA_TIME = 8, DK_RULE_PENALTIES = 16, DK_RULE_MASK = 31 };

typedef struct {
  uint32_t day;
  uint8_t kind, extra[DK_MAX_CHUNKS - 1];
  uint32_t second_day, rules;
} dk_round_plan;
typedef struct {
  uint16_t cid, reg;
  uint32_t edition;
  dk_round_plan round;
  unsigned leg; /* write target only, 0 for the first/single leg */
} dk_round_key;
typedef struct {
  uint8_t home, away, home_extra, away_extra, home_pen, away_pen, extra_played, neutral;
} dk_score;
typedef struct { uint32_t match, day, home, away; uint8_t status; dk_score score; } dk_leg;
typedef struct {
  uint32_t match, day, home, away, winner;
  uint8_t status;
  dk_score score;
  dk_leg second;
} dk_fixture;
typedef struct {
  int (*read)(void*, dk_round_key, unsigned, dk_fixture*);
  void (*create)(void*, dk_round_key, unsigned, unsigned, uint32_t (*)[2]);
  void* ctx;
} dk_runtime;

typedef struct {
  domestic_knockout cup;
  dk_round_plan plan[DK_MAX_ROUNDS];
  uint32_t match[2 * (DK_MAX_CLUBS - 1)];
  uint8_t seen[2 * (DK_MAX_CLUBS - 1)];
  unsigned completed;
} dk_runner;

static inline unsigned dk_ties(const domestic_knockout* cup, unsigned r)
{
  return cup->end[r + 1] - cup->end[r];
}

static inline unsigned dk_chunk_count(unsigned ties)
{
  return (ties + DK_MAX_ROUND_TIES - 1) / DK_MAX_ROUND_TIES;
}

/* The caller excludes occupied/reserved kinds for this regulation. A different
   regulation may use the same kind. Keep 0x35 for the final, as in KC_KIND. */
static inline int dk_plan_rounds(const domestic_knockout* cup, const uint32_t* days,
                                 uint64_t available, dk_round_plan* out)
{
  const unsigned final_kind = 0x35;
  if (!cup->rounds || cup->rounds > DK_MAX_ROUNDS || !(available & (UINT64_C(1) << final_kind))) return 0;
  available &= ~(UINT64_C(1) << final_kind);
  dk_round_plan plan[DK_MAX_ROUNDS] = {0};
  unsigned kind = 1;
  for (unsigned r = 0; r < cup->rounds; r++) {
    plan[r].day = days[r];
    unsigned chunks = dk_chunk_count(dk_ties(cup, r));
    if (!chunks || chunks > DK_MAX_CHUNKS) return 0;
    if (r + 1 == cup->rounds) {
      if (dk_ties(cup, r) != 1) return 0;
      plan[r].kind = final_kind;
      continue;
    }
    for (unsigned c = 0; c < chunks; c++) {
      while (kind < 64 && !(available & (UINT64_C(1) << kind))) kind++;
      if (kind == 64) return 0;
      if (c) plan[r].extra[c - 1] = (uint8_t)kind++;
      else plan[r].kind = (uint8_t)kind++;
    }
  }
  memcpy(out, plan, cup->rounds * sizeof *out);
  return 1;
}

static inline int dk_runner_init(dk_runner* run, const domestic_knockout* cup,
                                 const dk_round_plan* plan, unsigned rounds)
{
  if (run->cup.edition || !cup->edition || !plan || !rounds || rounds != cup->rounds
      || rounds > DK_MAX_ROUNDS) return 0;
  uint64_t kinds = 0;
  for (unsigned i = 0; i < rounds; i++) {
    const dk_round_plan* current = &plan[i];
    if (current->day / 365 < 1990 || current->day / 365 > 2200
        || (current->rules & ~DK_RULE_MASK)
        || ((current->rules || current->second_day) && !(current->rules & DK_RULE_EXPLICIT))
        || ((current->rules & DK_RULE_NEUTRAL) && (current->rules & DK_RULE_REVERSE))
        || (current->second_day && (current->second_day < current->day + 3 || current->second_day / 365 > 2200))) return 0;
    if (i) {
      const dk_round_plan* prior = &plan[i - 1];
      unsigned last = prior->second_day ? prior->second_day : prior->day;
      unsigned gap = current->rules || prior->rules ? 3 : 1;
      if (current->day < last + gap) return 0;
    }
    unsigned chunks = dk_chunk_count(dk_ties(cup, i));
    if (!chunks || chunks > DK_MAX_CHUNKS) return 0;
    for (unsigned c = 0; c < DK_MAX_CHUNKS; c++) {
      unsigned kind = c ? plan[i].extra[c - 1] : plan[i].kind;
      if (c >= chunks) {
        if (kind) return 0;
      } else {
        if (!kind || kind >= 64 || (kinds & (UINT64_C(1) << kind))) return 0;
        kinds |= UINT64_C(1) << kind;
      }
    }
  }
  run->cup = *cup;
  memset(run->cup.winners, 0, sizeof run->cup.winners); /* rebuild from fixture evidence */
  memcpy(run->plan, plan, rounds * sizeof *plan);
  run->completed = 0;
  return 1;
}

static inline dk_round_key dk_key(const dk_runner* run, unsigned round, unsigned chunk)
{
  const dk_round_plan* plan = &run->plan[round];
  return (dk_round_key){run->cup.cid, run->cup.reg, run->cup.edition,
                        {.day = plan->day, .kind = chunk ? plan->extra[chunk - 1] : plan->kind,
                         .second_day = plan->second_day, .rules = plan->rules}, 0};
}

static inline unsigned dk_chunk_ties(unsigned left)
{
  return left < DK_MAX_ROUND_TIES ? left : DK_MAX_ROUND_TIES;
}

static inline int dk_read_round(const dk_runner* run, const dk_runtime* io, unsigned round,
                                 unsigned n, dk_fixture* rows)
{
  for (unsigned off = 0; off < n; off += DK_MAX_ROUND_TIES)
    if (!io->read(io->ctx, dk_key(run, round, off / DK_MAX_ROUND_TIES), dk_chunk_ties(n - off), rows + off)) return 0;
  return 1;
}

static inline int dk_track_leg(dk_runner* run, unsigned slot, unsigned status, uint32_t match)
{
  if (status == DK_ABSENT) return !run->seen[slot]; /* rewind enters through recovery */
  if (status > DK_PLAYED || (run->seen[slot] && run->match[slot] != match)) return 0;
  for (unsigned i = 0; i < sizeof run->seen; i++)
    if (i != slot && run->seen[i] && run->match[i] == match) return 0;
  run->seen[slot] = 1;
  run->match[slot] = match;
  return 1;
}

static inline int dk_score_has_decider(dk_score score)
{
  return score.extra_played || score.home_extra || score.away_extra || score.home_pen || score.away_pen;
}

static inline int dk_unplayed_score(dk_score score)
{
  return score.home || score.away || dk_score_has_decider(score);
}

static inline uint32_t dk_played_winner(const dk_fixture* f, const dk_round_plan* plan)
{
  if (!plan->rules) return f->winner;
  if (f->winner) return 0; /* an explicit result is derived from its score, not supplied */
  int aggregate = (int)f->score.home - f->score.away;
  dk_score final = f->score;
  if (plan->second_day) {
    if (dk_score_has_decider(f->score)) return 0;
    final = f->second.score;
    aggregate += (int)final.away - final.home;
  }
  int home_relative = plan->second_day ? -1 : 1;
  if (aggregate) {
    if (dk_score_has_decider(final)) return 0;
  } else {
    if (plan->rules & DK_RULE_EXTRA_TIME) {
      if (final.extra_played != 1) return 0;
      aggregate = home_relative * ((int)final.home_extra - final.away_extra);
    } else if (final.extra_played || final.home_extra || final.away_extra) return 0;
    if (aggregate) {
      if (final.home_pen || final.away_pen) return 0;
    } else {
      if (!(plan->rules & DK_RULE_PENALTIES)) return 0;
      aggregate = home_relative * ((int)final.home_pen - final.away_pen);
    }
  }
  return aggregate > 0 ? f->home : aggregate < 0 ? f->away : 0;
}

/* Reconcile one round as a unit. A missing tie is actionable only when the
   backend has verified absence, including the absence of unlinked records. */
static inline int dk_step(dk_runner* run, const dk_runtime* io, int allow_create)
{
  if (!run->cup.edition || !io || !io->read || (allow_create && !io->create)) return DK_ERROR;
  unsigned r = run->completed;
  if (r == run->cup.rounds) return DK_FINISHED;
  unsigned start = run->cup.end[r], n = dk_ties(&run->cup, r);
  dk_round_key key = dk_key(run, r, 0);
  uint32_t pairs[DK_MAX_LOGICAL_TIES][2];
  for (unsigned i = 0; i < n; i++)
    if (dk_pair(&run->cup, key.cid, key.reg, key.edition, start + i, pairs[i]) != 1) return DK_ERROR;
  if (key.round.rules & DK_RULE_REVERSE)
    for (unsigned i = 0; i < n; i++) {
      uint32_t swap = pairs[i][0]; pairs[i][0] = pairs[i][1]; pairs[i][1] = swap;
    }

  dk_fixture rows[DK_MAX_LOGICAL_TIES] = {{0}};
  unsigned requested = n, requested_leg = 0;
  for (;;) {
    if (!dk_read_round(run, io, r, n, rows)) return DK_ERROR;
    dk_runner observed = *run;
    unsigned first_missing = n, missing_leg = 0, pending = 0;
    int neutral = (key.round.rules & DK_RULE_NEUTRAL) != 0;
    for (unsigned i = 0; i < n; i++) {
      const dk_fixture* f = &rows[i];
      unsigned tie = start + i;
      int two_legs = key.round.second_day != 0;
      if (!dk_track_leg(&observed, tie, f->status, f->match)
          || !dk_track_leg(&observed, tie + DK_MAX_CLUBS - 1, f->second.status, f->second.match)) return DK_ERROR;
      if (f->status == DK_ABSENT) {
        if (first_missing == n) first_missing = i;
      } else if (f->day != key.round.day || f->home != pairs[i][0] || f->away != pairs[i][1]
                 || f->score.neutral != neutral
                 || (f->status == DK_PENDING && dk_unplayed_score(f->score))) return DK_ERROR;
      if (f->second.status != DK_ABSENT) {
        if (!two_legs || f->status == DK_ABSENT || f->second.day != key.round.second_day
            || f->second.home != f->away || f->second.away != f->home || f->second.score.neutral != neutral
            || (f->second.status == DK_PENDING && dk_unplayed_score(f->second.score))
            || (f->second.status == DK_PLAYED && f->status != DK_PLAYED)) return DK_ERROR;
      } else if (two_legs && f->status != DK_ABSENT && first_missing == n) {
        first_missing = i;
        missing_leg = 1;
      }
      if (two_legs && f->status == DK_PLAYED && dk_score_has_decider(f->score)) return DK_ERROR;
      if (f->status == DK_PLAYED && (!two_legs || f->second.status == DK_PLAYED)) {
        uint32_t winner = dk_played_winner(f, &key.round);
        if (!dk_result(&observed.cup, key.cid, key.reg, key.edition, tie, winner)) return DK_ERROR;
      } else {
        if (observed.cup.winners[tie] || f->winner) return DK_ERROR;
        pending++;
      }
    }
    if (requested != n && (requested_leg ? rows[requested].second.status : rows[requested].status) == DK_ABSENT)
      return DK_ERROR;
    *run = observed;
    if (!pending) {
      run->completed++;
      return run->completed == run->cup.rounds ? DK_FINISHED : DK_CHANGED;
    }
    if (requested != n) return DK_CHANGED;
    if (first_missing == n || !allow_create) return DK_WAIT;
    requested = first_missing;
    requested_leg = missing_leg;
    unsigned chunk = requested / DK_MAX_ROUND_TIES, offset = chunk * DK_MAX_ROUND_TIES;
    dk_round_key write_key = dk_key(run, r, chunk);
    write_key.leg = requested_leg;
    io->create(io->ctx, write_key, dk_chunk_ties(n - offset), requested - offset, pairs + offset);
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
      dk_fixture rows[DK_MAX_LOGICAL_TIES] = {{0}};
      unsigned n = dk_ties(&next.cup, r);
      if (!dk_read_round(&next, io, r, n, rows)) return DK_ERROR;
      for (unsigned i = 0; i < n; i++)
        if (rows[i].status != DK_ABSENT || rows[i].second.status != DK_ABSENT) return DK_ERROR;
    }
  }
  *run = next;
  return status;
}

#endif
