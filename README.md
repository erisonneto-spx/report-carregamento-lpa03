# Report de Carregamento - LPA-03

Painel Streamlit para acompanhar rotas programadas e carregadas.

## Rodar local
1. `pip install -r requirements.txt`
2. Adicione `service.json` (chave da Service Account) **ou** configure `st.secrets`.
3. `streamlit run Report.py`

## Deploy no Streamlit Cloud
Cole em **Secrets**:
```toml
[gcp_service_account]
# ... campos da sua service account ...
SHEET_ID = "1YgXPODqYgzlLfTxeue9yxu3KcD6cwue5ZowOkYluorY"
WORKSHEET = "Programação"
TIMEZONE  = "America/Belem"
```
