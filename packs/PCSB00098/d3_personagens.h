/* A pagina Personagens e os cheats que duram (d3_personagens.c). Tudo na thread do jogo, menos os d3_ch_*. */
#pragma once
#include "hooks.h"
#define D3_CAMPO 0x8375d0f0u                                   /* os registros de quem esta na batalha */
int d3_ch_golpe(int v); int d3_ch_hl(int v); int d3_ch_exp(int v);   /* -1 (ou 0, na EXP): so le */
int d3_p_lista(int *v, int max);
void d3_p_nome(int i, char *b, size_t n);
uint32_t d3_p_max(int campo); uint32_t d3_p_le(int i, int campo);
int d3_p_poe(Cpu *c, int i, int campo, uint32_t v);
void d3_p_quadro(void);
