/*
 * Velocidade do processador no Android: avisa a meta de 60 fps e quanto cada quadro levou (PerformanceHint, ADPF). GPL-2.0 ou posterior.
 *
 * O quadro passa por varias threads em serie (principal, Nis3DManager, fila de tela, janela) e nenhuma enche um nucleo. Ha aparelho
 * que por isso deixa os nucleos rapidos perto da velocidade minima com o jogo atrasado: no Moto G86 (Dimensity 7300) as batalhas
 * iam de 32 a 54 fps com eles a ~525 MHz, e de 57 a 60 com o aviso (~1100 MHz). Prender as threads neles nao mudou nada.
 * D3_ADPF=0 desliga. As funcoes vem por dlsym: so existem do Android 13 em diante, e o app abre desde o 10.
 */
#include <dlfcn.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

#define META_NS 16666667ll
#define MAX_NS  200000000ll   /* acima disso e pausa ou carregamento, nao um quadro */
enum { MAXT = 32 };
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static int32_t tids[MAXT]; static int ntids, mudou;

static void *gerente, *sessao;
static void *(*p_cria)(void *, const int32_t *, size_t, int64_t);
static int (*p_relata)(void *, int64_t); static void (*p_fecha)(void *);

static int64_t agora(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000000000ll + t.tv_nsec; }

/* na propria thread: so as da cadeia do quadro entram; som e leitura ficam como o Android quiser. nome 0: a janela e o jogo */
void d3_desempenho_entra(const char *nome) {
	if (nome && strncmp(nome, "Nis3DManager", 12) && strncmp(nome, "SceGxmDisplayQ", 14)) return;
	pthread_mutex_lock(&m);
	if (ntids < MAXT) { tids[ntids++] = (int32_t)syscall(SYS_gettid); mudou = 1; }
	pthread_mutex_unlock(&m);
}
void d3_desempenho_sai(void) {   /* uma thread que acabou nao pode ficar na sessao */
	const int32_t t = (int32_t)syscall(SYS_gettid);
	pthread_mutex_lock(&m);
	for (int i = 0; i < ntids; i++) if (tids[i] == t) { tids[i] = tids[--ntids]; mudou = 1; break; }
	pthread_mutex_unlock(&m);
}

static int prepara(void) {
	const char *v = getenv("D3_ADPF");
	if (v && *v && !atoi(v)) { fprintf(stderr, "    desempenho: ADPF desligado (D3_ADPF)\n"); return 0; }
	void *(*pega)(void) = 0, *h = dlopen("libandroid.so", RTLD_NOW);
	if (h) {
		*(void **)&pega = dlsym(h, "APerformanceHint_getManager"); *(void **)&p_cria = dlsym(h, "APerformanceHint_createSession");
		*(void **)&p_relata = dlsym(h, "APerformanceHint_reportActualWorkDuration"); *(void **)&p_fecha = dlsym(h, "APerformanceHint_closeSession");
	}
	gerente = pega && p_cria && p_relata && p_fecha ? pega() : 0;
	if (!gerente) fprintf(stderr, "    desempenho: este Android nao tem ADPF\n");
	return gerente != 0;
}
static void abre_sessao(const int32_t *t, int n) {   /* refeita quando as threads mudam: setThreads so existe no Android 14 */
	static int contou = -1;
	if (sessao) { p_fecha(sessao); sessao = 0; }
	if (n) sessao = p_cria(gerente, t, (size_t)n, META_NS);
	if (contou != (sessao != 0)) { contou = sessao != 0; fprintf(stderr, "    desempenho: ADPF %s, %d threads\n", sessao ? "ligado" : "recusado pelo aparelho", n); }
}

/* no SetFrameBuf, sempre na mesma thread: fim 0 ao chegar (o quadro ficou pronto), 1 depois da espera pelo vblank */
void d3_desempenho_quadro(int fim) {
	static int64_t comeco; static int liga = -1;
	if (liga < 0) liga = prepara();
	if (!liga) return;
	if (fim) { comeco = agora(); return; }
	const int64_t levou = comeco ? agora() - comeco : 0;
	int32_t t[MAXT]; int n = 0, novo;
	pthread_mutex_lock(&m);
	novo = mudou; mudou = 0;
	if (novo) { n = ntids; memcpy(t, tids, sizeof *t * (size_t)n); }
	pthread_mutex_unlock(&m);
	if (novo) abre_sessao(t, n);
	if (sessao && levou > 0 && levou < MAX_NS) p_relata(sessao, levou);
}
