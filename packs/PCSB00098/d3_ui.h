/* Disgaea 3 (PCSB00098, EU 1.01): as primitivas de menu do proprio jogo, chamadas daqui, e o que o mouse precisa saber.
 * Coordenadas em 960x544. d3_ui.c (chamadas), d3_mouse.c, d3_opcoes.c. */
#pragma once
#include "hooks.h"
#include <stdatomic.h>
#include <time.h>
#include "trophy_api.h"

enum { B_ESQ, B_BAIXO, B_DIR, B_CIMA, B_START, B_SELECT, B_QUAD, B_CRUZ, B_CIRC, B_TRI, B_L1, B_L, B_R1 = 13, B_R };   /* tabela 0x8125d844 */
enum { S_CONFIRMA = 1, S_VOLTA, S_ANDA };
#define COR_NORMAL 0x8371b978u
#define COR_FRACA 0x8371b988u
#define COR_AZUL 0x8371b998u
#define COR_VERM 0x8371b9a8u

int d3_ingles(void); void ui_idioma(Cpu *c);                                   /* o texto do jogo esta em ingles (sem traducao)? */
void ui_janela(Cpu *c, int x, int y, int z, int w, int h);
void ui_texto(Cpu *c, int x, int y, int z, uint32_t cor, float escala, const char *s);
void ui_linha(Cpu *c, int x, int y, int z, int w, uint32_t cor, const char *nome, const char *valor);
void ui_ajuda(Cpu *c, const char *s);
void ui_mao(Cpu *c, int x, int y, int z);
int ui_largura(Cpu *c, const char *s);
uint64_t ui_chama(Cpu *c, GuestFn f, const uint32_t r[4]);   /* uma funcao do jogo; devolve r0:r1 */
int ui_botao(Cpu *c, int b);                           /* 2: apertou agora, 1: repeticao, 0 */
void ui_usado(Cpu *c);
void ui_som(Cpu *c, int id);
uint32_t ui_bt_confirma(void);
uint32_t ui_bt_volta(void);

/* mouse (d3_mouse.c) */
void d3_mouse_janela(int x, int y, int w, int h);
void d3_mouse_texto(int x, int y, float escala, const char *s);
int d3_mouse_mao(int x, int y, int ativa);             /* 1: nao desenhar */
void d3_mouse_controle(uint32_t *botoes, uint8_t *analogicos);
float d3_mouse_giro(void);                             /* quanto a camera deve girar, em radianos */
extern int d3_mouse_opcoes;                            /* a tela de opcoes esta aberta neste quadro */
/* opcoes que a janela do Nativ aplica (f10_d3.inc) */
enum { OP_FPS30, OP_PULAR, OP_VOLUME, OP_OSD, OP_TEXTO, OP_F10, OP_CHEIA, OP_ESCALA, OP_PROPORCAO, OP_HUD, OP_AJUSTE, OP_SUAVE, OP_NITIDEZ, OP_ANISO,
       OP_TEXTURAS, OP_FILTRO, OP_FORCA, OP_MOUSE, OP_CAMERA, OP_SENS, OP_DEDO, OP_CANTO, OP_ICONES, OP_FIXA, OP_N };
/* as teclas (f10_d3.inc publica os nomes; d3_opcoes.c mostra e pede a troca) */
enum { D3T_N = 16 };
extern char d3_tecla_nome[D3T_N][24]; extern int d3_tecla_espera, d3_tecla_padrao;   /* atomicos: a acao que espera uma tecla ou -1; pedir WASD + Espaco */
extern int d3op_valor[OP_N], d3op_pedido[OP_N], d3op_max[OP_N];   /* atomicos: valor atual, pedido (-1 nenhum), quantos valores */
/* o icone que o overlay desenha por cima, na tela de trofeus */
typedef struct { int id, x, y, lado, apagado; } D3Icone;
int d3_icones(D3Icone *v, int max);
int d3_opcoes_fps(void);                               /* onde o contador de FPS nao cobre nada: 0 no canto escolhido, 1 na area livre a direita (tela Opcoes), 2 em lugar nenhum (trofeus) */
