import streamlit as st
import pandas as pd
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import hashlib
from datetime import datetime

# ============================================================
# CONFIGURAÇÕES
# ============================================================
st.set_page_config(page_title="Fiscalização de Campo", layout="wide")

SHEET_ID = "1lb5GjBpqbbgm_gTHlITdF1MyrNPQWCedRHhZoafnUEM"
SHEET_DENUNCIAS = "denuncias_registro"

# ============================================================
# AUTENTICAÇÃO
# ============================================================
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

USERS = {
    "Fiscal 1": {
        "password": hash_password("urb123"),
        "role": "fiscal"
    }
}

def login():
    st.title("🔐 Acesso Fiscal de Campo")

    user = st.text_input("Usuário")
    pwd = st.text_input("Senha", type="password")

    if st.button("Entrar"):
        if user in USERS and hash_password(pwd) == USERS[user]["password"]:
            st.session_state.user = user
            st.session_state.role = USERS[user]["role"]
            st.rerun()
        else:
            st.error("Usuário ou senha inválidos")

if "user" not in st.session_state:
    login()
    st.stop()

# ============================================================
# GOOGLE SHEETS
# ============================================================
def get_client():
    scope = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive"
    ]
    creds = ServiceAccountCredentials.from_json_keyfile_name(
        "service_account.json", scope
    )
    return gspread.authorize(creds)

def load_data(sheet_name):
    client = get_client()
    sheet = client.open_by_key(SHEET_ID).worksheet(sheet_name)
    data = sheet.get_all_records()
    return pd.DataFrame(data)

def update_full_sheet(sheet_name, df):
    client = get_client()
    sheet = client.open_by_key(SHEET_ID).worksheet(sheet_name)
    sheet.clear()
    sheet.update([df.columns.tolist()] + df.values.tolist())

# ============================================================
# INTERFACE
# ============================================================
st.title("🛠️ Fiscalização de Campo")

df = load_data(SHEET_DENUNCIAS)

if df.empty:
    st.info("Nenhuma denúncia encontrada.")
    st.stop()

# ============================================================
# FILTROS
# ============================================================
with st.expander("🔍 Filtros", expanded=False):
    c1, c2, c3 = st.columns(3)
    f_busca = c1.text_input("Busca geral")
    f_status = c2.selectbox(
        "Status",
        ["Todos", "Pendente", "Monitoramento", "Concluída"]
    )
    f_bairro = c3.text_input("Bairro")

df_filt = df.copy()

if f_bairro:
    df_filt = df_filt[
        df_filt["bairro"].astype(str).str.contains(f_bairro, case=False, na=False)
    ]

if f_status != "Todos":
    df_filt = df_filt[df_filt["status"] == f_status]

if f_busca:
    termo = f_busca.strip()
    if termo:
        mask = None
        for col in [
            "descricao", "bairro", "rua",
            "external_id", "origem"
        ]:
            if col in df_filt.columns:
                m = df_filt[col].astype(str).str.contains(
                    termo, case=False, na=False
                )
                mask = m if mask is None else mask | m
        if mask is not None:
            df_filt = df_filt[mask]

# ============================================================
# LISTAGEM (CARDS)
# ============================================================
st.write(f"Exibindo **{len(df_filt)}** resultados")

for _, row in df_filt.sort_values(by="id", ascending=False).iterrows():
    with st.container(border=True):
        col1, col2, col3, col4 = st.columns([1, 3, 1.5, 1])

        col1.markdown(
            f"**{row['external_id']}**\n\n{row['created_at'][:10]}"
        )

        col2.markdown(
            f"📍 **{row['bairro']}** - {row['rua']}, {row['numero']}\n\n"
            f"📝 _{row['descricao'][:120]}..._"
        )

        cor = (
            "orange" if row["status"] == "Pendente"
            else "blue" if "Monitoramento" in row["status"]
            else "green" if row["status"] == "Concluída"
            else "gray"
        )

        col3.markdown(f":{cor}[**{row['status']}**]")
        col3.caption(f"Fiscal: {row.get('fiscal_responsavel', '-')}")

        if col4.button("📝 Fiscalizar", key=f"fis_{row['id']}"):
            st.session_state.fiscalizar_id = row["id"]
            st.rerun()

# ============================================================
# FORMULÁRIO DE FISCALIZAÇÃO
# ============================================================
if "fiscalizar_id" in st.session_state:
    st.divider()
    st.subheader("🧾 Informações da Fiscalização")

    row = df[df["id"] == st.session_state.fiscalizar_id].iloc[0]

    with st.form("form_fiscalizacao"):
        info = st.text_area(
            "Informações da Fiscalização",
            value=row.get("informacoes_fiscalizacao", ""),
            height=220
        )

        status = st.selectbox(
            "Status",
            ["Pendente", "Monitoramento", "Concluída"],
            index=["Pendente", "Monitoramento", "Concluída"].index(row["status"])
        )

        salvar = st.form_submit_button("💾 Salvar")

    if salvar:
        df.loc[df["id"] == row["id"], "informacoes_fiscalizacao"] = info
        df.loc[df["id"] == row["id"], "status"] = status
        df.loc[df["id"] == row["id"], "fiscal_responsavel"] = st.session_state.user
        df.loc[df["id"] == row["id"], "data_fiscalizacao"] = datetime.now().strftime("%d/%m/%Y")

        update_full_sheet(SHEET_DENUNCIAS, df)
        st.success("Fiscalização registrada com sucesso!")
        del st.session_state.fiscalizar_id
        st.rerun()

# ============================================================
# LOGOUT
# ============================================================
st.sidebar.divider()
if st.sidebar.button("🚪 Sair"):
    st.session_state.clear()
    st.rerun()

