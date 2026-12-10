#ifndef FL26_DOMESTIC_H
#define FL26_DOMESTIC_H

#include <stdint.h>

enum { DOMESTIC_DOOR_PASS, DOMESTIC_DOOR_REFUSE, DOMESTIC_HANDOFF_READY };

/* Both callbacks run synchronously inside Join's fixture door. Confirmation is sent
   from its refusal branch, after that branch has committed to skipping stock. */
typedef const unsigned char* (*domestic_record_fn)(uint16_t reg);
typedef int (*domestic_matches_fn)(uint16_t reg);
typedef int (*domestic_door_fn)(uint16_t reg, domestic_record_fn record,
                               domestic_matches_fn matches, int confirmed);

#endif
