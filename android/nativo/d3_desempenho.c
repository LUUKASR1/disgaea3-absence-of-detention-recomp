/*
 * Desempenho no Android: evita que o quadro perca o vblank por falta de velocidade do processador. GPL-2.0 ou posterior.
 *
 * O quadro do jogo passa por varias threads em serie (principal, Nis3DManager, fila de tela, janela). Nenhuma enche um nucleo, e o
 * Android baixa a velocidade ou deixa uma delas na fila de um nucleo pequeno com um grande livre (medido no Poco X6 Pro).
 *   D3_ADPF=1        avisa ao Android a meta de 16,67 ms e quanto cada quadro levou (PerformanceHint; Android 13 ou mais novo)
 *   D3_AFINIDADE=1   essas threads so nos nucleos rapidos
 *   D3_DESEMPENHO_TESTE=1   le ../desempenho.txt ("adpf=0|1 afinidade=0|1") a cada segundo, para comparar na mesma batalha
 * As funcoes vem por dlsym: o app abre desde o Android 10.
 */
#include <dlfcn.h>
#include <pthread.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

#define META_NS 16666667ll
enum { MAXT = 32 };
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER;
static int32_t tids[MAXT]; static int ntids, mudou, liga_adpf, liga_afin, teste, afin_posta;

static void *sessao; static int adpf_estado;   /* 0: nao tentou; 1: pronto; -1: este aparelho nao tem */
static void *(*p_gerente)(void), *(*p_cria)(void *, const int32_t *, size_t, int64_t);
static int (*p_relata)(void *, int64_t); static void (*p_fecha)(void *);

static int64_t agora(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000000000ll + t.tv_nsec; }
static int env1(const char *n) { const char *v = getenv(n); return v && atoi(v) != 0; }

/* na propria thread: as da cadeia do quadro entram; as outras (som, leitura, sondagem) ficam como o Android quiser */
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

static int nucleos_rapidos(cpu_set_t *rapidos, cpu_set_t *todos) {   /* os que nao sao do grupo mais lento */
	long v[64]; int n = (int)sysconf(_SC_NPROCESSORS_CONF), q = 0; long menor = 0;
	if (n > 64) n = 64;
	static const char *const arq[] = { "cpufreq/cpuinfo_max_freq", "cpu_capacity" };
	for (int a = 0; a < 2; a++) {
		int ok = 1;
		for (int i = 0; i < n && ok; i++) {
			char p[96]; snprintf(p, sizeof p, "/sys/devices/system/cpu/cpu%d/%s", i, arq[a]);
			FILE *f = fopen(p, "r"); ok = f && fscanf(f, "%ld", &v[i]) == 1; if (f) fclose(f);
			if (ok && (!i || v[i] < menor)) menor = v[i];
		}
		if (!ok) continue;
		CPU_ZERO(rapidos); CPU_ZERO(todos); q = 0;
		for (int i = 0; i < n; i++) { CPU_SET(i, todos); if (v[i] > menor) { CPU_SET(i, rapidos); q++; } }
		if (q) return q;
	}
	return 0;
}
static void aplica_afinidade(const int32_t *t, int n, int liga) {
	static cpu_set_t rap, tod; static int q = -1;
	if (q < 0) { q = nucleos_rapidos(&rap, &tod); fprintf(stderr, "    desempenho: %d nucleos rapidos\n", q); }
	if (q < 2) return;   /* um so nao comporta a cadeia */
	int ok = 0; for (int i = 0; i < n; i++) ok += !sched_setaffinity(t[i], sizeof rap, liga ? &rap : &tod);
	fprintf(stderr, "    desempenho: afinidade %s em %d de %d threads\n", liga ? "ligada" : "desligada", ok, n);
}

static int adpf_pronto(void) {
	if (adpf_estado) return adpf_estado > 0;
	void *h = dlopen("libandroid.so", RTLD_NOW);
	if (h) {
		*(void **)&p_gerente = dlsym(h, "APerformanceHint_getManager"); *(void **)&p_cria = dlsym(h, "APerformanceHint_createSession");
		*(void **)&p_relata = dlsym(h, "APerformanceHint_reportActualWorkDuration"); *(void **)&p_fecha = dlsym(h, "APerformanceHint_closeSession");
	}
	adpf_estado = p_gerente && p_cria && p_relata && p_fecha && p_gerente() ? 1 : -1;
	if (adpf_estado < 0) fprintf(stderr, "    desempenho: este Android nao tem PerformanceHint\n");
	return adpf_estado > 0;
}
static void abre_sessao(const int32_t *t, int n) {   /* refeita quando as threads mudam: setThreads so existe no Android 14 */
	if (sessao) { p_fecha(sessao); sessao = 0; }
	if (!n || !adpf_pronto()) return;
	sessao = p_cria(p_gerente(), t, (size_t)n, META_NS);
	fprintf(stderr, "    desempenho: ADPF %s com %d threads\n", sessao ? "ligado" : "recusado pelo aparelho", n);
}

static void le_teste(void) {
	FILE *f = fopen("../desempenho.txt", "r"); if (!f) return;
	int a, b; const int n = fscanf(f, "adpf=%d afinidade=%d", &a, &b); fclose(f);
	if (n != 2) return;
	a = a != 0; b = b != 0;
	if (a != liga_adpf || b != liga_afin) { liga_adpf = a; liga_afin = b; mudou = 1; fprintf(stderr, "    desempenho: teste adpf=%d afinidade=%d\n", a, b); }
}

/* no SetFrameBuf, sempre na mesma thread: fim 0 ao chegar (o quadro ficou pronto), 1 depois da espera pelo vblank */
void d3_desempenho_quadro(int fim) {
	static int64_t comeco; static int iniciado; static unsigned quadros;
	if (!iniciado) {
		iniciado = 1; liga_adpf = env1("D3_ADPF"); liga_afin = env1("D3_AFINIDADE"); teste = env1("D3_DESEMPENHO_TESTE");
		if (liga_adpf || liga_afin || teste) fprintf(stderr, "    desempenho: adpf=%d afinidade=%d teste=%d\n", liga_adpf, liga_afin, teste);
	}
	if (fim) { comeco = agora(); return; }
	if (teste && ++quadros % 60 == 0) le_teste();
	if (!liga_adpf && !liga_afin && !sessao && !afin_posta) return;
	int32_t t[MAXT]; int n = 0, novo;
	pthread_mutex_lock(&m);
	novo = mudou; mudou = 0;
	if (novo) { n = ntids; memcpy(t, tids, sizeof *t * (size_t)n); }
	pthread_mutex_unlock(&m);
	if (novo) {
		if (liga_afin || afin_posta) { aplica_afinidade(t, n, liga_afin); afin_posta = liga_afin; }
		abre_sessao(t, liga_adpf ? n : 0);
	}
	const int64_t levou = comeco ? agora() - comeco : 0;
	if (sessao && levou > 0 && levou < 200000000ll) p_relata(sessao, levou);   /* pausa e carregamento nao contam */
}
