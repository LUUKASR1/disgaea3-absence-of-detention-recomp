/* runtime/core/trophy.c: os trofeus do jogo aberto (acrescentado pelo preparar.py). */
#pragma once
#include <stdint.h>
typedef struct { int id, grau, tem; uint64_t quando; char nome[128], texto[256]; } TrofeuInfo;   /* grau: 1 platina, 2 ouro, 3 prata, 4 bronze */
#ifdef __cplusplus
extern "C" {
#endif
int trophy_lista(TrofeuInfo *v, int max);              /* quantos ha */
uint8_t *trophy_icone_png(int id, uint32_t *n);        /* free() depois; 0 se nao ha */
#ifdef __cplusplus
}
#endif
