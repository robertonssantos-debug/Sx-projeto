# Painel de Scripts

Painel web local com login e execução controlada de scripts Python.

## Instalação

```bash
cd /root/script-panel
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Executar

```bash
export PANEL_USER="admin"
export PANEL_PASSWORD="uma-senha-forte"
streamlit run app.py --server.address=0.0.0.0
```

Abra `http://localhost:8501`.

Somente arquivos `.py` colocados diretamente na pasta `scripts/` aparecem no painel.
Cada script tem limite de 60 segundos. Adicione apenas scripts confiáveis.

## Evidências anti-cheat

A seção **Evidências anti-cheat** lê registros JSON Lines de
`evidence/events.jsonl`, um objeto JSON por linha. O jogo deve gerar esses dados
por meio de telemetria autorizada do servidor; o painel não acessa processos do
jogo nem extrai código de cheats.

Campos obrigatórios: `event_id`, `timestamp` (ISO 8601 com fuso horário),
`player_id`, `session_id`, `signal` e `summary`. Um objeto opcional `details`
pode guardar contexto, como um identificador de replay:

```json
{"event_id":"evt-001","timestamp":"2026-12-14T20:00:00Z","player_id":"player-123","session_id":"match-456","signal":"aim_anomaly","summary":"Evento sinalizado pelo servidor","details":{"replay_id":"replay-456","reason":"Revisar o lance"}}
```

O painel permite filtrar eventos e salvar o status da revisão em
`evidence/reviews.json`. O registro deve ser corroborado com os logs/replays
originais do servidor; a visualização, por si só, não valida uma trapaça.

## Publicar no Streamlit Community Cloud

1. Envie este repositório ao GitHub e conecte sua conta em
   [share.streamlit.io](https://share.streamlit.io/).
2. Crie um app selecionando o repositório, a branch `main` e `app.py`.
3. Nas configurações do app, adicione estes Secrets com valores próprios:

   ```toml
   PANEL_USER = "seu-usuario"
   PANEL_PASSWORD = "uma-senha-forte"
   ```

O painel também aceita essas credenciais por variáveis de ambiente quando
executado localmente.

**Importante:** no plano grátis, o app pode dormir quando não estiver em uso e
o sistema de arquivos local não é armazenamento permanente. Os registros
`events.jsonl` e `reviews.json` não devem ser usados como evidências reais em
produção até integrar armazenamento persistente e a telemetria do servidor do
jogo.
