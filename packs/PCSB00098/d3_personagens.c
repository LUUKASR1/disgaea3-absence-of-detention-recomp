/* Os personagens do save na memoria (PCSB00098, EU 1.01), para a pagina Personagens e os cheats que duram: um registro a cada
 * 0x2c40 bytes a partir de 0x83c97cf8. TOTAL e BASE: HP SP ATK DEF INT RES HIT SPD, 64 bits cada. */
#include "d3_ui.h"
#include "d3_personagens.h"
#include "d3_conquistas.h"

#define PARTY 0x83c97cf8u
#define UNID 0x2c40u
#define HL 0x83c97cd0u
enum { N = 48, EXP = 0, NOME = 0x6c8, HP = 0xba0, SP = 0xba8, TOTAL = 0xbb0, BASE = 0xbf0, MANA = 0xc50, NIVEL = 0xc8c, CLASSE = 0xc94, LADO = 0xccc };
extern void fn_8105e538(Cpu *), fn_8109bb7a(Cpu *);        /* a EXP total de um nivel; o nivel conforme a EXP */

static uint64_t r8(uint32_t a) { return RD32(a) | (uint64_t)RD32(a + 4) << 32; }
static void w8(uint32_t a, uint64_t v) { WR32(a, (uint32_t)v); WR32(a + 4, (uint32_t)(v >> 32)); }
static uint32_t un(int i) { return PARTY + UNID * (uint32_t)i; }
static int valido(uint32_t u) { const int n = RD16(u + NIVEL); return RD8(u + NOME) >= 0x20 && n >= 1 && n <= 9999 && r8(u + TOTAL) >= 1 && r8(u + TOTAL) < 1000000000000ull; }
static int membro(int i) { return (RD8(un(i) + 0x2c32) || RD8(un(i) + 0x2c3e)) && valido(un(i)); }

static atomic_int golpe, hl_fixo, mult = 1;
int d3_ch_golpe(int v) { if (v > 0) d3_conq_cheat(); if (v >= 0) atomic_store(&golpe, v); return atomic_load(&golpe); }
int d3_ch_hl(int v) { if (v > 0) d3_conq_cheat(); if (v >= 0) atomic_store(&hl_fixo, v); return atomic_load(&hl_fixo); }
int d3_ch_exp(int v) { if (v > 1) d3_conq_cheat(); if (v > 0) atomic_store(&mult, v); return atomic_load(&mult); }

int d3_p_lista(int *v, int max) { int n = 0; for (int i = 0; i < N && n < max; i++) if (membro(i)) v[n++] = i; return n; }
void d3_p_nome(int i, char *b, size_t n) { size_t k = 0; for (; k + 1 < n && k < 48; k++) { const uint8_t c = RD8(un(i) + NOME + (uint32_t)k); if (!c) break; b[k] = (char)c; } while (k && ((uint8_t)b[k - 1] & 0xC0) == 0x80 && k + 1 >= n) k--; b[k] = 0; }
/* campo: 0 nivel, 1 mana, 2.. os atributos base */
uint32_t d3_p_max(int campo) { return campo == 0 ? 9999 : campo == 1 ? 9999999 : 99999999; }
uint32_t d3_p_le(int i, int campo) { const uint32_t u = un(i); if (!campo) return RD16(u + NIVEL); if (campo == 1) return RD32(u + MANA); const uint64_t v = r8(u + BASE + 8u * (uint32_t)(campo - 2)); return v > 0xffffffffu ? 0xffffffffu : (uint32_t)v; }

static struct { int tem, nivel; uint64_t exp, base; } visto[N]; static uint64_t hl_visto; static int visto_ok;   /* o quadro anterior; so a thread do jogo */
int d3_p_poe(Cpu *c, int i, int campo, uint32_t v) {      /* 1: gravou */
	const uint32_t u = un(i); if (!membro(i)) return 0;
	d3_conq_cheat();
	if (v > d3_p_max(campo)) v = d3_p_max(campo);
	if (campo == 1) { WR32(u + MANA, v); return 1; }
	if (campo > 1) {                                        /* o total acompanha a base, na mesma diferenca */
		const uint32_t b = u + BASE + 8u * (uint32_t)(campo - 2), t = u + TOTAL + 8u * (uint32_t)(campo - 2); if (!v) v = 1;
		const int64_t d = (int64_t)v - (int64_t)r8(b), total = (int64_t)r8(t) + d; w8(b, v); w8(t, total < 1 ? 1 : (uint64_t)total); return 1;
	}
	if (v <= RD16(u + NIVEL)) return 0;
	const int cl = (int16_t)RD16(u + CLASSE); const uint32_t a[4] = { (uint32_t)cl, (uint32_t)(cl >> 31), v, 0 };
	const uint64_t quer = ui_chama(c, fn_8105e538, a); if (quer <= r8(u + EXP)) return 0;
	w8(u + EXP, quer); visto[i].exp = quer;
	const uint32_t b[4] = { u, 0, 1, 0 }; ui_chama(c, fn_8109bb7a, b); return RD16(u + NIVEL) >= v;
}

/* logo depois de o jogo somar a EXP ganha, antes de ele subir o nivel */
void recomp_hook_d3_nivel(Cpu *c) {
	const int m = atomic_load(&mult); const uint32_t u = c->r[0], i = (u - PARTY) / UNID;
	if (m <= 1 || u < PARTY || (u - PARTY) % UNID || i >= N || !visto_ok || !visto[i].tem) return;
	const uint64_t agora = r8(u + EXP), antes = visto[i].exp; if (agora <= antes || r8(u + BASE) != visto[i].base || RD16(u + NIVEL) != visto[i].nivel) return;
	const uint64_t ganho = agora - antes, cabe = 0x7fffffffffffffffull - antes, novo = antes + (ganho > cabe / (unsigned)m ? cabe : ganho * (unsigned)m);
	w8(u + EXP, novo); visto[i].exp = novo;
}

static uint32_t campo_un(int i) { return D3_CAMPO + UNID * (uint32_t)i; }   /* quem esta no mapa da batalha */
void d3_p_quadro(void) {
	if (!membro(0)) { visto_ok = 0; return; }
	int outro = !visto_ok;                                  /* outro save carregado: o HL menor e dele mesmo */
	for (int i = 0; i < N; i++) {
		const int m = membro(i); const uint32_t u = un(i);
		if (visto_ok && visto[i].tem && (!m || r8(u + EXP) < visto[i].exp)) outro = 1;
		visto[i].tem = m; if (m) { visto[i].exp = r8(u + EXP); visto[i].base = r8(u + BASE); visto[i].nivel = RD16(u + NIVEL); }
	}
	if (outro) d3_conq_save();
	const uint64_t hl = r8(HL);
	if (atomic_load(&hl_fixo) && !outro && hl < hl_visto) w8(HL, hl_visto); else hl_visto = hl;
	visto_ok = 1;
	if (atomic_load(&golpe)) for (int i = 0; i < 128; i++) { const uint32_t u = campo_un(i); if (RD8(u + LADO) == 1 && valido(u) && r8(u + HP) > 1) w8(u + HP, 1); }
}
