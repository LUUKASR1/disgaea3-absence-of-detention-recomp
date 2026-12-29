# Troféus no RecompLauncher

O port manda os troféus ao [RecompLauncher](https://recomplauncher.com) pela biblioteca [Recomp Achievements](https://github.com/elripalda/RecompAchievements).
As conquistas só aparecem lá depois que a lista `conquistas.json` for cadastrada e aprovada no site deles.

- Cada troféu é o evento `trophy_NNN`, com o id do `TROPHY.TRP`. A platina (id 0) fica de fora: completar a lista já dá o "Mastered".
- Os que a pessoa já tinha vão como antigos a cada início e não contam no ranking.
- Ler ou carregar um save avisa o RecompLauncher. Um cheat, ou uma mudança na página Personagens, deixa o resto da sessão fora do ranking.
- Com o aviso do RecompLauncher na tela, o do jogo não aparece, menos o da platina.

## Antes de cadastrar

- `game` é o id do port no [catálogo deles](https://recomplauncher.com/game/disgaea3-absence-of-detention-recomp). Se ele mudar, mude também em `packs/PCSB00098/d3_conquistas.c`.
- `console` não foi preenchido: o Vita não está na lista de consoles deles. O site aceitou a lista sem ele, por ser do tipo Eventos.
- 23, 24 e 25 pedem entrar nos rankings do jogo. Estão como `bonus`, para o "Mastered" não depender de algo on-line que não foi testado no port.
- Os ícones deste arquivo são os prontos do RecompLauncher. A lista no site usa os originais do jogo, que não ficam neste repositório: importar este arquivo de novo troca todos pelos prontos.
- Os pontos e as descrições são deste port. As descrições de 15 a 30 vieram de um guia da internet, não de teste no jogo.
- Um troféu que sai logo depois de carregar um save conta como Casual, fora do ranking. É regra da biblioteca deles.

## Testar sem o RecompLauncher

Depois de preparar o jogo com esta versão, abra o Prompt de Comando na pasta do port:

```
set RL_ACH_TEST=%CD%\docs\recomplauncher\conquistas.json
Disgaea3Launcher.exe
```

Os eventos saem em `rl_achievements_test.log`, na pasta `recomp` do jogo. "PROBLEM" marca um evento que não está na lista.
