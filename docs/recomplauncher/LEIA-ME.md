# O port no RecompLauncher

O `recomplauncher.json`, na raiz, diz ao [RecompLauncher](https://recomplauncher.com) como montar, abrir, configurar e guardar os saves do jogo.
Ele vai dentro do ZIP do Windows, e é de lá que o RecompLauncher o lê: **uma mudança nele só vale depois de uma release nova**.
As regras do arquivo estão no [guia deles](https://github.com/elripalda/RecompLauncher/blob/main/docs/DEVELOPERS.md).

| Na página do jogo | No arquivo | O que faz |
|---|---|---|
| Easy Setup | `inputs`, `prepare` | pede o dump, o `PSVUPDAT.PUP` e, se precisar, a atualização, a licença e os pacotes de textura; roda `iniciar.py --preparar` com o Python do Nativ |
| Straight to Game | `start` | `Disgaea3Launcher.exe --jogar` abre o jogo e espera ele fechar |
| Game Settings | `config`, `settings` | lê e muda o `recompdata\settings\settings.ini`, o mesmo arquivo que a tela Opções do jogo grava |
| Cloud Saves | `saves` | copia o `savedata0` e os troféus das duas versões do jogo |

- O código está em `recomplauncher.py`. Tudo que o port grava ali vai para `recompdata`, na pasta da instalação: a biblioteca do Nativ, as opções, os logs e os backups.
- **A ordem e a quantidade das pastas em `saves` não podem mudar**, ou os saves que já estão na nuvem voltam no lugar errado.
- Uma opção nova do jogo também precisa entrar em `settings`, com a mesma chave e os mesmos valores do `settings.ini`.
- O preparo roda de novo a cada release. Se nada do que entra no jogo mudou (`preparar.py`, `regioes.py`, `traduzir.py`, `packs`, `traducao` ou a versão do Nativ), ele termina na hora. Se mudou, monta de novo com a cópia que já está em `recompdata`.
- O preparo não pode baixar nada, por isso o `empacotar_release.py` põe o Project Nativ dentro do ZIP.

# Troféus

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
