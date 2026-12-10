#ifndef FL26_DOMESTIC_KNOCKOUT_H
#define FL26_DOMESTIC_KNOCKOUT_H

#include <stdint.h>
#include <string.h>

#define DK_MAX_CLUBS 128        /* offline graph bound, not the native regulation list */
#define DK_MAX_ROUND_TIES 16    /* slots per native kind */
#define DK_MAX_CHUNKS 4
#define DK_MAX_LOGICAL_TIES (DK_MAX_CHUNKS * DK_MAX_ROUND_TIES)
#define DK_MAX_ROUNDS 8
#define DK_MAX_KINDS 14

typedef struct {
  uint32_t edition, clubs[DK_MAX_CLUBS], winners[DK_MAX_CLUBS - 1];
  uint16_t cid, reg;
  uint8_t count, rounds, end[DK_MAX_ROUNDS + 1]; /* cumulative tie offsets (end[0] = 0) */
  uint8_t entry[DK_MAX_CLUBS]; /* first eligible round, one-based */
  uint8_t source[DK_MAX_CLUBS - 1][2];
} domestic_knockout;

static inline int dk_same_graph(const domestic_knockout* a, const domestic_knockout* b)
{
  return a->cid == b->cid && a->reg == b->reg && a->edition == b->edition
      && a->count == b->count && a->rounds == b->rounds
      && !memcmp(a->clubs, b->clubs, sizeof a->clubs)
      && !memcmp(a->entry, b->entry, sizeof a->entry)
      && !memcmp(a->end, b->end, sizeof a->end)
      && !memcmp(a->source, b->source, sizeof a->source);
}

/* Counted by the packet length: version, cid, reg, edition, club count, IDs,
   entry rounds (v2+), then tie count and pairs of references for each round.
   Version 3 permits multi-kind rounds and larger fields.
   A state starts zeroed. */
static inline int dk_init(domestic_knockout* state, const uint32_t* words, unsigned len)
{
  if (!state || !words || len < 5 || words[0] < 1 || words[0] > 3 || !words[1] || words[1] >= 1024
      || !words[2] || words[2] >= 1024 || !words[3] || words[4] < 2 || words[4] > DK_MAX_CLUBS
      || len < 5 + words[4]) return 0;
  domestic_knockout next = {0};
  next.cid = (uint16_t)words[1];
  next.reg = (uint16_t)words[2];
  next.edition = words[3];
  next.count = (uint8_t)words[4];
  unsigned count = next.count, cursor = 5, done = 0;
  uint8_t used[2 * DK_MAX_CLUBS] = {0};
  for (unsigned i = 0; i < count; i++) {
    uint32_t club = words[cursor++];
    if (!club || club >= (1u << 18)) return 0;
    for (unsigned j = 0; j < i; j++)
      if (next.clubs[j] == club) return 0;
    next.clubs[i] = club;
  }
  int staggered = words[0] >= 2, extended = words[0] == 3;
  unsigned round_limit = extended ? DK_MAX_ROUNDS : 6, kind_count = 0;
  if ((!extended && count > 48) || (staggered && len - cursor < count)) return 0;
  for (unsigned i = 0; i < count; i++) {
    unsigned entry = staggered ? words[cursor++] : 1;
    if (!entry || entry > round_limit) return 0;
    next.entry[i] = (uint8_t)entry;
  }
  unsigned remaining = 0;
  while (done < count - 1) {
    unsigned round = next.rounds;
    if (round >= round_limit || cursor >= len) return 0;
    for (unsigned i = 0; i < count; i++) remaining += next.entry[i] == round + 1;
    unsigned ties = words[cursor++];
    if (!ties || ties > (extended ? DK_MAX_LOGICAL_TIES : DK_MAX_ROUND_TIES)
        || 2 * ties > remaining || len - cursor < 2 * ties) return 0;
    kind_count += (ties + DK_MAX_ROUND_TIES - 1) / DK_MAX_ROUND_TIES;
    if (kind_count > DK_MAX_KINDS) return 0;
    if (!staggered) {
      unsigned survivors = 1;
      while (2 * survivors < remaining) survivors *= 2;
      if (ties != remaining - survivors) return 0;
    }
    for (unsigned t = 0; t < ties; t++) {
      for (unsigned side = 0; side < 2; side++) {
        unsigned ref = words[cursor++];
        if (!ref || ref > count + done || used[ref]) return 0;
        if (ref <= count && next.entry[ref - 1] > round + 1) return 0;
        if (!staggered) {
          if (ref <= count && round > 1) return 0;
          if (ref > count && (!round || ref - count - 1 < next.end[round - 1])) return 0;
        }
        used[ref] = 1;
        next.source[done + t][side] = (uint8_t)ref;
      }
    }
    done += ties;
    next.end[++next.rounds] = (uint8_t)done;
    remaining -= ties;
  }
  if (remaining != 1 || cursor != len) return 0;
  if (state->edition) return dk_same_graph(state, &next);
  *state = next;
  return 1;
}

/* Zero-based tie index. -1 wrong instance/tie, 0 waiting, 1 ready. */
static inline int dk_pair(const domestic_knockout* state, uint16_t cid, uint16_t reg, uint32_t edition,
                          unsigned tie, uint32_t pair[2])
{
  if (!edition || state->edition != edition || state->cid != cid || state->reg != reg
      || tie >= state->end[state->rounds]) return -1;
  unsigned round = 0;
  while (tie >= state->end[round + 1]) round++;
  if (round)
    for (unsigned i = state->end[round - 1]; i < state->end[round]; i++)
      if (!state->winners[i]) return 0;
  for (unsigned side = 0; side < 2; side++) {
    unsigned ref = state->source[tie][side] - 1;
    pair[side] = ref < state->count ? state->clubs[ref] : state->winners[ref - state->count];
  }
  return 1;
}

static inline int dk_result(domestic_knockout* state, uint16_t cid, uint16_t reg, uint32_t edition,
                            unsigned tie, uint32_t winner)
{
  uint32_t pair[2];
  if (dk_pair(state, cid, reg, edition, tie, pair) != 1
      || (winner != pair[0] && winner != pair[1])
      || (state->winners[tie] && state->winners[tie] != winner)) return 0;
  state->winners[tie] = winner;
  return 1;
}

static inline uint32_t dk_champion(const domestic_knockout* state)
{
  return state->rounds ? state->winners[state->end[state->rounds] - 1] : 0;
}

#endif
