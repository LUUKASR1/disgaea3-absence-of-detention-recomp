/*
 * Entrada do Disgaea 3 no Android: o que o launcher do Windows faz antes de abrir o game_host.exe (pasta de trabalho, registro
 * da sessao, variaveis do jogo), e entao o main() do Nativ, sem mudanca. GPL-2.0 ou posterior.
 *
 * Pasta do app (Android/data/br.disgaea3.port/files), a mesma arrumacao da biblioteca do Nativ no PC:
 *   app0/  recomp/ (pasta de trabalho: *.img, settings.ini, fs/, session.log)  texturas/  traducao/
 *   env.txt (opcional): uma VARIAVEL=valor por linha, para diagnostico
 * A versao americana (libmain_us.so, D3_TITULO PCSE00022) tem a mesma arrumacao dentro de PCSE00022/; so texturas/ e a das duas.
 */
#include <SDL3/SDL.h>
#include <android/log.h>
#include <fcntl.h>
#include <jni.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

int nativ_main(int argc, char **argv);   /* runtime/core/main.c, compilado com -Dmain=nativ_main */
const char *d3_jogo_abre(const char *caminho, char *erro, size_t n);   /* d3_jogo.c */
void texpack_start(void);                /* packs/PCSB00098/texpack.c: no PC, um construtor (ver AJUSTES em construir_apk.py) */

#ifdef D3_US
#define D3_PASTA "/" D3_TITULO
#else
#define D3_PASTA ""
#endif

static int log_file = -1, log_rd = -1;
static void *log_pump(void *arg) {   /* stderr: para session.log e, linha a linha, para o logcat */
	(void)arg; char b[4096], line[1024]; size_t n = 0; ssize_t r;
	while ((r = read(log_rd, b, sizeof b)) > 0) {
		if (log_file >= 0) (void)!write(log_file, b, (size_t)r);
		for (ssize_t i = 0; i < r; i++) {
			if (b[i] != '\n' && n < sizeof line - 1) { line[n++] = b[i]; continue; }
			line[n] = 0; if (n) __android_log_write(ANDROID_LOG_INFO, "Disgaea3", line); n = 0;
		}
	}
	return 0;
}
static void log_start(void) {
	rename("session.log", "session.prev.log");
	log_file = open("session.log", O_CREAT | O_WRONLY | O_TRUNC | O_APPEND, 0644);
	int p[2]; pthread_t t;
	if (pipe(p)) return;
	log_rd = p[0]; dup2(p[1], 2); dup2(p[1], 1); close(p[1]);
	setvbuf(stderr, 0, _IOLBF, 1024); setvbuf(stdout, 0, _IOLBF, 1024);
	if (!pthread_create(&t, 0, log_pump, 0)) pthread_detach(t);
}

static int fail(const char *what, const char *dir) {
	char m[1200];
	snprintf(m, sizeof m, "%s\n\nPasta do jogo:\n%s\n\nAbra o app de novo e instale em Dados do jogo.\n\nGame data missing: open the app again and install it from Game data.", what, dir);
	__android_log_write(ANDROID_LOG_ERROR, "Disgaea3", m);
	SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_ERROR, "Disgaea 3", m, 0);
	return 1;
}

static void env_file(const char *path) {
	FILE *f = fopen(path, "r"); char l[1024]; if (!f) return;
	while (fgets(l, sizeof l, f)) {
		l[strcspn(l, "\r\n")] = 0;
		char *eq = strchr(l, '='); if (*l == '#' || !eq || eq == l) continue;
		*eq = 0; setenv(l, eq + 1, 1);
	}
	fclose(f);
}
static void first_file(const char *path, const char *text) {   /* so quando ainda nao existe */
	if (!access(path, F_OK)) return;
	FILE *f = fopen(path, "w"); if (f) { fputs(text, f); fclose(f); }
}

/* As configuracoes, antes de o runtime as ler: a do jogo primeiro, depois a compartilhada (runtime/core/settings.h) */
#define INI_JOGO "settings.ini"
#define INI_TODOS "../settings_shared.ini"
static int le_ini(const char *path, const char *chave, char *v, size_t n) {
	FILE *f = fopen(path, "r"); char l[256]; int achou = 0; if (!f) return 0;
	while (fgets(l, sizeof l, f)) {
		char *k = l + strspn(l, " \t"), *eq = strchr(k, '='); if (*k == '#' || *k == ';' || !eq) continue;
		*eq = 0; k[strcspn(k, " \t")] = 0; if (strcmp(k, chave)) continue;
		char *x = eq + 1 + strspn(eq + 1, " \t"); x[strcspn(x, " \t\r\n")] = 0;
		snprintf(v, n, "%s", x); achou = 1;   /* repetida: vale a ultima, como no runtime */
	}
	fclose(f); return achou;
}
static const char *config(const char *chave, const char *padrao, char *v, size_t n) {
	if (!le_ini(INI_JOGO, chave, v, n) && !le_ini(INI_TODOS, chave, v, n)) snprintf(v, n, "%s", padrao);
	return v;
}
/* Sem valor salvo o runtime usa anisotropia 16x, que custa GPU no celular. Falta em quem atualizou de antes da 1.6.2 e
 * quando o launcher cria o settings.ini. Quem escolheu um valor continua com ele */
static void anisotropia_padrao(void) {
	char v[32]; if (le_ini(INI_JOGO, "anisotropy", v, sizeof v) || le_ini(INI_TODOS, "anisotropy", v, sizeof v)) return;
	FILE *f = fopen(INI_JOGO, "a+"); if (!f) return;
	int fim = '\n'; if (!fseek(f, -1, SEEK_END)) fim = fgetc(f);
	fseek(f, 0, SEEK_END); fprintf(f, "%sanisotropy = 0\n", fim == '\n' ? "" : "\n"); fclose(f);
}
static void registra_config(void) {
	char p[32], a[32]; const char *ep = getenv("RECOMP_ASPECT"), *ea = getenv("RECOMP_ANISO");   /* env.txt vence os arquivos */
	fprintf(stderr, "android: versao %s, jogo %s, proporcao %s, anisotropia %s\n", D3_VERSAO, D3_TITULO,
		ep ? ep : config("aspect_ratio", "native", p, sizeof p), ea ? ea : config("anisotropy", "16", a, sizeof a));
}

/* Estado de pausa (Android onPause / retorno ao launcher): evita DestroySurfaceKHR em ANativeWindow ja destruida. */
static atomic_int d3_pausado = 0, d3_gpu_iniciada = 0, d3_gpu_liberada = 0;
int d3_android_pausado(void) { return atomic_load(&d3_pausado); }
void d3_android_gpu_iniciada(int v) { atomic_store(&d3_gpu_iniciada, v); }
void d3_android_gpu_estado(int liberada) { atomic_store(&d3_gpu_liberada, liberada); }
extern void d3_window_solta_gpu(void);

JNIEXPORT void JNICALL Java_br_disgaea3_port_Disgaea3Activity_d3Pausa(JNIEnv *e, jclass c, jboolean p) {
	(void)e; (void)c;
	if (p) {
		atomic_store(&d3_pausado, 1);
		if (atomic_load(&d3_gpu_iniciada)) {
			for (int i = 0; i < 1500 && !atomic_load(&d3_gpu_liberada); i++) usleep(1000);
		}
	} else {
		atomic_store(&d3_pausado, 0);
	}
}

/* Ao sair do jogo (atexit), ou ao abrir o launcher pelo botao menu/Select+Start/Voltar (sem overlay ImGui duplicado, igual ao D2). */
static void back_to_launcher_ex(int em_jogo) {
	JNIEnv *e = (JNIEnv *)SDL_GetAndroidJNIEnv(); jobject a = (jobject)SDL_GetAndroidActivity(); if (!e || !a) return;
	jmethodID m = (*e)->GetMethodID(e, (*e)->GetObjectClass(e, a), "voltaAoLauncher", em_jogo ? "(Z)V" : "()V");
	if (m) {
		if (em_jogo) (*e)->CallVoidMethod(e, a, m, (jboolean)1);
		else (*e)->CallVoidMethod(e, a, m);
	}
	if ((*e)->ExceptionCheck(e)) { (*e)->ExceptionDescribe(e); (*e)->ExceptionClear(e); }
}
static void back_to_launcher(void) { back_to_launcher_ex(0); }
/* Opcoes > Jogo > Sair do jogo: o launcher vem para a frente sabendo que o jogo terminou (sem a marca em_jogo), e este processo acaba */
void d3_sai_do_jogo(void) {
	extern void host_summary(const char *why);
	back_to_launcher_ex(0); SDL_Delay(400);
	host_summary("window closed"); fflush(NULL); _exit(0);
}
void d3_abre_launcher(void) {
	atomic_store(&d3_pausado, 1);
	d3_window_solta_gpu();
	back_to_launcher_ex(1);
}

__attribute__((visibility("default"))) int SDL_main(int argc, char **argv) {
	(void)argc; (void)argv;
	atexit(back_to_launcher);
	const char *root = SDL_GetAndroidExternalStoragePath();
	if (!root) root = SDL_GetAndroidInternalStoragePath();
	char dir[1024], p[1200]; snprintf(dir, sizeof dir, "%s" D3_PASTA, root ? root : "."); mkdir(dir, 0775);
	snprintf(p, sizeof p, "%s/recomp", dir); mkdir(p, 0775);
	SDL_SetHint(SDL_HINT_ANDROID_TRAP_BACK_BUTTON, "1");   /* Voltar nao fecha o jogo no meio de uma batalha */
	if (chdir(p)) return fail("Nao consegui abrir a pasta do jogo.", dir);
	log_start();
	mkdir("fs", 0775); mkdir("captures", 0775);
	first_file("fs/app0.link", "../../app0\n");
	/* Padroes do aparelho: tela cheia, 2x (1920x1088), sem filtro (e sem anisotropia, logo abaixo) para 60 fps cravados. */
	first_file("settings.ini", "fullscreen = 1\nrender_scale = 2\ngame_language = english_us\nui_lang = pt-BR\ngame_text = pt-BR\nhd_textures = 1\nskip_movies = 0\nd3_filter = 0\ntouch_intro_shown = 1\n");
	anisotropia_padrao();

	char mods[] = D3_MODULES, list[1024] = ""; size_t n = 0; char missing[128] = "";
	if (access("game.img", R_OK)) snprintf(missing, sizeof missing, "Falta recomp/game.img.");
	for (char *s = 0, *m = strtok_r(mods, " ", &s); m; m = strtok_r(0, " ", &s)) {
		n += (size_t)snprintf(list + n, sizeof list - n, "%s%s.img", n ? "," : "", m);
		snprintf(p, sizeof p, "%s.img", m);
		if (!*missing && access(p, R_OK)) snprintf(missing, sizeof missing, "Falta recomp/%s.", p);
	}
	if (!*missing && access("../app0/Data/START.dat", R_OK)) snprintf(missing, sizeof missing, "Falta app0/Data/START.dat.");
	if (*missing) return fail(missing, dir);

	/* as mesmas do launcher (iniciar.py, game_env); a RUN_ENV do pack ja vai embutida em main.c. HITCH_LOG 0: com ele cada quadro
	 * do video de abertura vai para o registro */
	static const char *const env[][2] = { { "RECOMP_TITLE", D3_TITULO }, { "RECOMP_GAME_NAME", "Disgaea 3" }, { "RECOMP_LOG", "0" }, { "RECOMP_HITCH_LOG", "0" },
		{ "RECOMP_GAME_LANGUAGES", "english_us" }, { "RECOMP_GAME_LANGUAGE", "english_us" }, { "RECOMP_SETTINGS_SHARED", "../settings_shared.ini" } };
	for (size_t i = 0; i < sizeof env / sizeof *env; i++) setenv(env[i][0], env[i][1], 1);
	setenv("RECOMP_MODULES", list, 1);
#ifdef D3_US
	setenv("RECOMP_TEXPACK_DIR", "../../texturas", 1);   /* os packs sao os mesmos (1 GB): uma copia para as duas versoes */
#endif
	env_file("../env.txt");
	registra_config();
	texpack_start();   /* depois da pasta de trabalho e das variaveis */

	/* o codigo do jogo, montado neste aparelho: por ultimo, quando o runtime ja tem o que os construtores dele usam */
	char why[600]; const char *in = SDL_GetAndroidInternalStoragePath();
	snprintf(p, sizeof p, "%s" D3_PASTA "/jogo/libjogo.so", in ? in : ".");
	const char *entry = d3_jogo_abre(p, why, sizeof why);
	if (!entry) { fprintf(stderr, "libjogo.so: %s\n", why); return fail("O programa do jogo ainda nao foi montado, ou nao abriu.", why); }

	char *av[] = { "game_host", "game.img", (char *)entry, "100000000000", 0 };
	exit(nativ_main(4, av));
}
