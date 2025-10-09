
import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime

# ==================== CONFIGURAÇÕES ====================
SHEET_URL = "https://docs.google.com/spreadsheets/d/1OJAEmNNhB4aZFqo6ucjD-5TBjJukc24N4MdKFYhvKnQ/edit?gid=265349822"
SHEET_NAME = "Programação"

# ==================== ACESSO GOOGLE SHEETS ====================
def get_sheet_data():
    try:
        scopes = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
        creds = Credentials.from_service_account_file("service.json", scopes=scopes)
        gc = gspread.authorize(creds)
        spreadsheet = gc.open_by_url(SHEET_URL)
        sheet = spreadsheet.worksheet(SHEET_NAME)
        data = sheet.get_all_values()
        # Garante que há linhas suficientes: cabeçalho em linha 5 (índice 4) e dados a partir da linha 6 (índice 5)
        if not data or len(data) < 6:
            return pd.DataFrame(), None
        header = [h.strip() for h in data[4]]
        df = pd.DataFrame(data[5:], columns=header)
        return df, header
    except Exception as e:
        st.error(f"Erro ao carregar planilha: {e}")
        return pd.DataFrame(), None

# ==================== DASHBOARD ====================
def main():
    st.set_page_config(page_title="Report de Carregamento - LPA-03", layout="wide", page_icon="⏱️")
    st.title("⏱️ Report de Carregamento - LPA-03")
    st.write("### Carregamento referente ao dia:", datetime.now().strftime("%d/%m/%Y"))

    df, header = get_sheet_data()
    if df.empty:
        st.warning("Nenhum dado encontrado na planilha ou planilha com menos de 6 linhas.")
        return

    # --- Padroniza nomes de coluna (mantém original para indexação) ---
    original_columns = list(df.columns)
    cols_upper = [c.strip().upper() for c in original_columns]

    # --- Identifica coluna STATUS ---
    status_col = None
    for i, cu in enumerate(cols_upper):
        if "STATUS" == cu or "STATUS" in cu:
            status_col = original_columns[i]
            break
    # fallback para coluna J (índice 9) se não encontrada por nome
    if status_col is None and len(original_columns) >= 10:
        status_col = original_columns[9]

    if status_col is None:
        st.error("Coluna 'Status' não encontrada (procure por STATUS ou use a coluna J).")
        return

    # --- Identifica coluna de pacotes: FORÇAR coluna E (índice 4) ---
    pacotes_col = None
    if len(original_columns) >= 5:
        pacotes_col = original_columns[4]  # coluna E
    else:
        # fallback: procurar por palavra 'PACOT' no cabeçalho
        for i, cu in enumerate(cols_upper):
            if "PACOT" in cu or "PACOTES" in cu or "QTD" in cu:
                pacotes_col = original_columns[i]
                break

    if pacotes_col is None:
        st.error("Coluna de pacotes não encontrada (esperada na coluna E).")
        return

    # --- Conversão segura dos valores de pacotes ---
    df[pacotes_col] = pd.to_numeric(df[pacotes_col].astype(str).str.replace('.', '').str.replace(',', '').str.strip(), errors="coerce").fillna(0)

    # --- Status limpo ---
    status_series = df[status_col].astype(str).str.strip().str.upper()

    # Máscaras
    ok_mask = status_series == "OK"
    noshow_mask = (status_series == "-") | (status_series == "") | (status_series == "NA") | (status_series == "NAN")

    # Totais
    total_rotas = len(df)
    total_pacotes = int(df[pacotes_col].sum()) if not df[pacotes_col].empty else 0
    rotas_carregadas = int(ok_mask.sum())
    rotas_nao_carregadas = int(noshow_mask.sum())
    # Caso existam valores que não se encaixam em OK nem noshow, consideramos como nao carregadas para somatório
    # Garantir consistência: se rotas_carregadas + rotas_nao_carregadas < total_rotas, os restantes entram em nao_carregadas
    restantes = total_rotas - (rotas_carregadas + rotas_nao_carregadas)
    if restantes > 0:
        rotas_nao_carregadas += restantes

    pacotes_carregados = int(df.loc[ok_mask, pacotes_col].sum())
    pacotes_nao_carregados = int(total_pacotes - pacotes_carregados)

    progresso = (rotas_carregadas / total_rotas * 100) if total_rotas > 0 else 0

    # ==================== LAYOUT ====================
    st.markdown("---")
    # Primeira linha de métricas
    c1, c2, c3 = st.columns([1.2, 1.2, 1.2])
    with c1:
        st.metric("📋 Total de Rotas", f"{total_rotas:,}".replace(",", "."))
    with c2:
        st.metric("📦 Total de Pacotes", f"{total_pacotes:,}".replace(",", "."))
    with c3:
        st.metric("% Carregadas", f"{progresso:.1f}%")

    # Segunda linha
    c4, c5, c6 = st.columns([1.2, 1.2, 1.2])
    with c4:
        st.success(f"✅ Rotas Carregadas: {rotas_carregadas:,}".replace(",", "."))
    with c5:
        st.error(f"❌ Rotas Não Carregadas: {rotas_nao_carregadas:,}".replace(",", "."))
    with c6:
        st.info(f"🛈 Restantes (contagem de verificação): {restantes:,}".replace(",", "."))

    # Terceira linha - pacotes
    c7, c8 = st.columns(2)
    with c7:
        st.success(f"📦 Pacotes Carregados: {pacotes_carregados:,}".replace(",", "."))
    with c8:
        st.error(f"📦 Pacotes Não Carregados: {pacotes_nao_carregados:,}".replace(",", "."))

    st.markdown("---")
    st.progress(progresso / 100)
    st.write(f"**Progresso geral:** {rotas_carregadas} / {total_rotas} — {progresso:.2f}%")

if __name__ == "__main__":
    main()
