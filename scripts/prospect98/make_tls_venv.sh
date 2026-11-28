#!/usr/bin/env bash
# Isolated analysis environment on a maintained TLS stack (OpenSSL 3), certificate
# verification untouched. The CommandLineTools Python 3.9.6 links LibreSSL 2.8.3,
# which cannot handshake with TLS-1.3-only hosts (measured: ivalua.com,
# TLSV1_ALERT_PROTOCOL_VERSION; 9 retrieval failures across rounds w8/val/final).
#   scripts/prospect98/make_tls_venv.sh   -> ~/ie-venv312
set -euo pipefail
PY=/opt/homebrew/opt/python@3.12/bin/python3.12
V=$HOME/ie-venv312
[ -x "$PY" ] || { echo "brew install python@3.12 first"; exit 1; }
[ -d "$V" ] || "$PY" -m venv "$V"
"$V/bin/python" -m pip install -q --upgrade pip
# the same pinned dependencies the existing venv runs
"$HOME/intent-engine/.venv/bin/python" -m pip freeze | grep -v "^-e " > "$V/requirements.lock"
"$V/bin/python" -m pip install -q -r "$V/requirements.lock" || echo "WARN: some pins do not exist for 3.12; see pip output"
"$V/bin/python" -c "import ssl; assert ssl.HAS_TLSv1_3 and ssl.create_default_context().verify_mode == ssl.CERT_REQUIRED; print('ok', ssl.OPENSSL_VERSION)"
echo "use: PY=$V/bin/python scripts/prospect98/serve98.sh ... (serve98 honours PY)"
