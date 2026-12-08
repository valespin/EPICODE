# 3. ANALYTIC BACKEND (FastAPI) + analista LLM
# Usa FastAPI per orchestrare tutto il flusso (caricamento, addestramento, generazione) 
# e integra un analista dati basato su LLM che scrive ed esegue codice Python per generare grafici on-demand sui dati sintetici

# Avvio: uvicorn backend:app --port 8000
import base64
import io
import re

import matplotlib
# Fondamentale nei server web (senza schermo). Dice a Matplotlib di disegnare i grafici direttamente in memoria (file PNG/buffer) 
# invece di provare ad aprire una finestra grafica sul server, cosa che manderebbe in crash FastAPI
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import Response
from openai import OpenAI
from pydantic import BaseModel

from data_engine import preprocessing, ricostruisci
from generative_core import addestra, genera

import os

# Salvataggi
CARTELLA_OUTPUT = r"C:\Users\Valentina\fullstack_data_science\synthetic_data_sandbox""
os.makedirs(CARTELLA_OUTPUT, exist_ok=True)

# Usa la libreria ufficiale di OpenAI puntandola però a LM Studio in locale (localhost:1234)
client = OpenAI(base_url="http://localhost:1234/v1", api_key="lm-studio")
MODELLO = "openai/gpt-oss-20b"
# Per le API di OpenAI: client = OpenAI(api_key="...") e MODELLO = "nome del modello"

app = FastAPI(title="Synthetic Data Sandbox")

# dizionario globale in RAM che funge da "memoria di sessione" tra una chiamata API e l'altra
stato = {}


@app.post("/upload")
# Caricamento del file CSV (es. Pima)
def upload(file: UploadFile = File(...)):
    # Legge il CSV in Pandas
    df = pd.read_csv(io.BytesIO(file.file.read()))
    # svuota eventuali sessioni precedenti
    stato.clear()
    # chiama preprocessing(df) dal data_engine e salva X e info in stato
    stato["X"], stato["info"] = preprocessing(df)
    return {"righe": len(df), "colonne": list(df.columns)}


@app.post("/train")
def train():
    if "X" not in stato:
        raise HTTPException(400, "Carica prima il CSV")
    # Avvia addestra(stato["X"]) dal generative_core, salva il modello PyTorch addestrato in stato["model"]
    stato["model"], loss = addestra(stato["X"])
    # restituisce la loss finale
    return {"messaggio": "Addestramento completato", "loss": loss}


# finito l'addestramento, bisogna generare n pazienti sintetici
@app.get("/generate")
def generate():
    if "model" not in stato:
        raise HTTPException(400, "Addestra prima il VAE")
    # genera n = len(stato["X"]) pazienti sintetici (lo stesso numero del dataset originale).
    n = len(stato["X"])
    # chiama genera -> ricostruisci, salva il DataFrame risultante in stato["sintetico"]
    stato["sintetico"] = ricostruisci(genera(stato["model"], n), stato["info"])
    # lo restituisce come testo CSV scaricabile (media_type="text/csv").
    return Response(stato["sintetico"].to_csv(index=False), media_type="text/csv")


# Passa una domanda in linguaggio naturale (es. "Qual è l'età media dei pazienti diabetici?")
class Domanda(BaseModel):
    testo: str


# Controllo minimo prima di eseguire il codice scritto dall'LLM
VIETATE = r"import|__|open|exec|eval|\bos\b|\bsys\b|subprocess|read_|to_|savefig"


@app.post("/chat")
# invece di passare i dati all'LLM, gli passa solo lo schema delle colonne (df.dtypes.to_string()), garantendo privacy totale
def chat(domanda: Domanda):
    if "sintetico" not in stato:
        raise HTTPException(400, "Genera prima i dati sintetici")
    df = stato["sintetico"].copy()

    system_prompt = f"""Hai un DataFrame pandas chiamato df.
Colonne e tipi:
{df.dtypes.to_string()}
Rispondi solo con codice Python che usa df, pd e plt (gia' disponibili, senza import)
e crea un grafico matplotlib che risponde alla domanda. Metti il valore richiesto nel titolo."""

    risposta = client.chat.completions.create(
        model=MODELLO,
        messages=[{"role": "system", "content": system_prompt},
                  {"role": "user", "content": domanda.testo}],
    )
    codice = risposta.choices[0].message.content
    # le re.sub(...) puliscono l'output dell'LLM rimuovendo eventuali blocchi markdown (```python), righe di import (già forniti) e plt.show()
    codice = re.sub(r"```(python)?", "", codice)
    codice = re.sub(r"(?m)^(import|from) .*$|plt\.show\(\)", "", codice).strip()

    # Sicurezza (Sandboxing):  Prima di eseguire il codice generato dall'IA, controlla con una regex che non contenga comandi pericolosi 
    if re.search(VIETATE, codice):
        return {"codice": codice, "errore": "Codice non consentito", "grafico": None}

    try:
        plt.close("all")
        # (exec): esegue il codice passando {"__builtins__": {}, "df": df, "pd": pd, "plt": plt}
        # il codice dell'LLM può accedere solo ai tre oggetti esplicitamente concessi.
        exec(codice, {"__builtins__": {}, "df": df, "pd": pd, "plt": plt})
        # Salva la figura Matplotlib in un buffer in RAM (io.BytesIO())
        buffer = io.BytesIO()
        plt.savefig(buffer, format="png", bbox_inches="tight")
        # la codifica in Base64 (una stringa di testo che rappresenta l'immagine PNG)
        grafico = base64.b64encode(buffer.getvalue()).decode()
        # la invia al frontend Streamlit insieme al codice generato
        return {"codice": codice, "errore": None, "grafico": grafico}
    except Exception as e:
        return {"codice": codice, "errore": str(e), "grafico": None}