/* O mouse no mapa (d3_mapa.c), usado por d3_mouse.c e pelos ganchos da camera (hooks.c). */
#pragma once
#include "d3_ui.h"
uint32_t ui_id(Cpu *c, uint32_t id);                    /* o texto do jogo com esse numero */
uint32_t d3_mapa_conta(const char *s);                 /* para comparar textos */
extern uint32_t d3_mapa_alvos[4];                      /* as frases de "escolha o alvo" */
int d3_mapa_alvo(int x, int y);                        /* um personagem clicado na escolha do alvo */
float ui_altura(Cpu *c, float x, float z);
void d3_mapa_camera(Cpu *c);
void d3_mapa_quadro(void);
int d3_mapa_vivo(void);                                /* o mapa e do jogador agora */
int d3_mapa_ocupado(void);
void d3_mapa_para(void);
void d3_mapa_clique(int x, int y);
void d3_mapa_zoom(int n);
int d3_mapa_passo(uint32_t *bt, uint8_t *an, int segura, int x, int y);
