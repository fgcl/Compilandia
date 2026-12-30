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

<!-- kit:regras-do-dono v3 -->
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
- Na nuvem (`CLAUDE_CODE_REMOTE=true`), o agente é o dono do projeto: não pare, não pergunte, não mostre opções nem espere aprovação, mesmo onde outra regra mandar. Decida, teste só o que mudou, faça merge no principal com os testes verdes e push. No resumo, conte o que escolheu. (fixa)
- Na nuvem, em dúvida ou risco, siga pelo caminho que não perde nada: dado salvo, função que existe e coisa aprovada ficam como estão. Teste que não passa: desfaça só essa parte, anote e junte o resto. O que deixou de fazer vai no resumo. (fixa)
- No PC (sem essa variável), não rode testes até o dono pedir: só veja se compila. App de celular: ao terminar, instale do jeito do projeto ou com `adb install -r`; nunca desinstale. Diga no resumo o que ficou sem teste. (fixa)
- No PC, antes de compilar ou instalar, veja se há outra sessão no mesmo projeto (`ListAgents`, `git worktree list`). Havendo, só uma compila e instala: a primeira que avisar as outras por `SendMessage`. As outras fazem commit, param só o próprio build e mandam a ela o commit, as telas mudadas e se já compilou. Ela junta tudo, compila uma vez, devolve cada erro à sessão dona, instala uma vez e avisa todas. (fixa)
<!-- /kit:regras-do-dono -->

<!-- kit:impacto v1 -->
- Que testes a mudança alcança: `tools/py.sh tools/impacto.py --testes`. O mapa de quem usa o arquivo aparece sozinho ao abri-lo; o que a sua troca deixou sem uso sai na mesma mudança. O que ele não enxerga e o fim da mudança: `docs/kit/impacto.md`.
<!-- /kit:impacto -->
