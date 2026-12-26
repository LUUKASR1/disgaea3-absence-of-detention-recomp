/*
 * Texturas HD / Pixel Perfeito e gravacao das originais (Disgaea 3; ideia do texture_pack.h do Disgaea D2 Recomp). GPL-2.0 ou posterior.
 *
 * Pasta: RECOMP_TEXPACK_DIR, senao ../texturas (ao lado de recomp/, na biblioteca do Nativ):
 *   originais/<chave>_<L>x<A>_f<formato>_<r|c><r|c>.png   gravadas com "texture_dump" ligado
 *   hd/<chave>*.png                                       usadas no modo HD (hd_textures=1, tex_nearest=0)
 *   pixel_perfeito/<chave>*.png                           usadas no modo Pixel perfeito (tex_nearest=1; 1:1 RGBA sem IA)
 *   hd_antigas/<chave>*.png                               opcional: usadas no modo HD so quando o pack do Vita3K nao tem par
 *   vita3k/<assinatura>.png                              pack de texturas do Vita3K, achado pela mesma assinatura que ele calcula
 * A chave (16 digitos hexadecimais) vem do conteudo, do formato, do tamanho e da paleta: e a mesma em qualquer PC.
 * Pack do Vita3K: so entra a imagem feita para aquela textura e aquela paleta (v3k_hash). Casar por semelhanca punha a cor
 * de outra variante do mesmo desenho; quem nao tem imagem no pack fica com a original (ou a de hd_antigas).
 * Tudo que e lento (ler, descomprimir, gerar mips, gravar) roda em threads proprias.
 */
#include "texpack.h"
#include "gfx.h"
#include "rt.h"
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
#define XXH_INLINE_ALL
#include "xxhash.h"
#include "d3_botoes.h"

enum { IDLE, QUEUED, READY, FAILED };
typedef struct Item { uint64_t key; char *path; int state, w, h, levels; uint8_t *px; size_t bytes; uint64_t when; } Item;
typedef struct PackList { Item *items; size_t n; } PackList;
typedef struct Job { struct Job *next; Item *it; uint8_t *rgba; int w, h; char name[96]; } Job;
typedef struct V3kEntry { uint64_t key; char *path; } V3kEntry;
typedef struct KeySet { uint64_t *t; size_t n, c; } KeySet;
typedef struct MatchSlot { uint64_t key; Item *it; } MatchSlot;

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t cv = PTHREAD_COND_INITIALIZER;
static PackList pack_hd, pack_pp, pack_old;
static Job *loads, **loads_end = &loads, *dumps, **dumps_end = &dumps; static int ndumps;
static size_t ready_bytes; static uint64_t tick;
static KeySet seen_set, miss_set;   /* miss_set: ja procuradas no pack do Vita3K, sem imagem */
static MatchSlot *match_ht; static size_t match_n, match_c;
static Item **match_list; static size_t match_list_n, match_list_c;
static V3kEntry *v3k; static size_t v3k_n;
static char dir[1024];

static int by_key(const void *a, const void *b) { uint64_t x = ((const Item *)a)->key, y = ((const Item *)b)->key; return x < y ? -1 : x > y; }
static int parse_hex16(const char *n, uint64_t *key) {   /* maiusculas ou minusculas: o Vita3K grava em maiusculas */
	uint64_t v = 0;
	for (int i = 0; i < 16; i++) {
		char c = n[i];
		int d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
		if (d < 0) return 0;
		v = v << 4 | (unsigned)d;
	}
	*key = v; return 1;
}
static int parse_key(const char *n, uint64_t *key) {
	size_t l = strlen(n); if (l < 20 || strcmp(n + l - 4, ".png")) return 0;
	uint64_t v = 0;
	for (int i = 0; i < 16; i++) { char c = n[i]; int d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1; if (d < 0) return 0; v = v << 4 | (unsigned)d; }
	*key = v; return 1;
}
static int set_has(const KeySet *s, uint64_t key) {
	if (!s->c) return 0;
	if (!key) key = 1;
	size_t j = key & (s->c - 1);
	while (s->t[j]) { if (s->t[j] == key) return 1; j = (j + 1) & (s->c - 1); }
	return 0;
}
static int set_add(KeySet *s, uint64_t key) {   /* 1: nova */
	if (s->n * 2 >= s->c) {
		size_t c = s->c ? s->c * 2 : 8192; uint64_t *t = calloc(c, 8); if (!t) return 0;
		for (size_t i = 0; i < s->c; i++) if (s->t[i]) { size_t j = s->t[i] & (c - 1); while (t[j]) j = (j + 1) & (c - 1); t[j] = s->t[i]; }
		free(s->t); s->t = t; s->c = c;
	}
	if (!key) key = 1;
	size_t j = key & (s->c - 1);
	while (s->t[j]) { if (s->t[j] == key) return 0; j = (j + 1) & (s->c - 1); }
	s->t[j] = key; s->n++; return 1;
}
static Item *match_find_locked(uint64_t key) {
	if (!match_c) return 0;
	uint64_t k = key ? key : 1;
	size_t j = k & (match_c - 1);
	while (match_ht[j].it) { if (match_ht[j].key == k) return match_ht[j].it; j = (j + 1) & (match_c - 1); }
	return 0;
}
static Item *match_add_locked(uint64_t key, const char *path) {
	Item *ex = match_find_locked(key);
	if (ex) return ex;
	if (match_n * 2 >= match_c) {
		size_t c = match_c ? match_c * 2 : 1024;
		MatchSlot *t = calloc(c, sizeof *t);
		if (!t) return 0;
		for (size_t i = 0; i < match_c; i++) if (match_ht[i].it) {
			size_t j = match_ht[i].key & (c - 1);
			while (t[j].it) j = (j + 1) & (c - 1);
			t[j] = match_ht[i];
		}
		free(match_ht); match_ht = t; match_c = c;
	}
	if (match_list_n == match_list_c) {
		size_t c = match_list_c ? match_list_c * 2 : 256;
		Item **l = realloc(match_list, c * sizeof *l);
		if (!l) return 0;
		match_list = l; match_list_c = c;
	}
	Item *it = calloc(1, sizeof *it);
	if (!it) return 0;
	it->key = key;
	it->path = path ? strdup(path) : 0;
	uint64_t k = key ? key : 1;
	size_t j = k & (match_c - 1);
	while (match_ht[j].it) j = (j + 1) & (match_c - 1);
	match_ht[j].key = k; match_ht[j].it = it; match_n++;
	match_list[match_list_n++] = it;
	return it;
}

static Item *old_find(uint64_t key) { Item k = { .key = key }; return pack_old.n ? bsearch(&k, pack_old.items, pack_old.n, sizeof k, by_key) : 0; }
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

static int v3k_by_key(const void *a, const void *b) { uint64_t x = ((const V3kEntry *)a)->key, y = ((const V3kEntry *)b)->key; return x < y ? -1 : x > y; }
static const V3kEntry *v3k_find(uint64_t key) { V3kEntry k = { .key = key }; return v3k_n ? bsearch(&k, v3k, v3k_n, sizeof k, v3k_by_key) : 0; }
#include "v3k_iguais.h"
static void load_v3k(void) {
	char p[1100]; snprintf(p, sizeof p, "%s/vita3k", dir);
	DIR *d = opendir(p); if (!d) return;
	size_t cap = 0; struct dirent *f;
	while ((f = readdir(d))) {
		uint64_t k; size_t l = strlen(f->d_name);
		if (l < 20 || strcasecmp(f->d_name + l - 4, ".png") || !parse_hex16(f->d_name, &k)) continue;
		if (v3k_n == cap) { cap = cap ? cap * 2 : 4096; v3k = realloc(v3k, cap * sizeof *v3k); }
		char full[1400]; snprintf(full, sizeof full, "%s/%s", p, f->d_name);
		v3k[v3k_n++] = (V3kEntry){ k, strdup(full) };
	}
	closedir(d);
	if (!v3k_n) return;
	qsort(v3k, v3k_n, sizeof *v3k, v3k_by_key);
	enum { NIG = sizeof v3k_iguais / sizeof *v3k_iguais }; V3kEntry mais[NIG]; size_t n = 0;
	for (size_t i = 0; i < NIG; i++) { const V3kEntry *e; if (!v3k_find(v3k_iguais[i][0]) && (e = v3k_find(v3k_iguais[i][1]))) mais[n++] = (V3kEntry){ v3k_iguais[i][0], strdup(e->path) }; }
	if (!n) return;
	v3k = realloc(v3k, (v3k_n + n) * sizeof *v3k); memcpy(v3k + v3k_n, mais, n * sizeof *mais); v3k_n += n;
	qsort(v3k, v3k_n, sizeof *v3k, v3k_by_key);
}

/*
 * A assinatura do Vita3K (renderer/src/texture/cache.cpp, hash_texture_nostride): XXH3 dos pixels do primeiro nivel, sem o
 * que sobra de cada linha, bloco ou ladrilho; XOR a XXH3 da paleta; XOR largura << 16 | altura | gama << 32 | troca << 33.
 */
static void hash_swizzled(XXH3_state_t *s, const uint8_t *d, uint32_t w, uint32_t h, uint32_t tw, uint32_t th, uint32_t size) {
	if (w >= tw && h >= th) { XXH3_64bits_update(s, d, size); return; }
	const uint32_t bw = tw / 2, bh = th / 2, q = size / 4;
	hash_swizzled(s, d, w, h, bw, bh, q);
	if (h > bh) hash_swizzled(s, d + q, w, h - bh, bw, bh, q);
	if (w > bw) hash_swizzled(s, d + 2 * q, w - bw, h, bw, bh, q);
	if (h > bh && w > bw) hash_swizzled(s, d + 3 * q, w - bw, h - bh, bw, bh, q);
}
static void hash_tiled(XXH3_state_t *s, const uint8_t *d, uint32_t w, uint32_t h, uint32_t bh, uint32_t bpp) {
	const uint32_t tile = 32 * 32 * bpp / 8, row = 32 * bh * bpp / 8;
	for (uint32_t y = 0; y < h; y += 32) for (uint32_t x = 0; x < w; x += 32, d += tile) {
		const uint32_t uw = w - x < 32 ? w - x : 32, uh = h - y < 32 ? h - y : 32;
		if (uw == 32) XXH3_64bits_update(s, d, 32 * uh * bpp / 8);
		else for (uint32_t l = 0; l < uh / bh; l++) XXH3_64bits_update(s, d + l * row, uw * bh * bpp / 8);
	}
}
static uint32_t pow2_up(uint32_t v) { uint32_t p = 1; while (p < v) p <<= 1; return p; }
static int v3k_hash(const GfxTexture *t, uint64_t *out) {
	uint32_t bw = 1, bh = 1, bpp;
	const uint32_t base = (t->format >> 24) & 0x9f, layout = (t->u_mode >> 4) & 3, stride = t->format & 0xfff;
	switch (base) {
	case 0x80: case 0x81: case 0x82: case 0x83: return 0;   /* PVRT: este jogo nao usa */
	case 0x85: bw = bh = 4; bpp = 4; break;                 /* UBC1 */
	case 0x86: case 0x87: bw = bh = 4; bpp = 8; break;      /* UBC2, UBC3 */
	case 0x94: bw = 2; bpp = 4; break;                      /* P4 */
	case 0x95: bpp = 8; break;                              /* P8 */
	default: bpp = (uint32_t)gfx_texture_bpp(t) * 8;
	}
	if (!bpp || layout == 3 || !t->data) return 0;   /* (cubos nao entram num pack) */
	const uint32_t w = (t->width + bw - 1) / bw * bw, h = (t->height + bh - 1) / bh * bh;
	const uint8_t *d = G(t->data);
	uint64_t k = (uint64_t)w << 16 | h | (uint64_t)(GFX_TEX_GAMMA(t->format) != 0) << 32 | (uint64_t)((t->format >> 12) & 7) << 33;
	if (base == 0x94 || base == 0x95) { if (!t->palette) return 0; k ^= XXH3_64bits(G(t->palette), base == 0x94 ? 64 : 1024); }
	XXH3_state_t s; XXH3_INITSTATE(&s); XXH3_64bits_reset(&s);
	if (layout == 0) {
		const uint32_t px = stride ? stride : (w + 7) & ~7u, line = w * bh * bpp / 8, step = px * bh * bpp / 8;
		for (uint32_t y = 0; y < h / bh; y++, d += step) XXH3_64bits_update(&s, d, line);
	} else if (layout == 1) {
		const uint32_t tw = pow2_up(w), th = pow2_up(h);
		if (tw == w && th == h) XXH3_64bits_update(&s, d, w * h / 8 * bpp);
		else hash_swizzled(&s, d, w, h, tw, th, tw * th / 8 * bpp);
	} else hash_tiled(&s, d, w, h, bh, bpp);
	*out = k ^ XXH3_64bits_digest(&s); return 1;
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
static int mips(uint8_t *px, int w, int h, Item *r) {   /* px e do chamador */
	size_t total = 0; int lv = 0;
	for (int a = w, b = h;; a = a > 1 ? a / 2 : 1, b = b > 1 ? b / 2 : 1) { total += (size_t)a * b * 4; lv++; if (a == 1 && b == 1) break; }
	uint8_t *all = malloc(total); if (!all) return 0;
	memcpy(all, px, (size_t)w * h * 4);
	uint8_t *s = all; int a = w, b = h;
	while (a > 1 || b > 1) { int na = a > 1 ? a / 2 : 1, nb = b > 1 ? b / 2 : 1; uint8_t *d = s + (size_t)a * b * 4; halve(s, a, b, d, na, nb); s = d; a = na; b = nb; }
	r->px = all; r->bytes = total; r->w = w; r->h = h; r->levels = lv; return 1;
}
static int load(const char *path, Item *r) {
	int w, h, n; uint8_t *px = stbi_load(path, &w, &h, &n, 4);
	if (!px) return 0;
	if (w > 8192 || h > 8192) { stbi_image_free(px); return 0; }
	const int ok = mips(px, w, h, r); stbi_image_free(px); return ok;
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
static Item *oldest_ready_matches(Item *skip, Item *best) {
	for (size_t i = 0; i < match_list_n; i++)
		if (match_list[i]->state == READY && match_list[i] != skip && (!best || match_list[i]->when < best->when))
			best = match_list[i];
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
				Item *o = oldest_ready(&pack_pp, it, oldest_ready(&pack_hd, it, oldest_ready(&pack_old, it, oldest_ready_matches(it, 0))));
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

/* 0: originais (Vita); 1: HD (texturas/hd + vita3k); 2: Pixel perfeito 1:1 (texturas/pixel_perfeito) */
static Item folha_it; static int folha_liga;   /* a folha de botoes pronta para a placa (folha, abaixo); so a thread de desenho usa */
static int api_enabled(void) {
	if (folha_liga) return 1;
	static int env_nn = -2, env_hd = -2;
	if (env_nn == -2) { const char *v = getenv("RECOMP_TEX_NEAREST"); env_nn = v ? atoi(v) != 0 : -1; }
	if (env_hd == -2) { const char *v = getenv("RECOMP_HD_TEXTURES"); env_hd = v ? atoi(v) != 0 : -1; }
	int nn = env_nn >= 0 ? env_nn : settings_int("tex_nearest", 0) != 0;
	if (nn) return pack_pp.n ? 2 : 0;
	int hd = env_hd >= 0 ? env_hd : settings_int("hd_textures", 1) != 0;
	return (hd && (pack_hd.n || v3k_n)) ? 1 : 0;
}
static Item *find_locked(int mode, uint64_t key) {
	PackList *pl = mode == 2 ? &pack_pp : mode == 1 ? &pack_hd : 0;
	if (pl && pl->n) {
		Item k = { .key = key };
		Item *it = bsearch(&k, pl->items, pl->n, sizeof *pl->items, by_key);
		if (it) return it;
	}
	if (mode != 1) return 0;
	Item *it = match_find_locked(key), *o;
	if ((!it || it->state == FAILED) && (o = old_find(key))) return o;   /* sem imagem no pack: a antiga, se houver */
	return it;
}
static int api_want(uint64_t key) {
	int mode = api_enabled();
	if (!mode) return 0;
	pthread_mutex_lock(&m);
	Item *it = find_locked(mode, key);
	int ok = it && it->state != FAILED;
	if (ok && it->state == IDLE) { Job *j = calloc(1, sizeof *j); if (j) { j->it = it; *loads_end = j; loads_end = &j->next; it->state = QUEUED; pthread_cond_signal(&cv); } else ok = 0; }
	pthread_mutex_unlock(&m);
	return ok;
}
static uint8_t *api_take(uint64_t key, int *w, int *h, int *levels, int *gone) {
	if (folha_liga) { uint8_t *p = folha_it.px; folha_it.px = 0; *gone = !p; *w = folha_it.w; *h = folha_it.h; *levels = folha_it.levels; return p; }
	int mode = api_enabled();
	uint8_t *px = 0; *gone = 0;
	if (!mode) { *gone = 1; return 0; }
	pthread_mutex_lock(&m);
	Item *it = find_locked(mode, key);
	if (!it) { pthread_mutex_unlock(&m); *gone = 1; return 0; }
	int st = it->state;
	if (st == READY) { px = it->px; *w = it->w; *h = it->h; *levels = it->levels; it->px = 0; ready_bytes -= it->bytes; it->state = IDLE; }
	else if (st == IDLE && it->path) {
		Job *j = calloc(1, sizeof *j);
		if (j) { j->it = it; *loads_end = j; loads_end = &j->next; it->state = QUEUED; pthread_cond_signal(&cv); }
	}
	pthread_mutex_unlock(&m);
	if (st == FAILED) *gone = 1;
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
	ok = rate[k].n < 12 && ndumps < 512 && set_add(&seen_set, key);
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
/* antes de cada envio da textura para a placa: procura a imagem dela no pack do Vita3K, uma vez por conteudo */
static void api_ident(uint64_t key, const void *tp) {
	const GfxTexture *t = tp; if (!v3k_n || api_enabled() != 1) return;
	pthread_mutex_lock(&m);
	Item k = { .key = key };
	const int done = match_find_locked(key) || set_has(&miss_set, key) || (pack_hd.n && bsearch(&k, pack_hd.items, pack_hd.n, sizeof k, by_key));
	pthread_mutex_unlock(&m);
	if (done) return;
	uint64_t vk = 0; const V3kEntry *e = v3k_hash(t, &vk) ? v3k_find(vk) : 0;
	static int trace = -1; if (trace < 0) trace = getenv("RECOMP_TEXPACK_TRACE") != 0;
	if (trace) fprintf(stderr, "texpack %016llx %016llx %s %ux%u f%08x l%d\n", (unsigned long long)key, (unsigned long long)vk, e ? "sim" : "nao", t->width, t->height, t->format, (t->u_mode >> 4) & 3);
	pthread_mutex_lock(&m);
	if (e) match_add_locked(key, e->path); else set_add(&miss_set, key);
	pthread_mutex_unlock(&m);
}
/* a folha de botoes do jogo com os do aparelho em uso (d3_botoes.c), por cima da imagem do pack ou da original ampliada */
extern int (*texpack_folha)(int, uint64_t, const void *);   /* gfx_gpu.c */
static int folha(int op, uint64_t key, const void *tp) {
	static uint8_t *base; static int lado, de = -1;
	if (op == 0) return key == D3B_FOLHA ? d3_botoes_rev() : -1;
	if (op == 2) { folha_liga = 0; free(folha_it.px); folha_it.px = 0; return 0; }
	const int mode = api_enabled(); const char *path = 0;
	if (mode) { pthread_mutex_lock(&m); Item *it = find_locked(mode, key); if (it) path = it->path; pthread_mutex_unlock(&m); }
	const int qual = path ? mode : 0;
	if (qual != de) {
		int w = 0, h = 0, n; uint8_t *px = path ? stbi_load(path, &w, &h, &n, 4) : 0;
		if (px && (w != h || w < 512 || w > 4096)) { stbi_image_free(px); px = 0; }
		free(base); base = 0; de = qual;
		if (px) { if ((base = malloc((size_t)w * w * 4))) memcpy(base, px, (size_t)w * w * 4); lado = w; stbi_image_free(px); }
		else {
			uint8_t o[256 * 256 * 4]; GfxTexture l0; gfx_texture_level(tp, 0, &l0); if (l0.width != 256 || l0.height != 256) return 0;
			gfx_decode_texture_rgba8(&l0, o); lado = 1024; base = malloc((size_t)lado * lado * 4);
			if (base) for (int y = 0; y < lado; y++) for (int x = 0; x < lado; x++) memcpy(base + 4 * ((size_t)y * lado + x), o + 4 * ((y / 4) * 256 + x / 4), 4);
		}
	}
	if (!base) return 0;
	uint8_t *px = malloc((size_t)lado * lado * 4); if (!px) return 0;
	memcpy(px, base, (size_t)lado * lado * 4); d3_botoes_desenha(px, lado);
	const int ok = mips(px, lado, lado, &folha_it); free(px); folha_liga = ok; return ok;
}
static const TexpackApi api = { api_enabled, api_want, api_take, api_dumping, api_dump, api_ident };

__attribute__((constructor)) static void texpack_start(void) {
	const char *e = getenv("RECOMP_TEXPACK_DIR"); snprintf(dir, sizeof dir, "%s", e && *e ? e : "../texturas");
	mkdir(dir, 0755);
	scan_pack("hd", &pack_hd);
	scan_pack("pixel_perfeito", &pack_pp);
	load_v3k();
	char p[1100]; struct stat st; snprintf(p, sizeof p, "%s/hd_antigas", dir); if (v3k_n && !stat(p, &st)) scan_pack("hd_antigas", &pack_old);
	snprintf(p, sizeof p, "%s/originais", dir); mkdir(p, 0755);
	DIR *d = opendir(p); struct dirent *f;
	if (d) { while ((f = readdir(d))) { uint64_t k; if (parse_key(f->d_name, &k)) set_add(&seen_set, k); } closedir(d); }
	fprintf(stderr, "    texturas: %zu em HD, %zu pixel perfeito, %zu Vita3K, %zu antigas de reserva, %zu originais salvas (%s)\n", pack_hd.n, pack_pp.n, v3k_n, pack_old.n, seen_set.n, dir);
	texpack_api = &api; texpack_folha = folha;
	for (int i = 0; i < 3; i++) { pthread_t t; pthread_attr_t a; pthread_attr_init(&a); pthread_attr_setdetachstate(&a, PTHREAD_CREATE_DETACHED); pthread_create(&t, &a, worker, 0); pthread_attr_destroy(&a); }
}
