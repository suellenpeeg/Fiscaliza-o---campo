import streamlit as st
import pandas as pd
import hashlib
import time
from datetime import datetime
import pytz
import gspread
from google.oauth2.service_account import Credentials

# ============================================================
# CONFIGURAÇÕES
# ============================================================

st.set_page_config(
    page_title="Fiscalização de Campo",
    layout="wide"
)

FUSO_BR = pytz.timezone("America/Recife")

SPREADSHEET_ID = "1lb5GjBpqbbgm_gTHlITdF1MyrNPQWCedRHhZoafnUEM"
SHEET_DENUNCIAS = "denuncias_registro"

# ============================================================
# GOOGLE SHEETS (MESMA SERVICE ACCOUNT DO APP PRINCIPAL)
# ============================================================

@st.cache_resource
def get_client():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    creds = Credentials.from_service_account_info(
        st.secrets["gcp_service_account"],
        scopes=scopes
    )
    return gspread.authorize(creds)

client = get_client()

# ============================================================
# FUNÇÕES DE DADOS
# ============================================================

def load_data(sheet_name):
    ws = client.open_by_key(SPREADSHEET_ID).worksheet(sheet_name)
    data = ws.get_all_records()
    return pd.DataFrame(data)

def update_full_sheet(sheet_name, df):
    ws = client.open_by_key(SPREADSHEET_ID).worksheet(sheet_name)
    ws.clear()
    ws.update([df.columns.tolist()] + df.values.tolist())

# ============================================================
# AUTENTICAÇÃO
# ============================================================

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

USERS = {
    "Fiscal 1": {
        "password": hash_password("urb123"),
        "role": "fiscal"
    }
}

def autenticar(usuario, senha):
    user = USERS.get(usuario)
    if not user:
        return False
    return user["password"] == hash_password(senha)

# ============================================================
# LOGIN
# ============================================================

if "logado" not in st.session_state:
    st.session_state.logado = False

if not st.session_state.logado:
    st.title("🔐 Acesso do Fiscal de Campo")

    usuario = st.text_input("Usuário")
    senha = st.text_input("Senha", type="password")

    if st.button("Entrar"):
        if autenticar(usuario, senha):
            st.session_state.logado = True
            st.session_state.usuario = usuario
            st.rerun()
        else:
            st.error("Usuário ou senha inválidos")

    st.stop()

# ============================================================
# APP PRINCIPAL DO FISCAL
# ============================================================

st.title("🚧 Fiscalização de Campo")
st.caption(f"Logado como: {st.session_state.usuario}")

df = load_data(SHEET_DENUNCIAS)

if df.empty:
    st.info("Nenhuma OS encontrada.")
    st.stop()

# ============================================================
# FILTROS SIMPLES
# ============================================================

with st.expander("🔍 Filtros", expanded=False):
    c1, c2 = st.columns(2)
    f_busca = c1.text_input("Busca geral")
    f_status = c2.selectbox("Status", ["Todos"] + sorted(df["status"].dropna().unique().tolist()))

df_filt = df.copy()

if f_status != "Todos":
    df_filt = df_filt[df_filt["status"] == f_status]

if f_busca:
    termo = f_busca.strip()
    if termo:
        mask = (
            df_filt["external_id"].astype(str).str.contains(termo, case=False, na=False) |
            df_filt["bairro"].astype(str).str.contains(termo, case=False, na=False) |
            df_filt["rua"].astype(str).str.contains(termo, case=False, na=False) |
            df_filt["descricao"].astype(str).str.contains(termo, case=False, na=False)
        )
        df_filt = df_filt[mask]

# ============================================================
# LISTAGEM DAS OS (SEM PDF / SEM EXCLUIR)
# ============================================================

st.write(f"Exibindo **{len(df_filt)}** OS")

for _, row in df_filt.sort_values(by="id", ascending=False).iterrows():

    with st.container(border=True):
        col1, col2, col3 = st.columns([1, 3, 1])

        col1.markdown(f"### OS {row['external_id']}")
        col1.caption(row["created_at"])

        col2.markdown(
            f"📍 **{row['bairro']}** - {row['rua']}, {row['numero']}\n\n"
            f"📝 {row['descricao']}"
        )

        col3.markdown(f"**Status:** {row['status']}")

        # BOTÃO DE FISCALIZAÇÃO
        if st.button("📝 Preencher Fiscalização", key=f"fisc_{row['id']}"):
            st.session_state.edit_os = row["id"]
            st.rerun()

# ============================================================
# EDIÇÃO DE FISCALIZAÇÃO (ÚNICO CAMPO)
# ============================================================

if "edit_os" in st.session_state:
    os_id = st.session_state.edit_os

    idx_list = df.index[df["id"] == os_id].tolist()
    if not idx_list:
        st.error("OS não encontrada.")
        del st.session_state.edit_os
        st.stop()

    idx = idx_list[0]
    row = df.loc[idx]

    st.markdown("---")
    st.subheader(f"📝 Fiscalização – OS {row['external_id']}")

    info = st.text_area(
        "Informações da Fiscalização",
        value=str(row.get("informacoes_fiscalizacao", "")),
        height=220,
        placeholder="Relato do fiscal em campo..."
    )

    c1, c2 = st.columns(2)

    if c1.button("💾 Salvar Fiscalização"):
        agora = datetime.now(FUSO_BR).strftime("%d/%m/%Y %H:%M")
        texto_final = f"[{agora} - {st.session_state.usuario}]\n{info}"

        df.at[idx, "informacoes_fiscalizacao"] = texto_final
        update_full_sheet(SHEET_DENUNCIAS, df)

        st.success("Informações salvas com sucesso!")
        del st.session_state.edit_os
        time.sleep(1)
        st.rerun()

    if c2.button("Cancelar"):
        del st.session_state.edit_os
        st.rerun()
