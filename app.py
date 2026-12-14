import json
import os
import subprocess
import sys
from datetime import datetime
from hmac import compare_digest
from pathlib import Path

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError


APP_NAME = "Sx script projeto"
PROJECT_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = PROJECT_DIR / "scripts"
EVIDENCE_DIR = PROJECT_DIR / "evidence"
EVIDENCE_FILE = EVIDENCE_DIR / "events.jsonl"
REVIEWS_FILE = EVIDENCE_DIR / "reviews.json"
REVIEW_STATUSES = [
    "Pendente",
    "Em análise",
    "Suspeito - revisar",
    "Inconclusivo",
]


st.set_page_config(page_title=APP_NAME, page_icon="⌘", layout="wide")

st.markdown(
    """
    <style>
    .block-container { max-width: 1100px; padding-top: 2rem; }
    [data-testid="stSidebar"] { background: #111827; }
    [data-testid="stSidebar"] * { color: #f9fafb; }
    .script-card {
        border: 1px solid #374151;
        border-radius: 14px;
        padding: 1rem;
        margin-bottom: 1rem;
        background: #1f2937;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def authenticate() -> bool:
    try:
        configured_user = os.getenv("PANEL_USER") or st.secrets.get("PANEL_USER", "")
        configured_password = (
            os.getenv("PANEL_PASSWORD") or st.secrets.get("PANEL_PASSWORD", "")
        )
    except StreamlitSecretNotFoundError:
        configured_user = os.getenv("PANEL_USER", "")
        configured_password = os.getenv("PANEL_PASSWORD", "")

    if not configured_user or not configured_password:
        st.error("Configure PANEL_USER e PANEL_PASSWORD antes de iniciar o painel.")
        return False

    if st.session_state.get("authenticated"):
        return True

    st.title(APP_NAME)
    st.caption("Acesso protegido")

    with st.form("login"):
        username = st.text_input("Usuário")
        password = st.text_input("Senha", type="password")
        submitted = st.form_submit_button("Entrar", use_container_width=True)

    if submitted:
        valid_user = compare_digest(username, configured_user)
        valid_password = compare_digest(password, configured_password)
        if valid_user and valid_password:
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("Usuário ou senha inválidos.")

    return False


def available_scripts() -> list[Path]:
    if not SCRIPTS_DIR.exists():
        return []
    return sorted(
        (path for path in SCRIPTS_DIR.glob("*.py") if path.is_file()),
        key=lambda path: path.stem.lower(),
    )


def run_script(script: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        cwd=str(script.parent),
    )


def load_evidence() -> list[dict[str, object]]:
    if not EVIDENCE_FILE.exists():
        return []

    events: list[dict[str, object]] = []
    seen_ids: set[str] = set()
    required_fields = (
        "event_id",
        "timestamp",
        "player_id",
        "session_id",
        "signal",
        "summary",
    )

    try:
        with EVIDENCE_FILE.open(encoding="utf-8") as evidence_file:
            for line_number, line in enumerate(evidence_file, start=1):
                if not line.strip():
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError as error:
                    raise ValueError(
                        f"JSON inválido na linha {line_number} de {EVIDENCE_FILE.name}."
                    ) from error

                if not isinstance(event, dict):
                    raise ValueError(
                        f"A linha {line_number} precisa conter um objeto JSON."
                    )

                for field in required_fields:
                    if not isinstance(event.get(field), str) or not event[field].strip():
                        raise ValueError(
                            f"Campo '{field}' ausente ou inválido na linha {line_number}."
                        )

                timestamp = str(event["timestamp"]).replace("Z", "+00:00")
                try:
                    parsed_timestamp = datetime.fromisoformat(timestamp)
                except ValueError as error:
                    raise ValueError(
                        f"Timestamp inválido na linha {line_number}; use ISO 8601 com fuso."
                    ) from error
                if parsed_timestamp.utcoffset() is None:
                    raise ValueError(
                        f"Timestamp sem fuso horário na linha {line_number}."
                    )

                event_id = str(event["event_id"])
                if event_id in seen_ids:
                    raise ValueError(f"ID de evento duplicado: {event_id}.")
                seen_ids.add(event_id)
                events.append(event)
    except OSError as error:
        raise RuntimeError(f"Não foi possível ler {EVIDENCE_FILE}: {error}") from error

    return sorted(
        events,
        key=lambda event: datetime.fromisoformat(
            str(event["timestamp"]).replace("Z", "+00:00")
        ).timestamp(),
        reverse=True,
    )


def load_reviews() -> dict[str, str]:
    if not REVIEWS_FILE.exists():
        return {}
    try:
        reviews = json.loads(REVIEWS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Não foi possível ler {REVIEWS_FILE}: {error}") from error
    if not isinstance(reviews, dict) or any(
        not isinstance(event_id, str)
        or status not in REVIEW_STATUSES
        for event_id, status in reviews.items()
    ):
        raise ValueError(f"Formato inválido em {REVIEWS_FILE.name}.")
    return reviews


def save_reviews(reviews: dict[str, str]) -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    temporary_file = REVIEWS_FILE.with_suffix(".tmp")
    try:
        temporary_file.write_text(
            json.dumps(reviews, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary_file.replace(REVIEWS_FILE)
    except OSError as error:
        raise RuntimeError(f"Não foi possível salvar as revisões: {error}") from error


def render_evidence_page() -> None:
    st.title("Evidências anti-cheat")
    st.caption(
        "Registros de telemetria fornecidos pelo servidor do jogo; "
        "esta página não acessa processos nem extrai scripts."
    )

    try:
        events = load_evidence()
        reviews = load_reviews()
    except (RuntimeError, ValueError) as error:
        st.error(str(error))
        st.stop()

    if not events:
        st.info("Ainda não há registros. O servidor do jogo deve gravar eventos em:")
        st.code(str(EVIDENCE_FILE))
        st.markdown("Formato esperado: um objeto JSON por linha.")
        st.code(
            '{"event_id":"evt-001","timestamp":"2026-12-14T20:00:00Z",'
            '"player_id":"player-123","session_id":"match-456",'
            '"signal":"aim_anomaly","summary":"Evento sinalizado pelo servidor",'
            '"details":{"replay_id":"replay-456","reason":"Revisar o lance"}}',
            language="json",
        )
        return

    player_ids = sorted({str(event["player_id"]) for event in events})
    signals = sorted({str(event["signal"]) for event in events})
    player_filter = st.selectbox("Filtrar jogador", ["Todos", *player_ids])
    signal_filter = st.selectbox("Filtrar sinal", ["Todos", *signals])
    filtered_events = [
        event
        for event in events
        if (player_filter == "Todos" or event["player_id"] == player_filter)
        and (signal_filter == "Todos" or event["signal"] == signal_filter)
    ]

    st.metric("Eventos encontrados", len(filtered_events))
    st.dataframe(
        [
            {
                "Data/hora": event["timestamp"],
                "Jogador": event["player_id"],
                "Sessão": event["session_id"],
                "Sinal": event["signal"],
                "Resumo": event["summary"],
                "Revisão": reviews.get(str(event["event_id"]), "Pendente"),
            }
            for event in filtered_events
        ],
        use_container_width=True,
        hide_index=True,
    )

    if not filtered_events:
        return

    event_by_label = {
        f'{event["timestamp"]} — {event["player_id"]} — {event["signal"]} — {event["event_id"]}': event
        for event in filtered_events
    }
    selected_label = st.selectbox("Detalhes do evento", list(event_by_label))
    selected_event = event_by_label[selected_label]
    st.json(selected_event)

    event_id = str(selected_event["event_id"])
    current_status = reviews.get(event_id, "Pendente")
    selected_status = st.selectbox(
        "Status da revisão",
        REVIEW_STATUSES,
        index=REVIEW_STATUSES.index(current_status),
        key=f"review-{event_id}",
    )
    if selected_status != current_status:
        reviews[event_id] = selected_status
        try:
            save_reviews(reviews)
        except RuntimeError as error:
            st.error(str(error))
        else:
            st.success("Status da revisão salvo.")


if not authenticate():
    st.stop()

with st.sidebar:
    st.markdown("## " + APP_NAME)
    page = st.radio("Seção", ["Scripts", "Evidências anti-cheat"])
    st.caption("Scripts locais e telemetria autorizada")
    if st.button("Sair"):
        st.session_state.authenticated = False
        st.rerun()

if page == "Evidências anti-cheat":
    render_evidence_page()
    st.stop()

st.title("Scripts")
st.caption("Selecione um script permitido e execute localmente.")

scripts = available_scripts()
if not scripts:
    st.warning("Nenhum script foi encontrado em scripts/.")
    st.stop()

names = {script.stem.replace("_", " ").title(): script for script in scripts}
selected_name = st.selectbox("Script disponível", list(names))
selected_script = names[selected_name]

with st.container():
    st.markdown('<div class="script-card">', unsafe_allow_html=True)
    st.subheader(selected_name)
    st.code(selected_script.read_text(encoding="utf-8"), language="python")
    st.markdown("</div>", unsafe_allow_html=True)

if st.button("Executar script", type="primary", use_container_width=True):
    with st.spinner("Executando..."):
        try:
            result = run_script(selected_script)
        except subprocess.TimeoutExpired:
            st.error("O script excedeu o limite de 60 segundos.")
        else:
            if result.stdout:
                st.success("Saída padrão")
                st.code(result.stdout)
            if result.stderr:
                st.error("Erros")
                st.code(result.stderr)
            if result.returncode == 0:
                st.toast("Execução concluída")
            else:
                st.error(f"O script terminou com código {result.returncode}.")
