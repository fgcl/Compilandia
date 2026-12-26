## Combinados

O agente atende o último pedido e esquece os de antes, principalmente depois que a conversa é resumida. Por isso o que o
dono aprovou fica em arquivo, e um programa confere. Regra só em texto é um lembrete; o hook é a trava.

1. **Antes de mexer numa parte**, rode `tools/py.sh tools/combinados.py <parte>` e leia os itens dela.
2. **Melhore a peça que existe.** Refazer do zero só com um sim do dono, e com a lista da parte conferida um por um.
3. **Pedido novo que briga com um combinado**: pare e pergunte qual vale, citando os dois. Não escolha sozinho nem tente
   somar os dois.
4. **"Ficou feio" ou "simplifica" fala da aparência.** Não autoriza tirar função.
5. **Aprovou algo novo**: acrescente o item na mesma mudança. `estado`: `vale` (pronto, com prova), `falta` (aprovado e
   ainda não feito) ou `saiu` (o dono mandou tirar; `pedido` traz as palavras dele).
6. **No fim, diga** quais combinados da parte foram conferidos e como: teste, tela ou só leitura do código.

`provas` são trechos que precisam existir no código, como o nome de um teste ou de uma classe. Prefira a frase de um teste
que passa pela função: trecho solto só prova que o texto está lá, não que funciona. O programa não roda os testes.

## Onde vale

- **Qualquer ferramenta** (Codex, Gemini, Antigravity, editor, terminal): a regra no `AGENTS.md` e a trava do git em
  `tools/qualidade/hooks/pre-commit`. Ligar em cada máquina: `git config core.hooksPath tools/qualidade/hooks` (o
  `tools/preparar-maquina.sh` já faz).
- **Claude Code**: também o lembrete ao abrir, ao compactar e ao editar, e a mesma trava antes do commit.
- **Não cobre**: commit com `--no-verify`, commit feito pelo site do GitHub e merge sem conflito, que não passa pelo pre-commit.

## O que barra

O commit é barrado quando um item some da lista, muda de texto sem `pedido`, perde a prova ou `vale` sem prova.
Mudou o código de lugar: atualize a prova. Nunca escreva em `pedido` algo que o dono não disse.
