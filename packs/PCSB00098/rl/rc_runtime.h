/* No lugar do rcheevos (ver LEIA-ME.md): o port so manda eventos, sem regras de memoria. Uma regra que chegue e recusada
 * (a biblioteca responde "broken") e nada roda por quadro. So o que rl_achievements.c usa. */
#pragma once
#include <stddef.h>
#include <stdint.h>
enum { RC_OK = 0, RC_SEM_REGRAS = -1 };
enum { RC_RUNTIME_EVENT_ACHIEVEMENT_TRIGGERED = 1, RC_RUNTIME_EVENT_ACHIEVEMENT_PROGRESS_UPDATED, RC_RUNTIME_EVENT_ACHIEVEMENT_DISABLED,
	RC_RUNTIME_EVENT_LBOARD_STARTED, RC_RUNTIME_EVENT_LBOARD_CANCELED, RC_RUNTIME_EVENT_LBOARD_TRIGGERED, RC_RUNTIME_EVENT_LBOARD_DISABLED };
typedef struct { int nada; } rc_runtime_t;
typedef struct { uint32_t id; int32_t value; int type; } rc_runtime_event_t;
typedef void (*rc_evento_fn)(const rc_runtime_event_t *);
typedef uint32_t (*rc_le_fn)(uint32_t, uint8_t *, uint32_t, void *);
static inline void rc_runtime_init(rc_runtime_t *r) { r->nada = 0; }
static inline void rc_runtime_destroy(rc_runtime_t *r) { (void)r; }
static inline int rc_runtime_activate_achievement(rc_runtime_t *r, uint32_t id, const char *m, void *l, int n) { (void)r; (void)id; (void)m; (void)l; (void)n; return RC_SEM_REGRAS; }
static inline int rc_runtime_activate_lboard(rc_runtime_t *r, uint32_t id, const char *m, void *l, int n) { (void)r; (void)id; (void)m; (void)l; (void)n; return RC_SEM_REGRAS; }
static inline int rc_runtime_activate_richpresence(rc_runtime_t *r, const char *s, void *l, int n) { (void)r; (void)s; (void)l; (void)n; return RC_SEM_REGRAS; }
static inline void rc_runtime_deactivate_achievement(rc_runtime_t *r, uint32_t id) { (void)r; (void)id; }
static inline int rc_runtime_get_achievement_measured(const rc_runtime_t *r, uint32_t id, unsigned *v, unsigned *t) { (void)r; (void)id; (void)v; (void)t; return 0; }
static inline void rc_runtime_do_frame(rc_runtime_t *r, rc_evento_fn e, rc_le_fn le, void *ud, void *l) { (void)r; (void)e; (void)le; (void)ud; (void)l; }
static inline int rc_runtime_get_richpresence(const rc_runtime_t *r, char *b, size_t n, rc_le_fn le, void *ud, void *l) { (void)r; (void)le; (void)ud; (void)l; if (n) *b = 0; return 0; }
