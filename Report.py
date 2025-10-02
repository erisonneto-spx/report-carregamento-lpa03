
import os, re, unicodedata
from datetime import datetime
import pandas as pd, plotly.graph_objects as go, pytz, streamlit as st
import gspread
from oauth2client.service_account import ServiceAccountCredentials

st.set_page_config(page_title="Report de Carregamento - LPA-03", page_icon="⏱️", layout="wide")

SHEET_ID  = st.secrets.get("SHEET_ID", "1YgXPODqYgzlLfTxeue9yxu3KcD6cwue5ZowOkYluorY")
WORKSHEET = st.secrets.get("WORKSHEET", "Programação")
TZNAME    = st.secrets.get("TIMEZONE", "America/Belem")

SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly","https://www.googleapis.com/auth/drive.readonly"]

def authorize():
    if "gcp_service_account" in st.secrets:
        creds = ServiceAccountCredentials.from_json_keyfile_dict(dict(st.secrets["gcp_service_account"]), SCOPES)
        return gspread.authorize(creds)
    if os.path.exists("service.json"):
        creds = ServiceAccountCredentials.from_json_keyfile_name("service.json", SCOPES)
        return gspread.authorize(creds)
    st.error("Credenciais não configuradas."); st.stop()

ALIASES = {"Gaiola":["gaiola"],"Qtd Pct":["qtd pct","quantidade pct","qtd pac","qtd pacote","qtd pct."],"Status":["status","status rota","status da rota"],
           "Período":["periodo","turno","opsclock","ops clock"],"Data Exp.":["data exp","data exp.","data expedicao","data expedição"],"Data AT.":["data at","data at."]}
REQUIRED = ["Gaiola","Qtd Pct"]

def normalize(s):
    if s is None: return ""
    s = unicodedata.normalize("NFKD", str(s)); s = "".join(ch for ch in s if not unicodedata.combining(ch))
    import re as _re; return _re.sub(r"\s+"," ",s.strip()).lower()

def to_number(s):
    import re as _re
    return pd.to_numeric(s.astype(str).str.replace(r"[^0-9\-\,\.]", "", regex=True).str.replace(",",".",regex=False), errors="coerce")

def pick_header(values):
    best_i, best = None, -1
    for i, row in enumerate(values[:20]):
        rown=[normalize(c) for c in row]; score=0
        for _, aliases in ALIASES.items():
            for a in aliases:
                if a in rown: score+=1; break
        if score>best: best, best_i = score, i
    if best_i is None: return None, None
    header=values[best_i]; data=values[best_i+1:]
    df=pd.DataFrame(data, columns=header).dropna(how="all")
    df=df.loc[:, [c for c in df.columns if normalize(c)!=""]]
    return header, df

def build_map(cols):
    cols_norm={normalize(c):c for c in cols}; out={}
    for key, aliases in ALIASES.items():
        for a in aliases:
            if a in cols_norm: out[key]=cols_norm[a]; break
    return out

def br_int(n):
    try: return f"{int(n):,}".replace(",",".")
    except: return "0"

st.markdown("<style>body,.stApp{background:#0f1419;color:#e9eef3}.block-container{padding-top:10px}.badge{background:#2b2f36;color:#e9eef3;padding:8px 12px;border-radius:10px;border:1px solid #3a3f47;display:inline-flex;gap:8px;align-items:center;font-size:13px}.k-card{background:#1a1f26;border:1px solid #2b2f36;border-radius:14px;padding:18px}.k-title{color:#adb5bd;font-size:14px;margin-bottom:6px;display:flex;gap:8px;align-items:center}.k-value{font-weight:800;font-size:34px}.k-sub{color:#96a0aa;font-size:12px;margin-top:6px}.progress-wrap{background:#2b2f36;border-radius:999px;overflow:hidden;height:14px;border:1px solid #3a3f47}.progress-bar{height:100%}.bar-green{background:#2f9e44}.bar-red{background:#d94848}.center{text-align:center}</style>", unsafe_allow_html=True)

st.title("⏱️ Report de Carregamento - LPA-03")

try:
    gc = authorize(); sh = gc.open_by_key(SHEET_ID); ws = sh.worksheet(WORKSHEET); values = ws.get_all_values()
    if not values or len(values)<2: st.error("Planilha vazia ou sem dados."); st.stop()

    header, df = pick_header(values)
    if header is None: st.error("Não foi possível detectar o cabeçalho."); st.stop()

    name_map = build_map(df.columns); miss=[k for k in REQUIRED if k not in name_map]
    if miss: st.error("Colunas obrigatórias ausentes: " + ", ".join(miss)); st.stop()

    col_gaiola=name_map["Gaiola"]; col_qtd=name_map["Qtd Pct"]; col_status=name_map.get("Status"); col_per=name_map.get("Período")
    col_dataexp=name_map.get("Data Exp."); col_dataat=name_map.get("Data AT.")

    df[col_qtd]=to_number(df[col_qtd]).fillna(0)

    filtro=st.radio("Filtro:",["Geral","Carregamento AM","Carregamento PM"],horizontal=True)
    if col_per and col_per in df.columns:
        serie=df[col_per].astype(str)
        if filtro=="Carregamento AM": df=df[serie.str.contains("AM",na=False,case=False)]
        elif filtro=="Carregamento PM": df=df[serie.str.contains("PM",na=False,case=False)]

    import pandas as _pd
    mask_ok=_pd.Series(False,index=df.index)
    if col_per and col_per in df.columns: mask_ok=df[col_per].astype(str).str.contains("CARREG",case=False,na=False)
    if col_status and col_status in df.columns: mask_ok = mask_ok | df[col_status].astype(str).str.contains(r"ok|pass|final|conclu",case=False,na=False)

    total_rotas = df[col_gaiola].astype(str).str.strip().replace("", _pd.NA).dropna().nunique()
    rotas_ok = df.loc[mask_ok, col_gaiola].astype(str).str.strip().replace("", _pd.NA).dropna().nunique()
    rotas_pend = max(total_rotas - rotas_ok, 0); pacotes = df.loc[mask_ok, col_qtd].sum()

    perc_ok=(rotas_ok/total_rotas*100) if total_rotas else 0.0
    meta=0.95; meta_qtd=round(total_rotas*meta)
    progresso_meta=min((rotas_ok/meta_qtd*100) if meta_qtd else 0.0,100.0)
    faltam=max(meta_qtd-rotas_ok,0)

    def try_parse_date(s):
        for fmt in ("%d/%m/%Y","%Y-%m-%d","%d-%m-%Y"):
            try:
                return datetime.strptime(s, fmt)
            except:
                pass
        return None

    ref_date=""; cands=[]
    for col in [col_dataexp, col_dataat]:
        if col and col in df.columns:
            parsed=df[col].astype(str).apply(try_parse_date).dropna()
            if len(parsed): cands.append(parsed.max())
    if cands: ref_date=max(cands).strftime("%d/%m/%Y")

    now_local=datetime.now(pytz.timezone(TZNAME)).strftime("%H:%M:%S")
    st.markdown(f'<div class="badge">⏰ Última atualização: <b>{now_local}</b></div>', unsafe_allow_html=True)
    subt=f'Carregamento referente ao dia: {ref_date} — {filtro}' if ref_date else f'Referente a — {filtro}'
    st.markdown(f'<div class="center" style="color:#cbd3da;margin:10px 0 16px;">📄 {subt}</div>', unsafe_allow_html=True)

    c1,c2=st.columns(2)
    with c1: st.markdown(f'<div class="k-card"><div class="k-title">📃 Total de Rotas</div><div class="k-value">{br_int(total_rotas)}</div></div>', unsafe_allow_html=True)
    with c2: st.markdown(f'<div class="k-card"><div class="k-title">📦 Pacotes Expedidos</div><div class="k-value">{br_int(pacotes)}</div></div>', unsafe_allow_html=True)

    c3,c4=st.columns(2)
    with c3: st.markdown(f'<div class="k-card" style="background:#1f3d27;border-color:#2b5b39;"><div class="k-title">✅ Carregadas</div><div class="k-value">{br_int(rotas_ok)}</div></div>', unsafe_allow_html=True)
    with c4: st.markdown(f'<div class="k-card" style="background:#3b1f21;border-color:#5e2a2f;"><div class="k-title">❌ Não Carregadas</div><div class="k-value">{br_int(rotas_pend)}</div></div>', unsafe_allow_html=True)

    st.markdown(f'<div class="k-title">⏱️ Progresso geral: {br_int(rotas_ok)} / {br_int(total_rotas)} — {perc_ok:.2f}%</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="progress-wrap"><div class="progress-bar bar-green" style="width:{perc_ok:.4f}%;"></div></div>', unsafe_allow_html=True)
    st.markdown("<br/>", unsafe_allow_html=True)

    st.markdown(f'<div class="k-title">🎯 Meta 95% ({br_int(meta_qtd)} rotas): <b>{progresso_meta:.2f}%</b></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="k-sub">🧮 Rotas faltando: {br_int(faltam)}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="progress-wrap"><div class="progress-bar bar-red" style="width:{progresso_meta:.4f}%;"></div></div>', unsafe_allow_html=True)

    with st.expander("Ver gráfico (opcional)"):
        fig = go.Figure(data=[go.Pie(labels=["Carregadas","Pendentes"], values=[rotas_ok,max(total_rotas-rotas_ok,0)], hole=0.65, textinfo="none")])
        fig.update_layout(height=300, margin=dict(l=10,r=10,t=10,b=10), annotations=[dict(text=f"{perc_ok:.1f}%", x=0.5,y=0.5, showarrow=False, font_size=22)])
        st.plotly_chart(fig, use_container_width=True)

    if st.button("🔄 Atualizar"): st.rerun()
except Exception as e:
    st.error(f"Erro: {e}")
