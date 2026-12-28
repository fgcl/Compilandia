# AGENTS.md: Compilandia

Vale para qualquer agente; `CLAUDE.md` e `GEMINI.md` só importam este arquivo. O arquivo antigo se perdeu sem nunca ter ido
para o git; este foi refeito em 26/12/2026 a partir do que está em `docs/`.

- Escreva em português do Brasil. Commit com o porquê a cada passo que funciona; push do ramo de trabalho, nunca `--force`.
- Compilandia é um jogo Kotlin Multiplatform (Android, desktop e navegador) que ensina Compiladores a quem acha o assunto difícil.
- Antes de mudar algo, leia as `<restricoes>` de `docs/PROMPT-TRABALHO.md`: textos nas duas línguas, voz, glifos e largura dos botões.
- O que falta fazer: `docs/TAREFAS.md`. Gosto do dono: `.ar-board/taste.md`.
- O `.gitignore` ignora `*.md`: documento novo só entra no git com `git add -f`.

<!-- kit:maquina v2 -->
- Outra máquina: na primeira vez, `bash tools/preparar-maquina.sh`. Sem caminho absoluto em arquivo versionado; Python dos hooks via `tools/py.sh`. Chave do APK e JDK: `docs/kit/maquina.md`.
<!-- /kit:maquina -->

<!-- kit:combinados v2 -->
- Nada que funciona some, muda de lugar ou fica escondido sem o dono dizer sim antes. O que ele aprovou está em `docs/COMBINADOS.json`: antes de refazer uma parte, rode `tools/py.sh tools/combinados.py <parte>` e confira item por item. Aprovou algo novo: anote lá na mesma mudança. O git barra o commit que perde um item; nunca use `--no-verify` nem afrouxe a trava. Detalhe: `docs/kit/combinados.md`.
<!-- /kit:combinados -->

<!-- kit:regras-do-dono v1 -->
## Regras de todos os projetos
Cópia das regras do dono. Não mude aqui: a próxima atualização troca este bloco. Regra própria deste projeto vale mais que estas, menos nas marcadas com (fixa).

- Nunca use, instale ou sugira Blender (nem `bpy` ou MCP). Para 3D e arte, use código ou SDF. (fixa)
- Faça commit a cada passo que funciona, sem esperar pedido.
- Faça push do ramo de trabalho; nunca use `--force`. (fixa)
- No início da sessão, rode `git fetch --prune` e `git pull --ff-only`.
- Se o pull falhar ou ramo remoto tiver commits fora do principal (ex.: sessão do navegador), avise antes de mexer.
- No fim da sessão: commit, push do ramo de trabalho, merge no principal e push.
- Em conflito sem solução óbvia, pergunte.
- Nunca tire, esconda ou troque algo que já funciona sem perguntar antes. "Ficou feio" e "simplifica" falam da aparência, não da função.
- Antes de refazer uma parte, releia o que já foi aprovado nela (`docs/COMBINADOS.json`, `.ar-board/taste.md`, `AGENTS.md`) e confira item por item. Resumo de conversa não substitui os arquivos.
- Pedido novo que briga com algo aprovado: pare e pergunte qual vale.
<!-- /kit:regras-do-dono -->

<!-- kit:impacto v1 -->
- Que testes a mudança alcança: `tools/py.sh tools/impacto.py --testes`. O mapa de quem usa o arquivo aparece sozinho ao abri-lo; o que a sua troca deixou sem uso sai na mesma mudança. O que ele não enxerga e o fim da mudança: `docs/kit/impacto.md`.
<!-- /kit:impacto -->
