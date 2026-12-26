#!/usr/bin/env bash
# Roda Python 3 em qualquer máquina: python3, python ou py, o primeiro que funcionar.
# motivo: no Windows o 'python3' é o atalho falso da Microsoft Store e os hooks do Claude Code falhavam em silêncio (18/11/2026).
for p in python3 python py; do
    if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)' >/dev/null 2>&1; then
        exec "$p" "$@"
    fi
done
echo "py.sh: nenhum Python 3 funcional (instale o Python 3 e deixe no PATH)" >&2
exit 127
