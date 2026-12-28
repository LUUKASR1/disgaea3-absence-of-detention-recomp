/*
 * Os trofeus do jogo no RecompLauncher (Recomp Achievements): cada um vai como o evento "trophy_NNN" (NNN: o id no TROPHY.TRP), e a lista
 * de la (docs/recomplauncher/) liga o evento a conquista. Eventos porque o Vita nao esta entre os consoles com trofeus nativos deles.
 * O RecompLauncher abre o port com RL_SESSION no ambiente, que o Disgaea3Launcher repassa ao jogo. Sem RL_SESSION (nem RL_ACH_TEST, o
 * modo de teste da biblioteca) nada aqui roda. No Android, por enquanto, tambem nao.
 */
#include "d3_conquistas.h"
#ifdef __ANDROID__
void d3_conq_trofeu(int id, int antigo) { (void)id; (void)antigo; }
int d3_conq_sem_aviso(void) { return 0; }
void d3_conq_save(void) {}
void d3_conq_cheat(void) {}
void d3_conq_quadro(void) {}
#else
#include "rl/cJSON.c"
#include "rl/rl_achievements.c"
#include <pthread.h>
#include <stdatomic.h>

/* a parte do RetroAchievements (rl_ra.c) nao vem junto */
void rl__ra_frame(void) {}
void rl__ra_shutdown(void) {}

static pthread_once_t uma = PTHREAD_ONCE_INIT;
static atomic_int ligado, save_lido, trapaca;

static void abre(void) {
	const char *s = getenv("RL_SESSION"), *t = getenv("RL_ACH_TEST"), *v = getenv("DISGAEA3_VERSAO");
	if (!(s && *s) && !(t && *t)) return;
	rl_ach_set_info("disgaea3-absence-of-detention-recomp", v ? v : "");
	const int ok = rl_ach_init("", NULL, NULL);
	fprintf(stderr, "    conquistas: %s\n", ok ? "ligado ao RecompLauncher" : s && *s ? "RecompLauncher ainda nao respondeu" : "modo de teste");
	atomic_store(&ligado, 1);
}
static int liga(void) { pthread_once(&uma, abre); return atomic_load(&ligado); }

void d3_conq_trofeu(int id, int antigo) {
	if (!liga()) return;
	char nome[16]; snprintf(nome, sizeof nome, "trophy_%03d", id);
	if (antigo) rl_ach_event_earlier(nome); else rl_ach_event(nome);
}
int d3_conq_sem_aviso(void) { return liga() && rl_ach_connected() && rl_ach_quiet_toasts(); }
void d3_conq_save(void) { atomic_store(&save_lido, 1); }
void d3_conq_cheat(void) { if (!atomic_exchange(&trapaca, 1) && liga()) rl_ach_casual("cheats"); }
void d3_conq_quadro(void) {
	if (!liga()) return;
	if (atomic_exchange(&save_lido, 0)) rl_ach_save_loaded();   /* o jogo le os tres saves de uma vez: um aviso basta */
	rl_ach_frame();
}

/* runtime/core/trophy.c e io.c (preparar.py) */
extern void (*pack_trofeu)(int id, int antigo);
extern int (*pack_sem_aviso)(void);
extern void (*pack_save_lido)(void);
__attribute__((constructor)) static void liga_trofeus(void) { pack_trofeu = d3_conq_trofeu; pack_sem_aviso = d3_conq_sem_aviso; pack_save_lido = d3_conq_save; }
#endif
