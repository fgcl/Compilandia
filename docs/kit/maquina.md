## Em outra máquina (Windows, outro Linux, nuvem)

O dono roda o mesmo projeto em vários lugares. Na primeira vez em cada máquina, rode `bash tools/preparar-maquina.sh`: ele cria o
que não vai para o git (`local.properties` com o SDK, os hooks do git) e avisa o que falta (JDK, chave, Python).

- **Chave do celular.** O APK só atualiza o app instalado se for assinado com a mesma chave. Use sempre a `~/.android/debug.keystore`
  do PC Linux do dono (pendrive ou nuvem privada, nunca o git); o SHA-256 dela começa com `9E:7D:A6:1C` (`keytool -list -keystore
  ~/.android/debug.keystore -storepass android`). A nuvem só compila e testa; instalar no celular é do Linux ou do Windows com essa
  chave. Nunca desinstale o app para trocar de chave: apaga os dados dele.
- **JDK.** Sem caminho de JDK no `gradle.properties`: o JDK vem de `gradle/gradle-daemon-jvm.properties` ou do `JAVA_HOME`.
- **Caminhos.** Sem `/home/<usuário>` nem `C:\` em arquivo versionado: use caminho relativo à raiz, `$HOME` ou variável de ambiente.
- **Python nos hooks.** Chame por `tools/py.sh`, nunca `python3` direto (no Windows ele é o atalho falso da Microsoft Store).
- **Scripts.** Todo `.sh` com fim de linha LF (o `.gitattributes` cuida) e bit executável no git (`git update-index --chmod=+x`).
- **Segredos e chaves** ficam fora do git; o que o projeto precisa tem o caminho em `~/.gradle/gradle.properties`.
