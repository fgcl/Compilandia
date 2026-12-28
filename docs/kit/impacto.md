## Mapa de impacto

`tools/impacto.py` lê o código Kotlin e TypeScript na hora, sem internet e sem IA.

- `tools/py.sh tools/impacto.py <arquivo>`: quem usa, testes diretos e o que costuma mudar junto. No Claude Code isso
  aparece sozinho na primeira vez que o arquivo é aberto.
- `--testes`: o comando com os testes do que mudou desde o último commit, do mais perto ao mais longe. Mostra até 25
  arquivos; se faltar, a primeira linha diz quantos.
- `--testes --todos --desde origin/<principal>`: sem limite, e contando o que o ramo já commitou. É a rodada do fim da
  mudança, a menos que o projeto tenha uma própria (`antes-do-merge.sh`, por exemplo): aí vale a do projeto.
- `--sobras`: o que ninguém usa. São candidatos: confira antes de apagar. Função que o dono usa só sai com o sim dele.
- `--uso`: quantas vezes ajudou. O registro fica dentro do `.git` e não sai do computador.

### O que ele não enxerga

- Recurso, dado (JSON) e arquivo de build. Ele avisa "não sei que testes cobrem": rode os testes do módulo.
- Peça ligada só quando o programa roda: registro preenchido no início, reflexão, injeção de dependência.

Por isso a escolha dele não substitui a bateria completa antes de publicar versão, onde o projeto pede uma.
