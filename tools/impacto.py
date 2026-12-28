#!/usr/bin/env python3
"""Mapa de impacto: quem usa cada arquivo, que testes cobrem e o que ficou sem uso. Lê o código na hora; sem internet e sem IA.

motivo: o agente quebrava coisa longe de onde mexia, rodava teste demais e deixava código velho para trás (pedido do dono, 27/12/2026).
uso: tools/py.sh tools/impacto.py <arquivo>...   o mapa de um arquivo
     tools/py.sh tools/impacto.py --testes       o comando com os testes do que mudou desde o último commit
     tools/py.sh tools/impacto.py --testes --todos --desde main    no fim: sem limite, e contando o que o ramo já commitou
     tools/py.sh tools/impacto.py --sobras       o que ninguém usa (candidatos: confira antes de apagar)
     tools/py.sh tools/impacto.py --uso          quantas vezes ajudou, quanto demorou (registro fica no .git)
     --hook é chamado pelo Claude Code: mapa ao abrir ou editar, sobras ao terminar
"""
import collections
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

VERSAO = 5  # mudou a leitura: suba, e o que estava guardado é refeito
FORA = {".ar-board", "node_modules", ".claude", "build", "dist", "out", "vendor", "generated"}
NOME = re.compile(r"[A-Za-z_$][\w$]*")
# Só abre comentário depois de espaço ou pontuação: `image/*` e `pasta/**` dentro de um texto engoliam o código até o próximo comentário.
SEM_COMENTARIO = re.compile(r"(?<![^\s(;,{])/\*.*?\*/|(?<![:\w'\"`/\\])//[^\n]*", re.S)
TS_TOPO = re.compile(r"^(?:export\s+)?(?:default\s+)?(?:declare\s+)?(?:abstract\s+)?(?:async\s+)?(?:function\*?|const|let|var|class|interface|type|enum)\s+([A-Za-z_$][\w$]*)", re.M)
TS_IMPORT = re.compile(r"(?:import|export)\s+(?:type\s+)?([^;'\"]*?)\s*from\s*['\"](\.[^'\"]+)['\"]|import\s*\(?\s*['\"](\.[^'\"]+)['\"]")
TS_MEMBRO = re.compile(r"^[ \t]+(?:(?:async|static|get|set|private|protected|public|readonly)\s+)*(#?[A-Za-z_$][\w$]*)\s*(?:<[^>\n]*>)?\([^\n]*\{", re.M)
KT_TOPO = re.compile(r"^(?:@[\w.]+(?:\([^\n]*?\))?\s+)*(?:(?:public|internal|private|expect|actual|abstract|open|sealed|data|value|inline|enum|annotation|suspend|operator|infix|tailrec|const|lateinit|external|fun)\s+)*(?:class|interface|object|fun|val|var|typealias)\s+(?:<[^>\n]*>\s*)?(?:[\w.<>?, *]+\.)?([A-Za-z_]\w*)", re.M)
KT_INTEIRO = re.compile(r"(?<![\w.])((?:[a-z]\w*\.){2,}[A-Za-z_]\w*)")  # com.casa.Peca usado sem import
KT_MEMBRO = re.compile(r"^[ \t]+(?:(?:public|internal|private|protected|suspend|inline|open)\s+)*fun\s+(?:<[^>\n]*>\s*)?(?:[\w.<>?]+\.)?([A-Za-z_]\w*)\s*\(", re.M)
KT_IMPORT = re.compile(r"^import\s+([\w.]+?)(\.\*)?(?:\s+as\s+(\w+))?\s*$", re.M)
LE_FONTE = re.compile(r"(?:import\.meta|__dirname|cwd\(\)|\bFile\(|Path\w*\()[^\n]*['\"`/]src\b")
NAO_MEMBRO = {"if", "for", "while", "switch", "catch", "function", "constructor", "return", "with", "main"}
SEM_TESTE = re.compile(r"\.md$|(?:^|/)(?:\.ar-board|\.claude|docs)/|(?:^|/)\.gitignore$")
DO_BUILD = re.compile(r"(?:^|/)(?:build-logic|buildSrc)/")
INICIO = time.perf_counter()
MAX_TESTES = 25
FONTE = {".ts", ".tsx", ".js", ".mjs", ".jsx", ".kt"}


def git(base, *args):
    r = subprocess.run(["git", "-C", str(base), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else ""


def pasta_git(base):
    return Path(git(base, "rev-parse", "--absolute-git-dir").strip() or tempfile.gettempdir())


def raiz(pasta):
    return next((p for p in [pasta, *pasta.parents] if (p / ".git").exists()), None)


def eh_teste(c):
    return bool(re.search(r"(^|/)(tests?|testes?|__tests__|\w*Test)/|\.(test|spec|teste)\.\w+$", c))


def roda(c):
    """Arquivo que o corredor de testes executa (e não só uma peça que os testes usam)."""
    return eh_teste(c) and bool(re.search(r"\.(test|spec|teste)\.\w+$|Tests?\.kt$", c))


def marca(texto):
    return hashlib.blake2b(re.sub(r"\s+", " ", texto).encode(), digest_size=6).hexdigest()


def nomes_da_lista(trecho):
    """`const a = 1, b = 2`: os outros nomes, só os que estão fora de parênteses e textos."""
    achados, fundo, i, aspas = [], 0, 0, ""
    while i < len(trecho):
        c = trecho[i]
        if aspas:
            if c == "\\":
                i += 1
            elif c == aspas:
                aspas = ""
        elif c in "'\"`":
            aspas = c
        elif c in "([{":
            fundo += 1
        elif c in ")]}":
            fundo -= 1
        elif c == ";" and fundo == 0:
            break
        elif c == "," and fundo == 0:
            m = re.match(r",\s*([A-Za-z_$][\w$]*)\s*(?::[^=\n]+)?=(?![=>])", trecho[i:i + 200])
            if m:
                achados.append(m[1])
        i += 1
    return achados


def le_arquivo(caminho, texto):
    """O que um arquivo declara, importa e cita. Só o que está na coluna 0 é símbolo; o resto pertence a ele."""
    kt = caminho.endswith(".kt")
    limpo = SEM_COMENTARIO.sub(lambda m: "\n" * m[0].count("\n"), texto)
    cabeca = list((KT_TOPO if kt else TS_TOPO).finditer(limpo))
    simbolos = {}
    fins = [m.start() for m in cabeca[1:]] + [len(limpo)]
    for m, fim in zip(cabeca, fins):
        corpo = limpo[m.start():fim]
        nomes = [m[1]] + ([] if kt or not re.match(r"(?:export\s+)?(?:const|let|var)\s", corpo) else nomes_da_lista(corpo))
        citados = set(NOME.findall(corpo)) - set(nomes[:1] if len(nomes) == 1 else [])
        for n in nomes:
            velho = simbolos.get(n)
            simbolos[n] = {"cita": sorted(citados - {n} | set(velho["cita"] if velho else ())), "marca": marca(corpo) + (velho["marca"] if velho else ""),
                           "livre": bool(re.search(r"@(?:Preview|Test|JvmStatic|Serializable)|\b(?:actual|expect)\b", limpo[max(0, m.start() - 80):m.end()]))}
    solto = limpo[:cabeca[0].start()] if cabeca else limpo
    imports, pacote = [], ""
    if kt:
        p = re.search(r"^package\s+([\w.]+)", limpo, re.M)
        pacote = p[1] if p else ""
        imports = [[m[1], bool(m[2]), m[3] or ""] for m in KT_IMPORT.finditer(limpo)]
        inteiros = {m[1] for m in KT_INTEIRO.finditer(re.sub(r"^(?:import|package)[^\n]*", "", limpo, flags=re.M))}
        imports += [[n, False, ""] for n in sorted(inteiros - {i[0] for i in imports})]
        solto = re.sub(r"^(?:import|package)[^\n]*", "", solto, flags=re.M)
    else:
        for m in TS_IMPORT.finditer(limpo):
            alvo = os.path.normpath(os.path.join(os.path.dirname(caminho), m[2] or m[3])).replace(os.sep, "/")
            nomes = [re.split(r"\s+as\s+", re.sub(r"^type\s+", "", x.strip())) for x in re.sub(r"[{}]", ",", m[1] or "*").split(",") if x.strip()]
            imports.append([alvo, [[n[0], n[-1]] for n in nomes], m[0].startswith("export")])
        solto = re.sub(TS_IMPORT, "", solto)
        # O que vem depois do último símbolo na coluna 0 (chamadas soltas) já está no corpo dele: erra para mais, nunca para menos.
    # Com anotação em cima (@Provides, @TypeConverter), quem chama é a biblioteca: o código não mostra.
    membros = [m[1] for m in (KT_MEMBRO if kt else TS_MEMBRO).finditer(limpo) if m[1].lstrip("#") not in NAO_MEMBRO and not (kt and re.search(r"@\w[^\n]*\n?\s*$", limpo[max(0, m.start() - 160):m.start(1)].rsplit("fun", 1)[0].rstrip(" \t")))]
    conta = collections.Counter(NOME.findall(limpo))
    return {"simbolos": simbolos, "solto": sorted(set(NOME.findall(solto))), "imports": imports, "pacote": pacote, "membros": membros,
            "conta": conta, "le_fonte": roda(caminho) and bool(LE_FONTE.search(limpo))}


class Mapa:
    def __init__(self, base):
        self.base = base
        self.arquivos = self._le()
        self._liga()

    def _le(self):
        lista = [c for c in git(self.base, "ls-files", "-z", "-co", "--exclude-standard").split("\0") if os.path.splitext(c)[1] in FONTE and not c.endswith(".d.ts") and not FORA & set(c.split("/"))]
        guarda = pasta_git(self.base) / "impacto.json"
        try:
            dados = json.loads(guarda.read_text(encoding="utf-8"))
            velhos = dados["arquivos"] if dados["versao"] == VERSAO else {}
        except (OSError, ValueError, KeyError):
            velhos = {}
        novos, mudou = {}, False
        for c in lista:
            try:
                st = (self.base / c).stat()
                chave = [st.st_mtime_ns, st.st_size]
                if c in velhos and velhos[c]["chave"] == chave:
                    novos[c] = velhos[c]
                    continue
                novos[c] = le_arquivo(c, (self.base / c).read_text(encoding="utf-8", errors="replace")) | {"chave": chave}
                mudou = True
            except OSError:
                continue
        if mudou or len(novos) != len(velhos):
            troca = guarda.with_suffix(f".{os.getpid()}")
            try:
                troca.write_text(json.dumps({"versao": VERSAO, "arquivos": novos}, separators=(",", ":")), encoding="utf-8")
                troca.replace(guarda)
            except OSError:
                pass  # sem lugar para guardar: só fica mais lento
        return novos

    def _liga(self):
        """usa[(arquivo, símbolo)] = quem cita. Símbolo '' é o código solto do arquivo."""
        self.usa = collections.defaultdict(set)
        pacotes = collections.defaultdict(lambda: collections.defaultdict(list))
        for c, a in self.arquivos.items():
            if c.endswith(".kt"):
                for s in a["simbolos"]:
                    pacotes[a["pacote"]][s].append(c)
        for c, a in self.arquivos.items():
            visto = self._visiveis_kt(c, a, pacotes) if c.endswith(".kt") else self._visiveis_ts(c, a)
            for quem, cita in [("", a["solto"]), *((s, d["cita"]) for s, d in a["simbolos"].items())]:
                for n in cita:
                    if n in a["simbolos"] and n not in visto:
                        self.usa[(c, n)].add((c, quem))
                    for alvo in visto.get(n, ()):
                        if alvo != (c, quem):
                            self.usa[alvo].add((c, quem))

    def _visiveis_ts(self, c, a):
        visto = collections.defaultdict(list)
        for alvo, nomes, repassa in a["imports"]:
            real = next((x for x in (alvo, alvo + ".ts", alvo + ".tsx", alvo + ".js", re.sub(r"\.js$", ".ts", alvo), alvo + "/index.ts") if x in self.arquivos), None)
            if not real:
                continue
            for original, aqui in nomes:
                todos = original == "*" or original not in self.arquivos[real]["simbolos"]
                for s in self.arquivos[real]["simbolos"] if todos else [original]:
                    visto[aqui].append((real, s))
                    if repassa or aqui == "*":
                        self.usa[(real, s)].add((c, ""))
        return visto

    def _visiveis_kt(self, c, a, pacotes):
        visto = collections.defaultdict(list)
        def abre(pacote):
            for s, donos in pacotes[pacote].items():
                visto[s] += [(d, s) for d in donos if (d, s) not in visto[s]]
        if a["pacote"] in pacotes:
            abre(a["pacote"])
        for nome, tudo, apelido in a["imports"]:
            if tudo and nome in pacotes:
                abre(nome)
                continue
            partes = nome.split(".")
            for i in range(len(partes) - 1, 0, -1):
                pacote, s = ".".join(partes[:i]), partes[i]
                if pacote in pacotes and s in pacotes[pacote]:
                    for n in {apelido or partes[-1], s}:
                        visto[n] += [(d, s) for d in pacotes[pacote][s]]
                    break
        return visto

    def usuarios(self, c):
        """arquivo -> quantos símbolos de `c` ele usa direto."""
        conta = collections.Counter()
        for s in self.arquivos.get(c, {}).get("simbolos", {}):
            for q in {q for q, _ in self.usa.get((c, s), ()) if q != c}:
                conta[q] += 1
        return conta

    def alcance(self, partida):
        visto, fila = dict.fromkeys(sorted(partida)), collections.deque(sorted(partida))
        while fila:
            no = fila.popleft()
            for q in sorted(self.usa.get(no, ())):
                if q not in visto:
                    visto[q] = None
                    if q[1]:  # código solto não é usado por ninguém
                        fila.append(q)
        return visto

    def testes_de(self, partida):
        """Do mais perto ao mais longe: quem usa direto vem primeiro."""
        perto = dict.fromkeys(c for c, _ in self.alcance(partida) if roda(c))
        return list(perto | dict.fromkeys(c for c, a in self.arquivos.items() if a["le_fonte"]))

    def mudados(self, desde=""):
        """Os símbolos diferentes do último commit (ou de onde o ramo saiu de `desde`), inclusive em arquivo novo.

        E os arquivos mudados que não dá para seguir: recurso, dado, build. Sem isto, mudar um JSON dizia "nenhum teste"."""
        partida, cegos, antes = set(), [], git(self.base, "merge-base", desde, "HEAD").strip() if desde else "HEAD"
        if not antes:
            sys.exit(f"impacto: não achei {desde} neste git")
        nomes = {linha[3:].strip('"') for linha in git(self.base, "status", "--porcelain", "--no-renames", "-uall").splitlines()}
        if desde:
            nomes |= set(git(self.base, "diff", "--name-only", "--no-renames", "-z", antes, "HEAD").split("\0"))
        for c in sorted(nomes):
            if c and (c not in self.arquivos and not SEM_TESTE.search(c) or DO_BUILD.search(c)):
                cegos.append(c)
            elif c in self.arquivos:
                velho = le_arquivo(c, git(self.base, "show", f"{antes}:{c}"))["simbolos"]
                novo = self.arquivos[c]["simbolos"]
                partida |= {(c, s) for s in novo if novo[s]["marca"] != velho.get(s, {}).get("marca")} | {(c, "")}
        return partida, cegos

    def sobras(self):
        """Símbolos que nenhum código do produto usa, e funções de dentro de classe citadas uma vez só no projeto."""
        conta, em_quantos, achados = collections.Counter(), collections.Counter(), {}
        for c, a in self.arquivos.items():
            conta.update(a["conta"])
            if not eh_teste(c):
                em_quantos.update(a["conta"].keys())
        outros = self._citados_fora()
        for c, a in self.arquivos.items():
            if eh_teste(c):
                continue
            for s, d in a["simbolos"].items():
                if d["livre"] or s == "main" or s in outros:
                    continue
                quem = {q for q in self.usa.get((c, s), ()) if q != (c, s)}
                if a["conta"].get(s, 0) > 1:
                    continue  # citado no próprio arquivo: tem uso, mesmo que de fora só o teste chame
                if c.endswith(".kt") and em_quantos[s] > (s in a["conta"]):
                    continue  # em Kotlin o mesmo nome em outro arquivo do produto pode ser este: na dúvida, não acusa
                if not quem:
                    achados[f"{c}:{s}"] = "ninguém usa"
                elif all(eh_teste(q) for q, _ in quem):
                    achados[f"{c}:{s}"] = "só teste usa"
            for n in a["membros"]:
                if conta[n.lstrip("#")] == 1 and n not in a["simbolos"] and n not in outros:
                    achados[f"{c}:{n}"] = "ninguém usa"
        return achados

    def _citados_fora(self):
        """Nomes que aparecem em manifesto, página ou build: ligação que o código não mostra."""
        nomes = set()
        for c in git(self.base, "ls-files", "-z", "*.xml", "*.html", "*.kts", "*.gradle", "package.json", "*.pro").split("\0"):
            p = self.base / c
            if c and p.is_file() and p.stat().st_size < 200_000:
                nomes.update(NOME.findall(p.read_text(encoding="utf-8", errors="replace")))
        return nomes


def juntos(base, c):
    """O que costuma entrar no mesmo commit: pega ligação que não está no código."""
    saida = git(base, "log", "-n", "40", "--format=%x00", "--name-only", "--full-diff", "--no-merges", "--", c)
    conta, total = collections.Counter(), 0
    for bloco in saida.split("\0")[1:]:
        nomes = {n for n in bloco.split("\n") if n}
        if len(nomes) <= 15:
            total += 1
            conta.update(nomes - {c})
    return [n for n, v in conta.most_common(4) if v >= 3 and v >= total * .4]


def classes_de(base, caminho):
    """As classes de um arquivo de teste: nem sempre têm o nome do arquivo, e um arquivo pode ter várias."""
    texto = (base / caminho).read_text(encoding="utf-8", errors="replace")
    return re.findall(r"^(?:(?:public|internal|open|abstract)\s+)*class\s+(\w+)", texto, re.M) or [Path(caminho).stem]


def comando(base, testes):
    if not testes:
        return ""
    if testes[0].endswith(".kt"):
        grupos = collections.defaultdict(list)
        for t in testes:
            m = re.match(r"(?:(.*?)/)?src/(\w+)/", t)
            if m:
                grupos[m[1] or ""].append((m[2], t))
        partes = []
        for modulo, lista in grupos.items():
            build = base / modulo / "build.gradle.kts"
            texto = build.read_text(encoding="utf-8") if build.is_file() else ""
            alvo = re.search(r"\bjvm\(\s*\"(\w+)\"", texto)
            multi = any((base / modulo / "src" / x).is_dir() for x in ("commonTest", "jvmTest", "desktopTest"))
            tarefa = f"{alvo[1] if alvo else 'jvm'}Test" if multi else "testDebugUnitTest" if re.search(r"^\s*android\s*\{", texto, re.M) else "test"
            partes.append((":" + modulo.replace("/", ":") if modulo else "") + f":{tarefa} " + " ".join(f"--tests '*.{n}'" for _, t in lista for n in classes_de(base, t)))
        return "./gradlew " + " ".join(partes)
    return "node --test " + " ".join(testes)


def curto(nomes, limite):
    nomes = list(nomes)
    return ", ".join(nomes[:limite]) + (f" (+{len(nomes) - limite})" if len(nomes) > limite else "")


def texto_do_mapa(mapa, c):
    a = mapa.arquivos.get(c)
    if not a:
        return ""
    usuarios = mapa.usuarios(c)
    produto = [q for q, _ in usuarios.most_common() if not eh_teste(q)]
    testes = [q for q, _ in usuarios.most_common() if roda(q)]
    por_simbolo = sorted(((len({q for q, _ in mapa.usa.get((c, s), ()) if q != c}), s) for s in a["simbolos"]), reverse=True)
    linhas = []
    if produto:
        linhas.append(f"Usado por {len(produto)}: {curto(produto, 5)}")
        linhas.append("Mais usados: " + ", ".join(f"{s} ({n})" for n, s in por_simbolo[:4] if n))
    if testes:
        linhas.append(f"Testes diretos: {curto(testes, 5)}")
    ja = set(produto) | set(testes)
    j = [n for n in juntos(mapa.base, c) if n not in ja]
    if j:
        linhas.append(f"Costuma mudar junto: {', '.join(j)}")
    return f"Impacto de {c}:\n" + "\n".join(linhas) if linhas else ""


def memoria(dados, base):
    nome = re.sub(r"[^\w-]", "", f"{dados.get('session_id', '')}-{dados.get('agent_id') or ''}-{hashlib.sha1(str(base).encode()).hexdigest()[:8]}")
    return Path(tempfile.gettempdir()) / f"impacto-{nome}.json"


def anota(base, **o):
    """Registro local de uso, dentro do .git: nunca sai do computador."""
    try:
        f = pasta_git(base) / "impacto-uso.jsonl"
        if f.exists() and f.stat().st_size > 1_000_000:
            f.write_text("".join(f.read_text(encoding="utf-8").splitlines(True)[-3000:]), encoding="utf-8")
        with f.open("a", encoding="utf-8") as g:
            g.write(json.dumps({"quando": int(time.time()), "ms": round((time.perf_counter() - INICIO) * 1000), **o}, ensure_ascii=False) + "\n")
    except OSError:
        pass


def resumo_do_uso(base):
    try:
        l = [json.loads(x) for x in (pasta_git(base) / "impacto-uso.jsonl").read_text(encoding="utf-8").splitlines()]
    except OSError:
        return "Ainda não foi usado aqui."
    de = lambda q: [x for x in l if x["o"] == q]
    meio = lambda v: sorted(v)[len(v) // 2] if v else 0
    mapas, testes, avisos, fim = de("mapa"), de("testes"), de("aviso"), de("depois")
    return "\n".join([
        f"Mapas mostrados: {len(mapas)}; no meio, {meio([x['ms'] for x in mapas])} ms e {meio([x['letras'] for x in mapas])} letras cada",
        f"Testes escolhidos: {len(testes)} vezes; no meio, {meio([x['n'] for x in testes])} de {meio([x['total'] for x in testes])} arquivos",
        f"Sobras avisadas: {sum(x['n'] for x in avisos)}; o agente resolveu na hora: {sum(x['resolvidas'] for x in fim)}"])


def entrada_arquivo(dados):
    entrada = dados.get("tool_input") or {}
    return entrada.get("command") or entrada.get("file_path") or ""


def relativo(dados, base):
    p = Path(os.path.normpath(Path(dados.get("cwd") or base) / entrada_arquivo(dados)))
    return p.relative_to(base).as_posix() if p.is_relative_to(base) else ""


def onde(dados, casa):
    """O projeto do arquivo aberto: numa cópia separada (worktree) vale o mapa da cópia, se ela tiver a ferramenta."""
    texto, pasta = entrada_arquivo(dados), Path(dados.get("cwd") or ".")
    if dados.get("tool_name") == "Bash":
        cd = re.match(r"\s*cd\s+(['\"]?)([^\s'\";&|]+)\1", texto)
        if cd:
            pasta = Path(os.path.normpath(pasta / os.path.expanduser(cd[2])))
            dados = {**dados, "cwd": str(pasta)}
        achado = re.search(r"(?<![\w.])/[\w./@-]+\.(?:tsx?|jsx?|mjs|kt)\b", texto)
        alvo = Path(achado[0]).parent if achado and not cd else pasta
    else:
        alvo = (pasta / texto).parent if texto else pasta
    if casa and alvo.resolve() == casa:
        return dados, casa
    base = raiz(alvo.resolve()) if alvo.is_dir() else None
    return dados, base if base and (base == casa or (base / "tools/impacto.py").is_file()) else None


def bases_da_conversa(dados):
    achadas = []
    for f in Path(tempfile.gettempdir()).glob(re.sub(r"-[0-9a-f]{8}\.json$", "-*.json", memoria(dados, "").name)):
        try:
            if re.fullmatch(r"[0-9a-f]{8}", f.stem.rsplit("-", 1)[1]):
                achadas.append(Path(json.loads(f.read_text(encoding="utf-8"))["base"]))
        except (OSError, ValueError, KeyError):
            continue
    return achadas


def arquivos_do_pedido(dados, base, mapa):
    entrada = dados.get("tool_input") or {}
    if dados.get("tool_name") == "Bash":
        citados = re.findall(r"[\w./@-]+\.(?:tsx?|jsx?|mjs|kt)\b", entrada.get("command", ""))
    else:
        citados = [entrada.get("file_path") or ""]
    pasta, achados = Path(dados.get("cwd") or base), []
    for x in citados:
        p = Path(os.path.normpath(pasta / x)) if x else None
        if p and p.is_relative_to(base) and p.relative_to(base).as_posix() in mapa.arquivos:
            achados.append(p.relative_to(base).as_posix())
    return list(dict.fromkeys(achados))


def hook(dados, base):
    evento, guarda = dados.get("hook_event_name"), memoria(dados, base)
    try:
        m = json.loads(guarda.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        m = None
    if evento in ("Stop", "SubagentStop"):
        if not m:
            return
        if dados.get("stop_hook_active"):
            if m.get("esperando"):
                agora = Mapa(base).sobras()
                anota(base, o="depois", resolvidas=sum(k not in agora for k in m["esperando"]))
                m["esperando"] = []
                guarda.write_text(json.dumps(m), encoding="utf-8")
            return
        if not m["tocados"]:
            return
        mapa = Mapa(base)
        novas = {k: v for k, v in mapa.sobras().items() if m["sobras"].get(k) != v and k not in m["avisadas"]}
        # Só o que esta conversa tocou: outra sessão na mesma pasta cuida do dela.
        novas = {k: v for k, v in novas.items() if k.rsplit(":", 1)[0] in m["tocados"] or k in m["usados"] and set(m["usados"][k]) & set(m["tocados"])}
        if novas:
            m["avisadas"] += list(novas)
            m["esperando"] = list(novas)
            anota(base, o="aviso", n=len(novas), quais=list(novas)[:10])
            guarda.write_text(json.dumps(m), encoding="utf-8")
            print(json.dumps({"decision": "block", "reason": "Ficou sem uso nesta mudança:\n" + "\n".join(f"- {k} ({v})" for k, v in list(novas.items())[:10])
                              + "\nSe foi a sua troca que deixou para trás, apague (com os testes que só existem para isso). Se precisa ficar, diga por quê em uma linha."}, ensure_ascii=False))
            return True
        return
    if m and dados.get("tool_name") == "Read" and (not re.search(r"\.(?:tsx?|jsx?|mjs|kt)$", entrada_arquivo(dados)) or relativo(dados, base) in m["vistos"]):
        return
    if evento != "SessionStart" and dados.get("tool_name") == "Bash" and not re.search(r"\.(?:tsx?|jsx?|mjs|kt)\b", entrada_arquivo(dados)):
        return
    mapa = Mapa(base)
    if m is None and dados.get("agent_id"):  # ajudante novo: o "antes" é o da conversa que o chamou
        try:
            mae = json.loads(memoria({**dados, "agent_id": ""}, base).read_text(encoding="utf-8"))
            m = {**mae, "vistos": [], "tocados": [], "avisadas": [], "esperando": []}
        except (OSError, ValueError):
            pass
    if m is None:
        m = {"base": str(base), "vistos": [], "tocados": [], "avisadas": [], "sobras": mapa.sobras(), "usados": {f"{c}:{s}": sorted({q for q, _ in quem}) for (c, s), quem in mapa.usa.items() if s}}
    if evento == "SessionStart":
        guarda.write_text(json.dumps(m), encoding="utf-8")
        return
    citados = arquivos_do_pedido(dados, base, mapa)
    if dados.get("tool_name") != "Read":
        m["tocados"] = sorted(set(m["tocados"]) | set(citados))
    if dados.get("tool_name") == "Bash":  # nome citado dentro de um texto colado não é arquivo aberto
        limpo = re.sub(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n.*?^\s*\1$", "", entrada_arquivo(dados), flags=re.S | re.M)
        citados = arquivos_do_pedido({**dados, "tool_input": {"command": limpo}}, base, mapa)
    novos = [c for c in citados if c not in m["vistos"] and not eh_teste(c)][:3]
    m["vistos"] += novos
    guarda.write_text(json.dumps(m), encoding="utf-8")
    textos = [t for t in (texto_do_mapa(mapa, c) for c in novos) if t]
    if textos:
        anota(base, o="mapa", arquivos=novos, letras=sum(map(len, textos)))
        print(json.dumps({"hookSpecificOutput": {"hookEventName": evento, "additionalContext": "\n".join(textos)
                          + "\nTestes do que você mudou: `tools/py.sh tools/impacto.py --testes`"}}, ensure_ascii=False))


def main():
    args = sys.argv[1:]
    if args[:1] == ["--hook"]:
        dados = json.load(sys.stdin)
        casa = raiz(Path(dados.get("cwd") or ".").resolve())
        if dados.get("hook_event_name") in ("Stop", "SubagentStop"):
            for base in bases_da_conversa(dados) or [casa]:
                if base and base.is_dir() and hook(dados, base):
                    break
            return 0
        dados, base = onde(dados, casa)
        if base:
            hook(dados, base)
        return 0
    base = raiz(Path.cwd().resolve()) or Path.cwd()
    mapa = Mapa(base)
    if args[:1] == ["--testes"]:
        desde = args[args.index("--desde") + 1] if "--desde" in args[:-1] else ""
        partida, cegos = mapa.mudados(desde)
        testes, todos = mapa.testes_de(partida) if partida else [], sum(roda(c) for c in mapa.arquivos)
        limite = len(testes) if "--todos" in args else MAX_TESTES
        anota(base, o="testes", n=len(testes), total=todos)
        resto = f"; só os {limite} mais perto. FALTAM {len(testes) - limite}: no fim rode com --todos" if len(testes) > limite else ""
        print(f"# {len(testes)} de {todos} arquivos de teste{resto}\n{comando(base, testes[:limite])}" if testes else "Nenhum teste alcança o código que mudou.")
        if cegos:
            print(f"# Não sei que testes cobrem: {curto(cegos, 5)}. Rode também os testes do módulo deles.")
    elif args[:1] == ["--uso"]:
        print(resumo_do_uso(base))
    elif args[:1] == ["--sobras"]:
        print("\n".join(f"{k} ({v})" for k, v in sorted(mapa.sobras().items())) or "Nada sem uso.")
    elif args:
        for x in args:
            p = Path(os.path.abspath(x))
            print(texto_do_mapa(mapa, p.relative_to(base).as_posix() if p.is_relative_to(base) else x) or f"{x}: ninguém usa direto, ou não é código que eu leio.")
    else:
        print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
