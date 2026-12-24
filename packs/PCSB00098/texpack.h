/* Texturas HD: o encaixe entre gfx_gpu.c (Project Nativ, com a correcao do preparar.py) e texpack.c. Sem um pack que
 * registre a API, texpack_api e nulo e nada muda. GPL-2.0 ou posterior. */
#pragma once
#include <stdint.h>
typedef struct {
	int (*enabled)(void);                       /* o interruptor "hd_textures" */
	int (*want)(uint64_t key);                  /* ha uma versao HD? pede a leitura em segundo plano */
	uint8_t *(*take)(uint64_t key, int *w, int *h, int *levels, int *gone);   /* pronta: RGBA8 com todos os mips, de quem chama (free); 0: ainda nao; *gone: nao vira */
	int (*dumping)(uint64_t key, uint32_t addr); /* salvar esta textura? (uma vez cada) */
	void (*dump)(uint64_t key, uint32_t format, int w, int h, int u_mode, int v_mode, uint8_t *rgba);   /* fica com rgba */
	int (*want_match)(uint64_t key, uint32_t addr, int w, int h); /* tentar casar com o pack Vita3K? */
	void (*match)(uint64_t key, int w, int h, uint8_t *rgba);     /* fica com rgba (RGBA8 de l0) */
} TexpackApi;
extern const TexpackApi *texpack_api;   /* gfx_gpu.c */
