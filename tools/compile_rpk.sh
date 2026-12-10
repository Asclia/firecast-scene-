#!/bin/bash
# Compila todos os plugins da suíte em .rpk usando o rdk OFICIAL do Firecast
# rodando no Wine (Linux). Saída: dist/rpk/*.rpk
#
# Requisitos (Ubuntu/Debian):
#   sudo dpkg --add-architecture i386 && sudo apt update
#   sudo apt install innoextract wine wine32:i386 wine64 xvfb xauth rsync
#
# O script baixa o instalador do SDK (RDK3.7.b.exe) de firecast.app e extrai
# o rdk.exe com o innoextract (o instalador não é executado).
#
# Observação: em alguns ambientes o Wine 9.0 do Ubuntu quebra ao iniciar
# ("free(): invalid pointer" no wineserver) por causa de variáveis de ambiente
# herdadas; por isso o Wine roda aqui com um ambiente mínimo (env -i).
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${SCENESUITE_WORK:-$HOME/.cache/scenesuite-rdk}"
RDK_URL="https://firecast.app/downloads/RDK3.7.b.exe"
OUT="$REPO/dist/rpk"
mkdir -p "$WORK"

# 1. rdk.exe extraído do instalador oficial
if [ ! -f "$WORK/app/rdk.exe" ]; then
  echo "Baixando o SDK do Firecast..."
  curl -fsSL -o "$WORK/RDK.exe" "$RDK_URL"
  innoextract -s -d "$WORK" "$WORK/RDK.exe"
fi
RDK="$WORK/app/rdk.exe"

# 2. Wine com ambiente mínimo + display virtual
PREFIX="$WORK/wineprefix"
wine_clean() {
  env -i HOME="$HOME" PATH=/usr/bin:/bin LANG=C.UTF-8 WINEPREFIX="$PREFIX" WINEARCH=win32 WINEDEBUG=-all \
    xvfb-run -a "$@"
}
if [ ! -d "$PREFIX" ]; then
  echo "Preparando o Wine..."
  wine_clean wineboot -i >/dev/null 2>&1 || true
fi

# 3. Compila cada plugin numa cópia limpa (o repositório não é alterado)
python3 "$REPO/tools/build.py"
BUILD="$WORK/build"
rm -rf "$BUILD" "$OUT"
mkdir -p "$BUILD" "$OUT"
FAILED=()

for P in "$REPO"/plugins/*/; do
  P="${P%/}"
  N="$(basename "$P")"
  rsync -a --exclude sdk --exclude output "$P/" "$BUILD/$N/"
  cd "$BUILD/$N"
  wine_clean wine "$RDK" p >/dev/null 2>&1 || true
  # "rdk l" = compila + checagem completa; arquivos "__*" são ignorados pelo rdk
  wine_clean wine "$RDK" l > __lint.txt 2>&1 || true
  wine_clean wine "$RDK" c > __compile.txt 2>&1 || true

  if ls output/*.rpk >/dev/null 2>&1; then
    cp output/*.rpk "$OUT/"
    echo "OK   $N"
  else
    echo "FALHOU $N (o rdk não gerou o .rpk; rode 'rdk c' no Windows para ver a mensagem)"
    FAILED+=("$N")
  fi
done

echo
ls -la "$OUT"

if [ ${#FAILED[@]} -gt 0 ]; then
  echo "Falharam: ${FAILED[*]}"
  exit 1
fi
