# 4. USER INTERFACE (Streamlit)
# funge da client web per l'API FastAPI: permette di caricare il dataset, avviare la pipeline di addestramento/generazione, 
# ispezionare visivamente la qualità statistica e la privacy dei dati sintetici, e interrogare il dataset tramite l'analista LLM

# Avvio: streamlit run app.py
import base64
import io

import matplotlib.pyplot as plt
import pandas as pd
import requests
import streamlit as st

API = "http://127.0.0.1:8000"

st.title("Synthetic Data Sandbox (VAE)")

file = st.file_uploader("Trascina qui il file CSV", type="csv")

if file and st.button("Addestra e genera"):
    with st.spinner("Addestramento in corso..."):
        # avvia in sequenza le tre chiamate HTTP verso FastAPI: POST /upload → POST /train → GET /generate
        requests.post(f"{API}/upload", files={"file": (file.name, file.getvalue())}).raise_for_status()
        requests.post(f"{API}/train").raise_for_status()
        risposta = requests.get(f"{API}/generate")
        # garantisce che, se il backend restituisce un errore (es. HTTP 400 o 500), Streamlit interrompa subito l'esecuzione 
        # mostrando un messaggio chiaro invece di proseguire con dati vuoti
        risposta.raise_for_status()
    # In Streamlit, ogni volta che l'utente clicca su un menu a tendina o scrive nella chat, l'intero script viene rieseguito da capo. 
    # Salvare reale e sintetico dentro st.session_state evita di dover ri-addestrare il VAE a ogni interazione
    st.session_state.reale = pd.read_csv(io.BytesIO(file.getvalue()))
    st.session_state.sintetico = pd.read_csv(io.BytesIO(risposta.content))

if "sintetico" in st.session_state:
    reale = st.session_state.reale
    sintetico = st.session_state.sintetico

    st.header("Dati reali vs sintetici")
    # st.columns(2): Affianca le prime 10 righe del dataset originale e di quello sintetico per un controllo visivo immediato
    col1, col2 = st.columns(2)
    col1.dataframe(reale.head(10))
    col2.dataframe(sintetico.head(10))
    # st.download_button(...): Permette all'utente di scaricare localmente il file sintetico.csv per essere condiviso o usato per altri scopi
    st.download_button("Scarica dataset sintetico", sintetico.to_csv(index=False), "sintetico.csv")

    # Heatmap delle Correlazioni:
    st.header("Correlazione")
    # Crea due grafici affiancati (plt.subplots(1, 2)) con la matrice di correlazione (df.corr(numeric_only=True))
    fig, assi = plt.subplots(1, 2, figsize=(12, 5), layout="constrained")
    for ax, df, titolo in zip(assi, [reale, sintetico], ["Reali", "Sintetici"]):
        corr = df.corr(numeric_only=True)
        # Fisso vmin=-1, vmax=1 e cmap="coolwarm" su entrambi i grafici per garantire che 
        # lo stesso colore corrisponda allo stesso livello di correlazione sia nei dati reali che sintetici.
        immagine = ax.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1)
        ax.set_xticks(range(len(corr)), corr.columns, rotation=90)
        ax.set_yticks(range(len(corr)), corr.columns)
        ax.set_title(titolo)
    fig.colorbar(immagine, ax=assi)
    st.pyplot(fig)
    # evita che Matplotlib accumuli figure in RAM se l'utente cambia molte variabili dal menu a tendina
    plt.close(fig)

    # Distribuzione Univariata (Istogrammi sovrapposti):
    st.header("Distribuzione")
    # Tramite st.selectbox, l'utente sceglie una colonna numerica e visualizza due istogrammi sovrapposti con trasparenza (alpha=0.5)
    # Se le due campane si sovrappongono bene, il VAE ha appreso correttamente la distribuzione marginale della variabile.
    colonna = st.selectbox("Variabile", reale.select_dtypes("number").columns)
    fig, ax = plt.subplots()
    ax.hist(reale[colonna].dropna(), bins=30, alpha=0.5, label="Reali")
    ax.hist(sintetico[colonna], bins=30, alpha=0.5, label="Sintetici")
    ax.legend()
    st.pyplot(fig)
    plt.close(fig)

    # Privacy Check:
    st.header("Privacy check")
    identici = len(sintetico.merge(reale.drop_duplicates(), how="inner"))
    st.write(f"Record sintetici identici a quelli reali: {identici}")

    st.header("Chatbot")
    domanda = st.chat_input("Es: qual e' la correlazione tra Glucose e BMI?")
    if domanda:
        st.chat_message("user").write(domanda)
        with st.chat_message("assistant"):
            try:
                # Invia la domanda in JSON a POST /chat
                r = requests.post(f"{API}/chat", json={"testo": domanda})
                r.raise_for_status()
                esito = r.json()
                # Mostra sempre il codice Python generato dall'LLM (st.code(...))
                st.code(esito["codice"], language="python")
                if esito["errore"]:
                    st.error(esito["errore"])
                else:
                    # Se l'esecuzione nel backend va a buon fine, decodifica la stringa Base64 (base64.b64decode(esito["grafico"])) 
                    # e la visualizza direttamente come immagine (st.image)
                    st.image(base64.b64decode(esito["grafico"]))
            except requests.exceptions.ConnectionError:
                st.error("Backend non raggiungibile: assicurati che FastAPI sia avviato.")
            except requests.exceptions.HTTPError as e:
                st.error(f"Errore dal server: {e.response.text}")