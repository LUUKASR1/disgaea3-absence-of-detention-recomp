/* Os botoes do jogo desenhados conforme o aparelho em uso (d3_botoes.c); quem escolhe e a janela (f10_d3.inc), quem usa e texpack.c. */
#pragma once
#include <pthread.h>
#include <stdint.h>
#define D3B_FOLHA 0x06f5831b9d981feaull                /* a textura do jogo com os botoes */
enum { D3B_PS, D3B_XBOX, D3B_SWITCH, D3B_TECLAS };
enum { D3B_CRUZ, D3B_CIRC, D3B_QUAD, D3B_TRI, D3B_L, D3B_R, D3B_SELECT, D3B_N };
void d3_botoes_poe(int modo, const char *const *teclas);
int d3_botoes_rev(void); int d3_botoes_modo(void);
void d3_botoes_desenha(uint8_t *rgba, int lado);
