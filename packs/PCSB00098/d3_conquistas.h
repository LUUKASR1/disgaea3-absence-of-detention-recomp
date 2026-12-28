/* Os trofeus do jogo no RecompLauncher (d3_conquistas.c). Fora dele, nenhuma chamada faz nada. */
#pragma once
void d3_conq_trofeu(int id, int antigo);   /* o jogo deu o trofeu; antigo: a pessoa ja tinha antes de abrir o jogo */
int d3_conq_sem_aviso(void);               /* o RecompLauncher mostra o aviso: o do jogo nao aparece */
void d3_conq_save(void);                   /* um save foi lido ou carregado */
void d3_conq_cheat(void);                  /* um cheat mexeu no jogo: o resto da sessao nao conta no ranking */
void d3_conq_quadro(void);                 /* uma vez por quadro, na thread do jogo */
