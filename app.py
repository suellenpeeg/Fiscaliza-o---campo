import streamlit as st
import pandas as pd
from datetime import datetime
import pytz

# ============================================================
# CONFIGURAÇÕES
# ============================================================
st.set_page_config(page_title="Fiscalização URB", layout="wide")

FUSO_BR = pytz.timezone("America/Recife")

SHEET_DENUNCIAS = "denuncias_registro"

# ============================================================
# FUNÇÕES DE DADOS (ADAPTE À SUA IMPLEMENTAÇÃO)
# ============================================================
def load_data(sheet_name):
    # sua função real aqui
    return pd.read_csv("denuncias.csv")  # EXEMPLO

def update_full_sheet(sheet_name, df):
    # sua função real aqui
    df.to_csv("denuncias.csv", index=False)

# ============================================================
# LOGIN SIMPLIFICADO (EXEMPLO)
# ============================================================
if "user_info" not in st.session_state:
    st.session_state.user_info = None

if not st.session_state.user_info:
    st.title("🔐 Acesso ao Sistema")

    nome = st.text_input("Nome")
    perfil = st.selectbox("Perfil", ["fiscal", "admin"])

    if st.button("Entrar"):
        st.session_state.user_info = {
            "name": nome,
            "role": perfil
        }
        st.rerun()

user_info = st.session_state.user_info

# ============================================================
# CARREGAR DADOS
# ============================================================
df = load_data(SHEET_DENUNCIAS)

if df.empty:
    st.warning("Nenhuma denúncia encontrada.")
    st.stop()

# ============================================================
# PERFIL FISCAL
# ============================================================
if user_info["role"] == "fiscal":

    st.title("👷 Fiscal de Campo")
    st.caption("Acesso restrito para preenchimento de fiscalização")

    # LISTAGEM SIMPLES
    for _, row in df.sort_values(by="id", ascending=False).iterrows():
        with st.container(border=True):
            st.markdown(f"### OS {row['external_id']}")
            st.write(row["descricao"])
            st.caption(f"{row['rua']} - {row['bairro']}")

            if st.button("📝 Preencher Fiscalização", key=f"fis_{row['id']}"):
                st.session_state.fiscal_id = row["id"]
                st.rerun()

    # ========================================================
    # FORMULÁRIO DE FISCALIZAÇÃO
    # ========================================================
    if "fiscal_id" in st.session_state:
        st.markdown("---")
        st.subheader("📝 Informações da Fiscalização")

        idx = df.index[df["id"] == st.session_state.fiscal_id][0]
        row = df.loc[idx]

        with st.form("form_fiscalizacao"):
            data_vistoria = st.date_input("Data da Vistoria")
            hora_vistoria = st.time_input("Hora da Vistoria")

            resultado = st.selectbox(
                "Resultado da Fiscalização",
                ["Irregular", "Regular", "Notificado"]
            )

            informacoes = st.text_area(
                "Informações da Fiscalização",
                value=str(row.get("informacoes_fiscalizacao", "")),
                height=180
            )

            if st.form_submit_button("💾 Salvar"):
                df.at[idx, "data_vistoria"] = data_vistoria.strftime("%d/%m/%Y")
                df.at[idx, "hora_vistoria"] = hora_vistoria.strftime("%H:%M")
                df.at[idx, "resultado_fiscalizacao"] = resultado
                df.at[idx, "informacoes_fiscalizacao"] = informacoes
                df.at[idx, "fiscal_responsavel"] = user_info["name"]
                df.at[idx, "data_registro_fiscal"] = datetime.now(FUSO_BR).strftime("%d/%m/%Y %H:%M")

                update_full_sheet(SHEET_DENUNCIAS, df)

                del st.session_state.fiscal_id
                st.success("Fiscalização registrada com sucesso!")
                st.rerun()

    st.stop()

# ============================================================
# PERFIL ADMIN / SISTEMA PRINCIPAL
# ============================================================
st.title("🗂️ Sistema Administrativo")

st.write(f"Total de registros: {len(df)}")

for _, row in df.sort_values(by="id", ascending=False).iterrows():
    with st.container(border=True):
        col1, col2 = st.columns([3, 2])

        col1.markdown(f"### OS {row['external_id']}")
        col1.write(row["descricao"])
        col1.caption(f"{row['rua']} - {row['bairro']}")

        col2.markdown("**Fiscalização:**")
        col2.write(row.get("informacoes_fiscalizacao", "— não preenchido —"))
        col2.caption(
            f"Fiscal: {row.get('fiscal_responsavel','')} | "
            f"{row.get('data_vistoria','')} {row.get('hora_vistoria','')}"
        )
