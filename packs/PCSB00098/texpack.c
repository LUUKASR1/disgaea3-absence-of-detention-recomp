/*
 * Texturas HD / Pixel Perfeito e gravacao das originais (Disgaea 3; ideia do texture_pack.h do Disgaea D2 Recomp). GPL-2.0 ou posterior.
 *
 * Pasta: RECOMP_TEXPACK_DIR, senao ../texturas (ao lado de recomp/, na biblioteca do Nativ):
 *   originais/<chave>_<L>x<A>_f<formato>_<r|c><r|c>.png   gravadas com "texture_dump" ligado
 *   hd/<chave>*.png                                       usadas no modo HD (hd_textures=1, tex_nearest=0)
 *   pixel_perfeito/<chave>*.png                           usadas no modo Pixel perfeito (tex_nearest=1; 1:1 RGBA sem IA)
 * A chave (16 digitos hexadecimais) vem do conteudo, do formato, do tamanho e da paleta: e a mesma em qualquer PC.
 * Tudo que e lento (ler, descomprimir, gerar mips, gravar) roda em threads proprias.
 */
#include "texpack.h"
#include "settings.h"
#include <dirent.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#ifdef _WIN32
#include "win32_compat.h"
#endif
#define STB_IMAGE_STATIC
#define STB_IMAGE_IMPLEMENTATION
#define STBI_ONLY_PNG
#define STBI_NO_FAILURE_STRINGS
#include "third_party/stb/stb_image.h"
#include <zlib.h>

enum { IDLE, QUEUED, READY, FAILED };
typedef struct Item { uint64_t key; char *path; int state, w, h, levels; uint8_t *px; size_t bytes; uint64_t when; } Item;
typedef struct PackList { Item *items; size_t n; } PackList;
typedef struct Job { struct Job *next; Item *it; uint8_t *rgba; int w, h; char name[96]; } Job;

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t cv = PTHREAD_COND_INITIALIZER;
static PackList pack_hd, pack_pp;
static Job *loads, **loads_end = &loads, *dumps, **dumps_end = &dumps; static int ndumps;
static size_t ready_bytes; static uint64_t tick;
static uint64_t *seen; static size_t nseen, cseen;   /* chaves ja gravadas (tabela aberta) */
static char dir[1024];

static int by_key(const void *a, const void *b) { uint64_t x = ((const Item *)a)->key, y = ((const Item *)b)->key; return x < y ? -1 : x > y; }
static int parse_key(const char *n, uint64_t *key) {
	size_t l = strlen(n); if (l < 20 || strcmp(n + l - 4, ".png")) return 0;
	uint64_t v = 0;
	for (int i = 0; i < 16; i++) { char c = n[i]; int d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1; if (d < 0) return 0; v = v << 4 | (unsigned)d; }
	*key = v; return 1;
}
static void scan_pack(const char *sub, PackList *pl) {
	char p[1100]; snprintf(p, sizeof p, "%s/%s", dir, sub); mkdir(p, 0755);
	DIR *d = opendir(p); struct dirent *f; size_t cap = 0;
	while (d && (f = readdir(d))) {
		uint64_t k; if (!parse_key(f->d_name, &k)) continue;
		if (pl->n == cap) { cap = cap ? cap * 2 : 1024; pl->items = realloc(pl->items, cap * sizeof *pl->items); }
		char full[1400]; snprintf(full, sizeof full, "%s/%s", p, f->d_name);
		pl->items[pl->n++] = (Item){ .key = k, .path = strdup(full) };
	}
	if (d) closedir(d);
	if (pl->n) qsort(pl->items, pl->n, sizeof *pl->items, by_key);
}
static int seen_add(uint64_t key) {   /* 1: nova */
	if (nseen * 2 >= cseen) {
		size_t c = cseen ? cseen * 2 : 8192; uint64_t *t = calloc(c, 8); if (!t) return 0;
		for (size_t i = 0; i < cseen; i++) if (seen[i]) { size_t j = seen[i] & (c - 1); while (t[j]) j = (j + 1) & (c - 1); t[j] = seen[i]; }
		free(seen); seen = t; cseen = c;
	}
	if (!key) key = 1;
	size_t j = key & (cseen - 1);
	while (seen[j]) { if (seen[j] == key) return 0; j = (j + 1) & (cseen - 1); }
	seen[j] = key; nseen++; return 1;
}

/* reducao 2x2 com alfa pre-multiplicado, para nao escurecer as bordas dos sprites */
static void halve(const uint8_t *s, int w, int h, uint8_t *d, int dw, int dh) {
	for (int y = 0; y < dh; y++) for (int x = 0; x < dw; x++) {
		int x0 = x * 2 < w ? x * 2 : w - 1, x1 = x * 2 + 1 < w ? x * 2 + 1 : w - 1, y0 = y * 2 < h ? y * 2 : h - 1, y1 = y * 2 + 1 < h ? y * 2 + 1 : h - 1;
		const uint8_t *p[4] = { s + 4 * ((size_t)y0 * w + x0), s + 4 * ((size_t)y0 * w + x1), s + 4 * ((size_t)y1 * w + x0), s + 4 * ((size_t)y1 * w + x1) };
		unsigned a = p[0][3] + p[1][3] + p[2][3] + p[3][3]; uint8_t *o = d + 4 * ((size_t)y * dw + x);
		for (int c = 0; c < 3; c++) o[c] = a ? (uint8_t)((p[0][c] * p[0][3] + p[1][c] * p[1][3] + p[2][c] * p[2][3] + p[3][c] * p[3][3] + a / 2) / a) : (uint8_t)((p[0][c] + p[1][c] + p[2][c] + p[3][c] + 2) / 4);
		o[3] = (uint8_t)((a + 2) / 4);
	}
}
static int load(const char *path, Item *r) {
	int w, h, n; uint8_t *px = stbi_load(path, &w, &h, &n, 4);
	if (!px) return 0;
	if (w > 8192 || h > 8192) { stbi_image_free(px); return 0; }
	size_t total = 0; int lv = 0;
	for (int a = w, b = h;; a = a > 1 ? a / 2 : 1, b = b > 1 ? b / 2 : 1) { total += (size_t)a * b * 4; lv++; if (a == 1 && b == 1) break; }
	uint8_t *all = malloc(total); if (!all) { stbi_image_free(px); return 0; }
	memcpy(all, px, (size_t)w * h * 4); stbi_image_free(px);
	uint8_t *s = all; int a = w, b = h;
	while (a > 1 || b > 1) { int na = a > 1 ? a / 2 : 1, nb = b > 1 ? b / 2 : 1; uint8_t *d = s + (size_t)a * b * 4; halve(s, a, b, d, na, nb); s = d; a = na; b = nb; }
	r->px = all; r->bytes = total; r->w = w; r->h = h; r->levels = lv; return 1;
}
static void chunk(FILE *f, const char *type, const uint8_t *d, uint32_t n) {
	uint8_t b[4] = { n >> 24, n >> 16, n >> 8, n }; fwrite(b, 1, 4, f); fwrite(type, 1, 4, f); if (n) fwrite(d, 1, n, f);
	uint32_t c = (uint32_t)crc32(0, (const Bytef *)type, 4); if (n) c = (uint32_t)crc32(c, d, n);
	uint8_t e[4] = { c >> 24, c >> 16, c >> 8, c }; fwrite(e, 1, 4, f);
}
static int write_png(const char *path, const uint8_t *px, int w, int h) {   /* RGBA8, filtro Sub */
	const size_t row = 4 * (size_t)w; uint8_t *raw = malloc((row + 1) * h); uLongf n = compressBound((uLong)((row + 1) * h)); uint8_t *z = malloc(n); FILE *f = 0; int ok = 0;
	if (raw && z) {
		for (int y = 0; y < h; y++) { uint8_t *o = raw + (row + 1) * y; const uint8_t *s = px + row * y; *o++ = 1; for (size_t i = 0; i < row; i++) o[i] = (uint8_t)(s[i] - (i >= 4 ? s[i - 4] : 0)); }
		if (compress2(z, &n, raw, (uLong)((row + 1) * h), 6) == Z_OK && (f = fopen(path, "wb"))) {
			uint8_t ih[13] = { w >> 24, w >> 16, w >> 8, w, h >> 24, h >> 16, h >> 8, h, 8, 6, 0, 0, 0 };
			fwrite("\x89PNG\r\n\x1a\n", 1, 8, f); chunk(f, "IHDR", ih, 13); chunk(f, "IDAT", z, (uint32_t)n); chunk(f, "IEND", 0, 0);
			ok = !ferror(f); if (fclose(f)) ok = 0;
		}
	}
	free(raw); free(z); return ok;
}
static Item *oldest_ready(PackList *pl, Item *skip, Item *best) {
	for (size_t i = 0; i < pl->n; i++)
		if (pl->items[i].state == READY && &pl->items[i] != skip && (!best || pl->items[i].when < best->when))
			best = &pl->items[i];
	return best;
}
static void *worker(void *arg) {
	(void)arg;
	pthread_mutex_lock(&m);
	for (;;) {
		while (!loads && !dumps) pthread_cond_wait(&cv, &m);
		Job *j;
		if (loads) { j = loads; if (!(loads = j->next)) loads_end = &loads; }
		else { j = dumps; if (!(dumps = j->next)) dumps_end = &dumps; ndumps--; }
		pthread_mutex_unlock(&m);
		if (j->it) {
			Item r = {0}; int ok = load(j->it->path, &r);
			if (!ok) fprintf(stderr, "    texturas: nao consegui ler %s\n", j->it->path);
			pthread_mutex_lock(&m);
			Item *it = j->it; it->px = r.px; it->bytes = r.bytes; it->w = r.w; it->h = r.h; it->levels = r.levels; it->state = ok ? READY : FAILED; it->when = ++tick; ready_bytes += r.bytes;
			while (ready_bytes > (512u << 20)) {   /* prontas que ninguem buscou (a textura saiu de cena): a mais antiga sai */
				Item *o = oldest_ready(&pack_pp, it, oldest_ready(&pack_hd, it, 0));
				if (!o) break;
				ready_bytes -= o->bytes; free(o->px); o->px = 0; o->state = IDLE;
			}
		} else {
			char p[1200], t[1210]; snprintf(p, sizeof p, "%s/originais/%s", dir, j->name); snprintf(t, sizeof t, "%s.tmp", p);
			if (write_png(t, j->rgba, j->w, j->h)) rename(t, p); else remove(t);
			free(j->rgba);
			pthread_mutex_lock(&m);
		}
		free(j);
	}
	return 0;
}

/* 0: originais (Vita); 1: HD (texturas/hd); 2: Pixel perfeito 1:1 (texturas/pixel_perfeito) */
static int api_enabled(void) {
	static int env_nn = -2, env_hd = -2;
	if (env_nn == -2) { const char *v = getenv("RECOMP_TEX_NEAREST"); env_nn = v ? atoi(v) != 0 : -1; }
	if (env_hd == -2) { const char *v = getenv("RECOMP_HD_TEXTURES"); env_hd = v ? atoi(v) != 0 : -1; }
	int nn = env_nn >= 0 ? env_nn : settings_int("tex_nearest", 0) != 0;
	if (nn) return pack_pp.n ? 2 : 0;
	int hd = env_hd >= 0 ? env_hd : settings_int("hd_textures", 1) != 0;
	return (hd && pack_hd.n) ? 1 : 0;
}
static Item *find(uint64_t key) {
	int mode = api_enabled();
	PackList *pl = mode == 2 ? &pack_pp : mode == 1 ? &pack_hd : 0;
	if (!pl || !pl->n) return 0;
	Item k = { .key = key };
	return bsearch(&k, pl->items, pl->n, sizeof *pl->items, by_key);
}
static int api_want(uint64_t key) {
	Item *it = find(key); if (!it) return 0;
	pthread_mutex_lock(&m);
	int ok = it->state != FAILED;
	if (it->state == IDLE) { Job *j = calloc(1, sizeof *j); if (j) { j->it = it; *loads_end = j; loads_end = &j->next; it->state = QUEUED; pthread_cond_signal(&cv); } else ok = 0; }
	pthread_mutex_unlock(&m);
	return ok;
}
static uint8_t *api_take(uint64_t key, int *w, int *h, int *levels, int *gone) {
	Item *it = find(key); uint8_t *px = 0; *gone = 0;
	if (!it) { *gone = 1; return 0; }
	pthread_mutex_lock(&m);
	int st = it->state;
	if (st == READY) { px = it->px; *w = it->w; *h = it->h; *levels = it->levels; it->px = 0; ready_bytes -= it->bytes; it->state = IDLE; }
	pthread_mutex_unlock(&m);
	if (st == FAILED) *gone = 1;
	if (st == IDLE) api_want(key);   /* outra textura igual levou a copia, ou ela foi descartada: ler de novo */
	return px;
}
static int api_dumping(uint64_t key, uint32_t addr) {
	static int e = -2; if (e == -2) { const char *v = getenv("RECOMP_TEXTURE_DUMP"); e = v ? atoi(v) != 0 : -1; }
	if (!(e >= 0 ? e : settings_int("texture_dump", 0)) || !dir[0]) return 0;
	/* um endereco que muda o tempo todo (texto desenhado pelo jogo) nao interessa: ate 12 imagens a cada 10 s */
	static struct { uint32_t addr; int n; time_t t; } rate[1024];
	unsigned k = (addr >> 6) * 2654435761u >> 22; time_t now = time(0); int ok;
	pthread_mutex_lock(&m);
	if (rate[k].addr != addr || now - rate[k].t > 10) { rate[k].addr = addr; rate[k].n = 0; rate[k].t = now; }
	ok = rate[k].n < 12 && ndumps < 512 && seen_add(key);
	if (ok) rate[k].n++;
	pthread_mutex_unlock(&m);
	return ok;
}
static void api_dump(uint64_t key, uint32_t format, int w, int h, int u_mode, int v_mode, uint8_t *rgba) {
	Job *j = calloc(1, sizeof *j); if (!j) { free(rgba); return; }
	const int ru = (u_mode & 15) < 2 || (u_mode & 15) == 4, rv = (v_mode & 15) < 2 || (v_mode & 15) == 4;   /* repete ou espelha */
	j->rgba = rgba; j->w = w; j->h = h;
	snprintf(j->name, sizeof j->name, "%016llx_%dx%d_f%02x_%c%c.png", (unsigned long long)key, w, h, format >> 24, ru ? 'r' : 'c', rv ? 'r' : 'c');
	pthread_mutex_lock(&m); *dumps_end = j; dumps_end = &j->next; ndumps++; pthread_cond_signal(&cv); pthread_mutex_unlock(&m);
}
static const TexpackApi api = { api_enabled, api_want, api_take, api_dumping, api_dump };

__attribute__((constructor)) static void texpack_start(void) {
	const char *e = getenv("RECOMP_TEXPACK_DIR"); snprintf(dir, sizeof dir, "%s", e && *e ? e : "../texturas");
	mkdir(dir, 0755);
	scan_pack("hd", &pack_hd);
	scan_pack("pixel_perfeito", &pack_pp);
	char p[1100]; snprintf(p, sizeof p, "%s/originais", dir); mkdir(p, 0755);
	DIR *d = opendir(p); struct dirent *f;
	if (d) { while ((f = readdir(d))) { uint64_t k; if (parse_key(f->d_name, &k)) seen_add(k); } closedir(d); }
	fprintf(stderr, "    texturas: %zu em HD, %zu pixel perfeito, %zu originais salvas (%s)\n", pack_hd.n, pack_pp.n, nseen, dir);
	texpack_api = &api;
	for (int i = 0; i < 3; i++) { pthread_t t; pthread_attr_t a; pthread_attr_init(&a); pthread_attr_setdetachstate(&a, PTHREAD_CREATE_DETACHED); pthread_create(&t, &a, worker, 0); pthread_attr_destroy(&a); }
}
