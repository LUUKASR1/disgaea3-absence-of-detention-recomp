/*
 * Disgaea 3 (PCSB00098, EU 1.01): o pulo de quadro do jogo sem os falsos atrasos, que prendiam os golpes em 30 fps.
 *
 * fn_810222f0(s) roda uma vez por passo do jogo e compara a hora (sceKernelGetProcessTime) com a referencia [s+0xde0]:
 *   menos de 16667 us    a referencia fica onde esta
 *   16667 a 29999 us     a referencia anda 16667 us
 *   30000 us ou mais     atrasado: a referencia vira a hora atual e, com [s+0xdd8] = 1 (durante os golpes) e se o quadro
 *                        anterior nao foi pulado, o proximo desenho e a proxima troca sao pulados
 * Um passo que chega um pouco antes de 16667 us deixa a referencia para tras, e o seguinte, no tempo certo, parece ter levado
 * ~33 ms. O pulo encurta o passo seguinte, a conta volta a errar, e sai um quadro sim, outro nao ate o fim do golpe.
 * Aqui, um atraso so vale se o passo de fato demorou desde a medida anterior; senao a referencia volta a um quadro atras. A hora do
 * jogo nao muda. D3_RITMO_CORRECAO=0 desliga.
 */
#include <stdlib.h>
#include "hooks.h"

#define D3_RITMO_VOLTA 0x81022312u   /* a volta da chamada de sceKernelGetProcessTime em fn_810222f0 */
#define D3_QUADRO_US   16667u
#define D3_ATRASO_US   30000         /* o limite do jogo */
#define D3_REAL_US     25000u        /* um quadro e meio: abaixo disso o passo nao atrasou */

extern void (*pack_hora)(Cpu *c, uint32_t saida);   /* core/sysmem.c */
static void ritmo(Cpu *c, uint32_t saida) {
	static int liga = -1, tem; static uint32_t antes;   /* so a thread do jogo passa daqui */
	if ((c->r[14] & ~1u) != D3_RITMO_VOLTA || !saida) return;
	if (liga < 0) { const char *e = getenv("D3_RITMO_CORRECAO"); liga = !(e && *e) || atoi(e); }
	const uint32_t s = c->r[4], agora = RD32(saida), real = agora - antes; const int medido = tem;
	antes = agora; tem = 1;
	if (liga && medido && real < D3_REAL_US && RD32(s + 0xdd8) && (int32_t)(agora - RD32(s + 0xde0)) >= D3_ATRASO_US) WR32(s + 0xde0, agora - D3_QUADRO_US);
}
__attribute__((constructor)) static void liga_ritmo(void) { pack_hora = ritmo; }
