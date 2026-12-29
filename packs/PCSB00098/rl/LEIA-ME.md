# Recomp Achievements

Cópia, sem mudanças, de parte da biblioteca [Recomp Achievements](https://github.com/elripalda/RecompAchievements) (commit `493eca8`):
`rl_achievements.c`, `rl_achievements.h`, `rl_internal.h` e o cJSON. As licenças estão em `LICENSE` e `LICENSE-cJSON`. Como este port é
GPL-2.0, o item 2 da licença deles permite usar a biblioteca aqui sob a mesma GPL.

`rc_runtime.h` é deste port. Ele fica no lugar do rcheevos, que só serve para regras de memória: aqui os troféus vão como eventos.
Quem compila tudo é `../d3_conquistas.c`. Para atualizar, copie de novo os arquivos e o número do commit.
