/*
 * Texturas HD / Pixel Perfeito e gravacao das originais (Disgaea 3; ideia do texture_pack.h do Disgaea D2 Recomp). GPL-2.0 ou posterior.
 *
 * Pasta: RECOMP_TEXPACK_DIR, senao ../texturas (ao lado de recomp/, na biblioteca do Nativ):
 *   originais/<chave>_<L>x<A>_f<formato>_<r|c><r|c>.png   gravadas com "texture_dump" ligado
 *   hd/<chave>*.png                                       usadas no modo HD (hd_textures=1, tex_nearest=0)
 *   pixel_perfeito/<chave>*.png                           usadas no modo Pixel perfeito (tex_nearest=1; 1:1 RGBA sem IA)
 *   hd_antigas/<chave>*.png                               opcional: usadas no modo HD so quando o pack do Vita3K nao tem par
 *   vita3k/{index.bin,<vita16>.png,map.txt,misses_v4.txt} pack de texturas do Vita3K casado nativamente
 * A chave (16 digitos hexadecimais) vem do conteudo, do formato, do tamanho e da paleta: e a mesma em qualquer PC.
 * Tudo que e lento (ler, descomprimir, gerar mips, casar, gravar) roda em threads proprias.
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
typedef struct Job { struct Job *next; Item *it; uint8_t *rgba; int w, h; uint64_t key; int match; char name[96]; } Job;
typedef struct V3kEntry { uint64_t vita_key; uint16_t w, h; uint32_t flags; uint8_t sig16[1024]; } V3kEntry;
typedef struct KeySet { uint64_t *t; size_t n, c; } KeySet;
typedef struct MatchSlot { uint64_t key; Item *it; } MatchSlot;

static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER; static pthread_cond_t cv = PTHREAD_COND_INITIALIZER;
static PackList pack_hd, pack_pp, pack_old;
static Job *loads, **loads_end = &loads, *dumps, **dumps_end = &dumps; static int ndumps, nmatches;
static size_t ready_bytes; static uint64_t tick;
static KeySet seen_set, miss_set;
static MatchSlot *match_ht; static size_t match_n, match_c;
static Item **match_list; static size_t match_list_n, match_list_c;
static V3kEntry *v3k; static size_t v3k_n;
static char dir[1024];

static int by_key(const void *a, const void *b) { uint64_t x = ((const Item *)a)->key, y = ((const Item *)b)->key; return x < y ? -1 : x > y; }
static int parse_hex16(const char *n, uint64_t *key) {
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

static void load_v3k_index(void) {
	char p[1100]; snprintf(p, sizeof p, "%s/vita3k/index.bin", dir);
	FILE *f = fopen(p, "rb");
	if (!f) return;
	uint8_t hdr[16];
	if (fread(hdr, 1, 16, f) != 16 || memcmp(hdr, "V3KI", 4) != 0) { fclose(f); return; }
	uint32_t ver = 0, cnt = 0;
	memcpy(&ver, hdr + 4, 4); memcpy(&cnt, hdr + 8, 4);
	if (ver != 1 || cnt == 0 || cnt > 100000u) { fclose(f); return; }
	v3k = calloc(cnt, sizeof *v3k);
	if (!v3k) { fclose(f); return; }
	uint8_t raw[1040]; size_t ok = 0;
	for (uint32_t i = 0; i < cnt; i++) {
		if (fread(raw, 1, sizeof raw, f) != sizeof raw) break;
		memcpy(&v3k[ok].vita_key, raw + 0, 8);
		memcpy(&v3k[ok].w, raw + 8, 2);
		memcpy(&v3k[ok].h, raw + 10, 2);
		memcpy(&v3k[ok].flags, raw + 12, 4);
		memcpy(v3k[ok].sig16, raw + 16, 1024);
		ok++;
	}
	fclose(f);
	v3k_n = ok;
}

static void add_v3k_hd_item(size_t orig_hd_n, size_t *cap, uint64_t nk, uint64_t vk, size_t *added) {
	Item key_it = { .key = nk };
	if (orig_hd_n && bsearch(&key_it, pack_hd.items, orig_hd_n, sizeof *pack_hd.items, by_key)) return;
	char full[1400]; snprintf(full, sizeof full, "%s/vita3k/%016llx.png", dir, (unsigned long long)vk);
	struct stat st; if (stat(full, &st) != 0) return;
	if (pack_hd.n == *cap) { *cap = *cap ? *cap * 2 : 1024; pack_hd.items = realloc(pack_hd.items, *cap * sizeof *pack_hd.items); }
	pack_hd.items[pack_hd.n++] = (Item){ .key = nk, .path = strdup(full) };
	(*added)++;
}

static void load_v3k_cache(void) {
	if (!v3k_n) return;
	size_t orig_hd_n = pack_hd.n, cap = pack_hd.n, added = 0;
	char p[1100]; snprintf(p, sizeof p, "%s/vita3k/map.txt", dir);
	FILE *f = fopen(p, "r");
	if (f) {
		char line[256];
		while (fgets(line, sizeof line, f)) {
			uint64_t nk = 0, vk = 0;
			if (strlen(line) < 33 || !parse_hex16(line, &nk) || line[16] != ' ' || !parse_hex16(line + 17, &vk)) continue;
			add_v3k_hd_item(orig_hd_n, &cap, nk, vk, &added);
		}
		fclose(f);
	}
	/* aliases confirmados cujo redesenho HD alterou quadros secundarios (ex.: Mao parado/sentado) */
	static const uint64_t aliases[][2] = {
		{ 0xed0c979911434aa7ULL, 0x8df7e8048db01952ULL },
	};
	for (size_t i = 0; i < sizeof aliases / sizeof aliases[0]; i++)
		add_v3k_hd_item(orig_hd_n, &cap, aliases[i][0], aliases[i][1], &added);
	if (added && pack_hd.n) {
		qsort(pack_hd.items, pack_hd.n, sizeof *pack_hd.items, by_key);
		/* dedup mantendo o primeiro caso map.txt tenha repeticoes */
		size_t w = 0;
		for (size_t i = 0; i < pack_hd.n; i++) {
			if (w && pack_hd.items[w - 1].key == pack_hd.items[i].key) free(pack_hd.items[i].path);
			else pack_hd.items[w++] = pack_hd.items[i];
		}
		pack_hd.n = w;
	}
	snprintf(p, sizeof p, "%s/vita3k/misses_v4.txt", dir);
	f = fopen(p, "r");
	if (f) {
		char line[128];
		while (fgets(line, sizeof line, f)) {
			uint64_t nk = 0;
			if (strlen(line) >= 16 && parse_hex16(line, &nk)) set_add(&miss_set, nk);
		}
		fclose(f);
	}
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

static int v3k_aspect_ok(int sw, int sh, uint16_t vw, uint16_t vh) {
	if ((uint32_t)vw * 10u < (uint32_t)sw * 8u || (uint32_t)vh * 10u < (uint32_t)sh * 8u) return 0;
	if ((uint32_t)vw > (uint32_t)sw * 6u + 4u || (uint32_t)vh > (uint32_t)sh * 6u + 4u) return 0;
	uint64_t a1 = (uint64_t)sw * vh, a2 = (uint64_t)sh * vw;
	uint64_t ad = a1 > a2 ? a1 - a2 : a2 - a1, am = a1 > a2 ? a1 : a2;
	return ad * 5u <= am;
}

static int rgba_trivial(const uint8_t *px, int w, int h) {
	size_t n = (size_t)w * h;
	uint8_t max_a = 0, r0 = px[0], g0 = px[1], b0 = px[2], a0 = px[3];
	int same = 1;
	for (size_t i = 0; i < n; i++) {
		const uint8_t *p = px + i * 4;
		if (p[3] > max_a) max_a = p[3];
		if (same && (p[0] != r0 || p[1] != g0 || p[2] != b0 || p[3] != a0)) same = 0;
		if (max_a && !same) return 0;
	}
	return 1;
}

static void compute_sig16(const uint8_t *px, int w, int h, uint8_t out[1024]) {
	for (int oy = 0; oy < 16; oy++) {
		int y0 = (oy * h) / 16, y1 = ((oy + 1) * h) / 16;
		if (y1 <= y0) y1 = y0 + 1;
		if (y1 > h) y1 = h;
		for (int ox = 0; ox < 16; ox++) {
			int x0 = (ox * w) / 16, x1 = ((ox + 1) * w) / 16;
			if (x1 <= x0) x1 = x0 + 1;
			if (x1 > w) x1 = w;
			uint64_t sr = 0, sg = 0, sb = 0, sa = 0, cnt = 0;
			for (int y = y0; y < y1; y++) {
				const uint8_t *row = px + ((size_t)y * w + x0) * 4;
				for (int x = x0; x < x1; x++, row += 4) {
					uint32_t a = row[3];
					sr += (uint32_t)((row[0] * a + 127u) / 255u);
					sg += (uint32_t)((row[1] * a + 127u) / 255u);
					sb += (uint32_t)((row[2] * a + 127u) / 255u);
					sa += a;
					cnt++;
				}
			}
			uint8_t *d = out + (oy * 16 + ox) * 4;
			d[0] = (uint8_t)((sr + cnt / 2) / cnt);
			d[1] = (uint8_t)((sg + cnt / 2) / cnt);
			d[2] = (uint8_t)((sb + cnt / 2) / cnt);
			d[3] = (uint8_t)((sa + cnt / 2) / cnt);
		}
	}
}

static void compute_sig_n(const uint8_t *px, int w, int h, int sz, uint8_t *out) {
	for (int oy = 0; oy < sz; oy++) {
		int y0 = (oy * h) / sz, y1 = ((oy + 1) * h) / sz;
		if (y1 <= y0) y1 = y0 + 1;
		if (y1 > h) y1 = h;
		for (int ox = 0; ox < sz; ox++) {
			int x0 = (ox * w) / sz, x1 = ((ox + 1) * w) / sz;
			if (x1 <= x0) x1 = x0 + 1;
			if (x1 > w) x1 = w;
			uint64_t sr = 0, sg = 0, sb = 0, sa = 0, cnt = 0;
			for (int y = y0; y < y1; y++) {
				const uint8_t *row = px + ((size_t)y * w + x0) * 4;
				for (int x = x0; x < x1; x++, row += 4) {
					uint32_t a = row[3];
					sr += (uint64_t)row[0] * a;
					sg += (uint64_t)row[1] * a;
					sb += (uint64_t)row[2] * a;
					sa += a;
					cnt++;
				}
			}
			uint8_t *d = out + (oy * sz + ox) * 4;
			uint32_t avg_a = (uint32_t)((sa + cnt / 2) / cnt);
			d[3] = (uint8_t)(avg_a > 255u ? 255u : avg_a);
			if (sa > 0) {
				uint64_t rr = (sr + sa / 2) / sa;
				uint64_t gg = (sg + sa / 2) / sa;
				uint64_t bb = (sb + sa / 2) / sa;
				d[0] = (uint8_t)(rr > 255u ? 255u : rr);
				d[1] = (uint8_t)(gg > 255u ? 255u : gg);
				d[2] = (uint8_t)(bb > 255u ? 255u : bb);
			} else {
				d[0] = d[1] = d[2] = 0;
			}
		}
	}
}

static void cmp_sig_n(const uint8_t *o, const uint8_t *v, int sz, float *out_iou, float *out_rgb, float *out_opp) {
	uint32_t u = 0, inter = 0, rgb_d = 0, rgb_c = 0, col_d = 0, col_c = 0, tot_a = 0;
	size_t nbytes = (size_t)sz * (size_t)sz * 4u;
	for (size_t i = 0; i < nbytes; i += 4) {
		int oa = o[i + 3], va = v[i + 3];
		if (oa > 24 || va > 24) {
			u++;
			int da = oa - va; if (da < 0) da = -da;
			tot_a += (uint32_t)da;
			if (oa > 24 && va > 24) inter++;
		}
		if (oa > 96 && va > 96) {
			int or_ = o[i], og = o[i + 1], ob = o[i + 2];
			int vr = v[i], vg = v[i + 1], vb = v[i + 2];
			int dr = or_ - vr; if (dr < 0) dr = -dr;
			int dg = og - vg; if (dg < 0) dg = -dg;
			int db = ob - vb; if (db < 0) db = -db;
			rgb_d += (uint32_t)(dr + dg + db);
			rgb_c += 3;
			if ((or_ + og + ob > 90) || (vr + vg + vb > 90)) {
				int d1 = (or_ - og) - (vr - vg); if (d1 < 0) d1 = -d1;
				int d2 = (og - ob) - (vg - vb); if (d2 < 0) d2 = -d2;
				col_d += (uint32_t)(d1 + d2);
				col_c += 2;
			}
		}
	}
	*out_iou = u ? (float)inter / (float)u : 0.0f;
	*out_rgb = rgb_c ? (float)rgb_d / (float)rgb_c : (u ? (float)tot_a / (float)u : 999.0f);
	*out_opp = col_c ? (float)col_d / (float)col_c : 0.0f;
}

typedef struct V3kCand { const V3kEntry *e; float coarse; float iou16; float d16; } V3kCand;
typedef struct V3kEval { const V3kEntry *e; float sc; float i16; float i32; float i64; float r64; float o64; float d16; } V3kEval;

static const V3kEntry *match_v3k(const uint8_t *rgba, int w, int h) {
	if (!v3k_n || w < 16 || h < 16 || (w < 32 && h < 32) || rgba_trivial(rgba, w, h)) return 0;
	uint8_t sig[1024];
	compute_sig16(rgba, w, h, sig);
	enum { TOP_K = 10 };
	V3kCand top[TOP_K];
	int n_top = 0;
	for (size_t i = 0; i < v3k_n; i++) {
		const V3kEntry *e = &v3k[i];
		if (!v3k_aspect_ok(w, h, e->w, e->h)) continue;
		uint32_t tot = 0, cnt = 0, uc = 0, ic = 0, rgb_d = 0, rgb_c = 0;
		for (int k = 0; k < 256; k++) {
			const uint8_t *p = sig + k * 4, *q = e->sig16 + k * 4;
			if (p[3] > 2 || q[3] > 2) {
				int dr = (int)p[0] - (int)q[0]; if (dr < 0) dr = -dr;
				int dg = (int)p[1] - (int)q[1]; if (dg < 0) dg = -dg;
				int db = (int)p[2] - (int)q[2]; if (db < 0) db = -db;
				int da = (int)p[3] - (int)q[3]; if (da < 0) da = -da;
				tot += (uint32_t)(dr + dg + db + da);
				cnt += 4;
			}
			if (p[3] > 4 || q[3] > 4) {
				uc++;
				if (p[3] > 4 && q[3] > 4) {
					int dr = (int)p[0] - (int)q[0]; if (dr < 0) dr = -dr;
					int dg = (int)p[1] - (int)q[1]; if (dg < 0) dg = -dg;
					int db = (int)p[2] - (int)q[2]; if (db < 0) db = -db;
					ic++;
					rgb_d += (uint32_t)(dr + dg + db);
					rgb_c += 3;
				}
			}
		}
		if (!cnt) continue;
		float d16 = (float)tot / (float)cnt;
		float iou16 = uc ? (float)ic / (float)uc : 0.0f;
		float rgb16 = rgb_c ? (float)rgb_d / (float)rgb_c : 999.0f;
		float coarse = (1.0f - iou16) * 80.0f + rgb16;
		if (n_top < TOP_K || coarse < top[n_top - 1].coarse) {
			int pos = n_top < TOP_K ? n_top++ : TOP_K - 1;
			while (pos > 0 && coarse < top[pos - 1].coarse) { top[pos] = top[pos - 1]; pos--; }
			top[pos] = (V3kCand){ e, coarse, iou16, d16 };
		}
	}
	if (!n_top) return 0;

	uint8_t *o32 = malloc(32u * 32u * 4u);
	uint8_t *v32 = malloc(32u * 32u * 4u);
	uint8_t *o64 = malloc(64u * 64u * 4u);
	uint8_t *v64 = malloc(64u * 64u * 4u);
	if (!o32 || !v32 || !o64 || !v64) { free(o32); free(v32); free(o64); free(v64); return 0; }
	compute_sig_n(rgba, w, h, 32, o32);
	compute_sig_n(rgba, w, h, 64, o64);

	int n_eval = n_top;
	if (top[0].d16 <= 2.5f && (n_top == 1 || top[1].coarse - top[0].coarse >= 8.0f))
		n_eval = n_top < 2 ? n_top : 2;

	V3kEval ev[TOP_K];
	int n_checked = 0, best_idx = -1;
	for (int i = 0; i < n_eval; i++) {
		char path[1400];
		snprintf(path, sizeof path, "%s/vita3k/%016llx.png", dir, (unsigned long long)top[i].e->vita_key);
		int vw = 0, vh = 0, comp = 0;
		uint8_t *px = stbi_load(path, &vw, &vh, &comp, 4);
		if (!px) continue;
		compute_sig_n(px, vw, vh, 32, v32);
		compute_sig_n(px, vw, vh, 64, v64);
		stbi_image_free(px);
		float i32 = 0, r32 = 0, o_unused = 0;
		float i64 = 0, r64 = 0, o64_val = 0;
		cmp_sig_n(o32, v32, 32, &i32, &r32, &o_unused);
		cmp_sig_n(o64, v64, 64, &i64, &r64, &o64_val);
		(void)r32;
		float sc = (1.0f - i32) * 100.0f + r64 + o64_val * 0.6f;
		ev[n_checked] = (V3kEval){ top[i].e, sc, top[i].iou16, i32, i64, r64, o64_val, top[i].d16 };
		if (best_idx < 0 || sc < ev[best_idx].sc) best_idx = n_checked;
		n_checked++;
	}
	free(o32); free(v32); free(o64); free(v64);
	if (best_idx < 0) return 0;

	V3kEval b = ev[best_idx];
	float s_rgb = 999.0f;
	for (int i = 0; i < n_checked; i++)
		if (i != best_idx && ev[i].r64 < s_rgb) s_rgb = ev[i].r64;

	int accept = 0;
	if (b.i64 >= 0.94f) {
		if (b.r64 <= 14.0f || b.d16 <= 2.5f || (n_checked >= 2 && b.r64 <= 30.0f && (s_rgb - b.r64) >= 15.0f))
			accept = 1;
	} else if (b.i64 >= 0.78f && ((b.r64 <= 31.0f && b.o64 <= 19.5f) || (b.r64 <= 36.0f && b.o64 <= 13.0f)) && b.r64 <= s_rgb + 0.5f) {
		accept = 1;
	} else if (b.i32 >= 0.76f && b.i64 >= 0.72f && b.i16 >= 0.88f && b.r64 <= 33.5f && b.o64 <= 21.5f && b.r64 <= s_rgb) {
		accept = 1;
	} else if (b.i32 >= 0.80f && b.i64 >= 0.78f && n_checked >= 2 && b.r64 <= 48.0f && ((s_rgb - b.r64) >= 18.0f || (b.i64 >= 0.86f && (s_rgb - b.r64) >= 9.0f))) {
		accept = 1;
	}

	return accept ? b.e : 0;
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
static void record_v3k_line(const char *file, const char *line) {
	char p[1200]; snprintf(p, sizeof p, "%s/vita3k/%s", dir, file);
	FILE *f = fopen(p, "a");
	if (f) { fputs(line, f); fclose(f); }
}

static void *worker(void *arg) {
	(void)arg;
	pthread_mutex_lock(&m);
	for (;;) {
		while (!loads && !dumps) pthread_cond_wait(&cv, &m);
		Job *j;
		if (loads) { j = loads; if (!(loads = j->next)) loads_end = &loads; if (j->match) nmatches--; }
		else { j = dumps; if (!(dumps = j->next)) dumps_end = &dumps; ndumps--; }
		pthread_mutex_unlock(&m);
		if (j->match) {
			const V3kEntry *hit = match_v3k(j->rgba, j->w, j->h);
			free(j->rgba);
			Item r = {0}; int ok = 0; char path[1400] = "";
			if (hit) {
				snprintf(path, sizeof path, "%s/vita3k/%016llx.png", dir, (unsigned long long)hit->vita_key);
				ok = load(path, &r);
			}
			pthread_mutex_lock(&m);
			Item *it = j->it;
			if (ok) {
				free(it->path); it->path = strdup(path);
				it->px = r.px; it->bytes = r.bytes; it->w = r.w; it->h = r.h; it->levels = r.levels;
				it->state = READY; it->when = ++tick; ready_bytes += r.bytes;
				char line[64]; snprintf(line, sizeof line, "%016llx %016llx\n", (unsigned long long)j->key, (unsigned long long)hit->vita_key);
				record_v3k_line("map.txt", line);
				while (ready_bytes > (512u << 20)) {
					Item *o = oldest_ready(&pack_pp, it, oldest_ready(&pack_hd, it, oldest_ready(&pack_old, it, oldest_ready_matches(it, 0))));
					if (!o) break;
					ready_bytes -= o->bytes; free(o->px); o->px = 0; o->state = IDLE;
				}
			} else {
				it->state = FAILED;
				if (!hit && set_add(&miss_set, j->key)) {
					char line[32]; snprintf(line, sizeof line, "%016llx\n", (unsigned long long)j->key);
					record_v3k_line("misses_v4.txt", line);
				}
			}
		} else if (j->it) {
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
static int api_enabled(void) {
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
	if ((it ? it->state == FAILED : set_has(&miss_set, key)) && (o = old_find(key))) return o;   /* sem par no pack: a antiga, se houver */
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
static int api_want_match(uint64_t key, uint32_t addr, int w, int h) {
	const int old = old_find(key) != 0;   /* tem antiga: passa pelo casamento mesmo pequena demais, para ser dada como sem par */
	if (!v3k_n || (!old && (w < 16 || h < 16 || (w < 32 && h < 32))) || api_enabled() != 1) return 0;
	if (key == 0x043449e106e8a4aaULL || key == 0x84a15e50ea76d480ULL || key == 0x2d570d91152bd89dULL) return 0;
	static struct { uint32_t addr; int n; time_t t; } rate[1024];
	unsigned k = (addr >> 6) * 2654435761u >> 22; time_t now = time(0);
	int ok = 0;
	pthread_mutex_lock(&m);
	if (rate[k].addr != addr || now - rate[k].t > 10) { rate[k].addr = addr; rate[k].n = 0; rate[k].t = now; }
	if (rate[k].n < 64 && nmatches < 256 && !find_locked(1, key) && !set_has(&miss_set, key)) {
		ok = old;
		for (size_t i = 0; !ok && i < v3k_n; i++) ok = v3k_aspect_ok(w, h, v3k[i].w, v3k[i].h);
		if (ok) rate[k].n++;
	}
	pthread_mutex_unlock(&m);
	return ok;
}
static void api_match(uint64_t key, int w, int h, uint8_t *rgba) {
	if (!rgba) return;
	pthread_mutex_lock(&m);
	if (find_locked(1, key) || set_has(&miss_set, key)) { pthread_mutex_unlock(&m); free(rgba); return; }
	Item *it = match_add_locked(key, 0);
	Job *j = it ? calloc(1, sizeof *j) : 0;
	if (!it || !j) { free(j); pthread_mutex_unlock(&m); free(rgba); return; }
	it->state = QUEUED;
	j->it = it; j->rgba = rgba; j->w = w; j->h = h; j->key = key; j->match = 1;
	*loads_end = j; loads_end = &j->next; nmatches++;
	pthread_cond_signal(&cv);
	pthread_mutex_unlock(&m);
}
static const TexpackApi api = { api_enabled, api_want, api_take, api_dumping, api_dump, api_want_match, api_match };

__attribute__((constructor)) static void texpack_start(void) {
	const char *e = getenv("RECOMP_TEXPACK_DIR"); snprintf(dir, sizeof dir, "%s", e && *e ? e : "../texturas");
	mkdir(dir, 0755);
	scan_pack("hd", &pack_hd);
	scan_pack("pixel_perfeito", &pack_pp);
	load_v3k_index();
	load_v3k_cache();
	char p[1100]; struct stat st; snprintf(p, sizeof p, "%s/hd_antigas", dir); if (v3k_n && !stat(p, &st)) scan_pack("hd_antigas", &pack_old);
	snprintf(p, sizeof p, "%s/originais", dir); mkdir(p, 0755);
	DIR *d = opendir(p); struct dirent *f;
	if (d) { while ((f = readdir(d))) { uint64_t k; if (parse_key(f->d_name, &k)) set_add(&seen_set, k); } closedir(d); }
	fprintf(stderr, "    texturas: %zu em HD, %zu pixel perfeito, %zu Vita3K, %zu antigas de reserva, %zu originais salvas (%s)\n", pack_hd.n, pack_pp.n, v3k_n, pack_old.n, seen_set.n, dir);
	texpack_api = &api;
	for (int i = 0; i < 3; i++) { pthread_t t; pthread_attr_t a; pthread_attr_init(&a); pthread_attr_setdetachstate(&a, PTHREAD_CREATE_DETACHED); pthread_create(&t, &a, worker, 0); pthread_attr_destroy(&a); }
}
