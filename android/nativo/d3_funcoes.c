/*
 * As funcoes do jogo que o pack chama pelo nome (d3_ui.c, d3_personagens.c). No PC elas ligam direto com o C gerado; aqui o jogo esta
 * na libjogo.so, aberta depois (d3_jogo.c), e cada uma e achada pelo endereco na primeira chamada. GPL-2.0 ou posterior.
 * Uma funcao nova chamada pelo pack entra nesta lista: sem isso a libmain.so nao liga.
 */
#include "rt.h"
#define F(a) void fn_##a(Cpu *c) { static GuestFn f; if (!f) f = recomp_lookup(0x##a##u); f(c); }
F(8105e538) F(8109bb7a) F(8103f882) F(81036fae) F(81231f1c) F(810cf7c4)
F(81041092) F(810c5fc0) F(810c2c26) F(810c2266) F(810c329a) F(810a4848)
