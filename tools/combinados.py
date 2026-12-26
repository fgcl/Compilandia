#!/usr/bin/env python3
"""Guarda o que o dono aprovou e barra o commit que perde algum item.

motivo: o agente refazia uma tela pelo último pedido e sumia com o que já tinha sido aprovado (pedido do dono, 26/12/2026).
uso: tools/py.sh tools/combinados.py              confere tudo (sai com 1 se algo se perdeu)
     tools/py.sh tools/combinados.py <parte>      mostra os itens de uma parte
     --commit (pre-commit do git, qualquer ferramenta) confere o que está no stage
     --inicio (SessionStart) e --hook (PreToolUse) são chamados pelo Claude Code
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

LISTA = "docs/COMBINADOS.json"
ESTADOS = ("vale", "falta", "saiu")
COMMIT = re.compile(r"\bgit\b[^|;&\n]*\bcommit\b")


def raiz(pasta):
    """Pasta do projeto que contém `pasta`: numa worktree, a própria worktree."""
    for p in [pasta, *pasta.parents]:
        if (p / LISTA).is_file():
            return p
        if (p / ".git").exists():
            return None
    return None


def le(texto):
    itens = json.loads(texto)["itens"]
    ids = [i["id"] for i in itens]
    if len(ids) != len(set(ids)):
        raise ValueError("há dois itens com o mesmo id")
    return itens


def arquivos_de(item):
    return {p["arquivo"] for p in item.get("provas", [])} | set(item.get("arquivos", []))


def git(base, *args):
    r = subprocess.run(["git", "-C", str(base), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else ""


def do_disco(base):
    def ler(arquivo):
        p = base / arquivo
        return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
    return ler


def do_stage(base):
    return lambda arquivo: git(base, "show", f":./{arquivo}")


def antes(base):
    texto = git(base, "show", f"HEAD:./{LISTA}")
    return le(texto) if texto else []


def problemas(base, ler):
    velhos, texto = antes(base), ler(LISTA)
    if not texto:
        return [f"{LISTA} sumiu; traga o arquivo de volta"] if velhos else []
    itens = le(texto)
    achados, agora, textos = [], {i["id"]: i for i in itens}, {}
    for velho in velhos:
        novo = agora.get(velho["id"])
        if novo is None:
            achados.append(f"{velho['id']}: saiu da lista ({velho['o_que']}). Volte o item; se o dono mandou tirar, use estado 'saiu'")
        elif novo["o_que"] != velho["o_que"] and novo.get("pedido") == velho.get("pedido"):
            achados.append(f"{velho['id']}: o texto mudou sem 'pedido' novo com as palavras do dono")
        elif velho["estado"] == "vale" and novo["estado"] == "falta":
            achados.append(f"{velho['id']}: funcionava e virou 'falta' ({velho['o_que']})")
    for i in itens:
        if i["estado"] not in ESTADOS:
            achados.append(f"{i['id']}: estado '{i['estado']}' não existe; use {', '.join(ESTADOS)}")
        if i["estado"] == "saiu" and not i.get("pedido"):
            achados.append(f"{i['id']}: 'saiu' precisa de 'pedido' com as palavras do dono")
        if i["estado"] != "vale":
            continue
        if not i.get("provas"):
            achados.append(f"{i['id']}: 'vale' precisa de prova")
        for p in i.get("provas", []):
            arq = p["arquivo"]
            if arq not in textos:
                textos[arq] = ler(arq)
            if not p["texto"].strip() or p["texto"] not in textos[arq]:
                achados.append(f"{i['id']}: sumiu a prova \"{p['texto']}\" de {p['arquivo']} ({i['o_que']})")
    return achados


def linha(i):
    marca = {"vale": "", "falta": " [aprovado, AINDA FALTA]", "saiu": " [o dono mandou tirar]"}.get(i["estado"], "")
    return f"- {i['o_que']}{marca}"


def responde(evento, texto=None, barra=None):
    saida = {"hookEventName": evento}
    if texto:
        saida["additionalContext"] = texto
    if barra:
        saida.update(permissionDecision="deny", permissionDecisionReason=barra)
    print(json.dumps({"hookSpecificOutput": saida}, ensure_ascii=False))


def memoria(dados):
    """Arquivo com os itens já lembrados nesta conversa; cada subagente tem o seu."""
    nome = re.sub(r"[^\w-]", "", f"{dados.get('session_id', '')}-{dados.get('agent_id') or ''}")
    return Path(tempfile.gettempdir()) / f"combinados-{nome}.json"


def inicio(dados, base):
    memoria(dados).unlink(missing_ok=True)  # depois de compactar, lembra tudo de novo
    itens = [i for i in le((base / LISTA).read_text(encoding="utf-8")) if i["estado"] != "saiu"]
    if not itens:
        return
    partes = sorted({i["parte"] for i in itens})
    falta = [f"- {i['parte']}: {i['o_que']}" for i in itens if i["estado"] == "falta"]
    texto = (f"O dono aprovou {len(itens)} coisas neste projeto, em {LISTA}. Partes: {', '.join(partes)}. "
             "Resumo de conversa não substitui essa lista. Antes de mexer numa parte, rode "
             "`tools/py.sh tools/combinados.py <parte>`. Nada que funciona some ou fica escondido sem o sim dele; pedido novo que "
             "briga com um combinado: pergunte qual vale.")
    if (base / "tools/qualidade/hooks/pre-commit").is_file() and not git(base, "config", "core.hooksPath").strip():
        texto += "\nA trava do git está desligada nesta máquina; ligue com `git config core.hooksPath tools/qualidade/hooks`."
    if falta:
        texto += "\nAprovado e ainda não feito:\n" + "\n".join(falta)
    responde("SessionStart", texto)


def lembra(dados, base, caminhos):
    """Mostra os combinados dos arquivos tocados, uma vez por conversa."""
    guarda = memoria(dados)
    try:
        vistos = set(json.loads(guarda.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        vistos = set()
    itens = [i for i in le((base / LISTA).read_text(encoding="utf-8"))
             if i["id"] not in vistos and i["estado"] != "saiu" and arquivos_de(i) & caminhos]
    if not itens:
        return
    guarda.write_text(json.dumps(sorted(vistos | {i["id"] for i in itens})), encoding="utf-8")
    responde("PreToolUse", "O dono aprovou isto no que você está mexendo. Precisa continuar valendo; confira um por um:\n"
             + "\n".join(map(linha, itens)))


def recusa(achados):
    mais = f"\n- (+{len(achados) - 12})" if len(achados) > 12 else ""
    return ("Este commit perde algo que o dono aprovou:\n- " + "\n- ".join(achados[:12]) + mais
            + f"\nDevolva a função. Se ela só mudou de lugar, atualize a prova em {LISTA}. Tirar de vez: pergunte ao dono antes.")


def hook(dados, base):
    entrada = dados.get("tool_input") or {}
    if dados.get("tool_name") != "Bash":
        caminho = Path(entrada.get("file_path") or "").resolve()
        dono = raiz(caminho.parent) or base
        if caminho.is_relative_to(dono):
            lembra(dados, dono, {caminho.relative_to(dono).as_posix()})
        return
    if not COMMIT.search(entrada.get("command", "")):
        return
    achados = problemas(base, do_disco(base))
    if achados:
        return responde("PreToolUse", barra=recusa(achados))
    lembra(dados, base, {l[3:].strip('"') for l in git(base, "status", "--porcelain", "--no-renames").splitlines()})


def main():
    args = sys.argv[1:]
    if args and args[0] in ("--inicio", "--hook"):
        dados = json.load(sys.stdin)
        base = raiz(Path(dados.get("cwd") or ".").resolve())
        if base:
            try:
                (inicio if args[0] == "--inicio" else hook)(dados, base)
            except (ValueError, KeyError, TypeError) as erro:
                print(f"{LISTA} com defeito: {erro!r}. Conserte o arquivo antes de seguir.", file=sys.stderr)
                return 2 if COMMIT.search((dados.get("tool_input") or {}).get("command", "")) else 1
        return 0
    base = Path(__file__).resolve().parent.parent
    if args == ["--commit"]:
        try:
            achados = problemas(base, do_stage(base))
        except (ValueError, KeyError, TypeError) as erro:
            achados = [f"{LISTA} com defeito: {erro!r}"]
        if achados:
            print(recusa(achados), file=sys.stderr)
        return 1 if achados else 0
    if args:
        procura = " ".join(args).lower()
        itens = le((base / LISTA).read_text(encoding="utf-8"))
        achados = [i for i in itens if procura in i["parte"].lower()] or [i for i in itens if procura in json.dumps(i, ensure_ascii=False).lower()]
        print("\n".join(map(linha, achados)) or f"nada sobre '{procura}'; partes: {', '.join(sorted({i['parte'] for i in itens}))}")
        return 0
    achados = problemas(base, do_disco(base))
    print("\n".join(achados) or "combinados: tudo no lugar")
    return 1 if achados else 0


if __name__ == "__main__":
    sys.exit(main())
