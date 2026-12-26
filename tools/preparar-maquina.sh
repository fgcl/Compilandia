#!/usr/bin/env bash
# Prepara o projeto numa máquina nova (Linux, Windows com Git Bash, Claude na nuvem). Só cria o que falta; pode rodar de novo.
# motivo: 18/11/2026, o dono roda o mesmo projeto em PCs Linux, Windows e na nuvem. O que fica fora do git (SDK do Android, chave
# de depuração, hooks do git, JDK) faltava em cada máquina e quebrava o build ou a instalação no celular sem aviso.
set -u
cd "$(dirname "$0")/.." || exit 1
aviso() { echo "  AVISO: $*"; }
ok() { echo "  ok: $*"; }

echo "Preparando $(basename "$PWD") em $(uname -s)"

# Hooks do git versionados (caminho relativo, vale em qualquer máquina).
if [ -d tools/qualidade/hooks ]; then
    git config core.hooksPath tools/qualidade/hooks && ok "hooks do git ligados (core.hooksPath tools/qualidade/hooks)"
fi

# Scripts executáveis (o Windows não guarda o bit; no Linux e na nuvem faz falta).
git ls-files '*.sh' gradlew 2>/dev/null | while read -r f; do [ -f "$f" ] && chmod +x "$f" 2>/dev/null; done

if [ -f gradlew ] || [ -f settings.gradle.kts ] || [ -f settings.gradle ]; then
    # SDK do Android: local.properties não vai para o git.
    if [ -d app ] || [ -d composeApp ] || ls -d */src/main/AndroidManifest.xml >/dev/null 2>&1 || ls -d */*/src/main/AndroidManifest.xml >/dev/null 2>&1; then
        if grep -qs '^sdk.dir=' local.properties; then
            ok "local.properties já tem sdk.dir"
        else
            sdk=""
            for c in "${ANDROID_HOME:-}" "${ANDROID_SDK_ROOT:-}" "$HOME/Android/Sdk" "${LOCALAPPDATA:-}/Android/Sdk" "$HOME/AppData/Local/Android/Sdk" /opt/android-sdk /usr/lib/android-sdk; do
                [ -n "$c" ] && [ -d "$c/platforms" ] && { sdk="$c"; break; }
            done
            if [ -n "$sdk" ]; then
                command -v cygpath >/dev/null 2>&1 && sdk="$(cygpath -m "$sdk")"
                echo "sdk.dir=$sdk" >> local.properties && ok "local.properties criado com sdk.dir=$sdk"
            else
                aviso "SDK do Android não achado. Instale ou defina ANDROID_HOME; sem ele os módulos Android não compilam (a parte JVM compila)."
            fi
        fi
        # Chave de depuração: o Android só atualiza um app instalado se a chave for a mesma.
        chave="$HOME/.android/debug.keystore"
        if [ -f "$chave" ]; then
            ok "chave de depuração existe ($chave)"
            command -v keytool >/dev/null 2>&1 && keytool -list -keystore "$chave" -storepass android 2>/dev/null | grep -i 'fingerprint' | head -1 | sed 's/^/        /'
        else
            aviso "sem $chave: o Gradle vai criar uma chave nova e o APK desta máquina NÃO atualiza o app que o celular já tem (INSTALL_FAILED_UPDATE_INCOMPATIBLE). Para instalar no celular, copie a debug.keystore do PC Linux do dono para esse caminho. Para só compilar e testar (nuvem), ignore. Nunca desinstale o app para contornar."
        fi
    fi
    # JDK: o AGP e o Kotlin DSL não aceitam Java novo demais.
    if [ -f gradle/gradle-daemon-jvm.properties ]; then
        ok "JDK vem de gradle/gradle-daemon-jvm.properties ($(grep '^toolchainVersion' gradle/gradle-daemon-jvm.properties))"
    else
        v="$( (java -version 2>&1 | sed -n '1s/[^"]*"\([0-9]*\).*/\1/p') 2>/dev/null)"
        if [ -z "$v" ]; then aviso "java não achado: instale um JDK 17 ou 21 ou defina JAVA_HOME."
        elif [ "$v" -gt 21 ]; then aviso "Java $v pode ser novo demais para o AGP/Kotlin: se o build reclamar da versão do Java, aponte JAVA_HOME para um JDK 17 ou 21."
        else ok "java $v"; fi
    fi
fi

# Python: no Windows 'python3' costuma ser o atalho falso da Microsoft Store.
if command -v python3 >/dev/null 2>&1 && python3 -c 'import sys' >/dev/null 2>&1; then ok "python3 funciona"
elif command -v python >/dev/null 2>&1 && python -c 'import sys' >/dev/null 2>&1; then ok "python funciona (os hooks usam o script tools/py.sh se existir)"
else aviso "nenhum Python funcional; os verificadores em Python não rodam."; fi
echo "Pronto."
