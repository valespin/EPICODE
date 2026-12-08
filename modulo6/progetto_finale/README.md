# Synthetic Data Sandbox (VAE)

Piattaforma full-stack per la generazione, la validazione statistica e l'analisi conversazionale di **dati tabellari sintetici** a partire da dataset sensibili (dati clinici).

Il sistema addestra un **Variational Autoencoder (VAE)** in PyTorch per apprendere la distribuzione latente dei dati originali e generare nuovi record anonimi, permettendo poi di interrogarli in linguaggio naturale tramite un **LLM locale** senza mai esporre i record reali.

---

## Architettura del Sistema

Il progetto è strutturato in 4 moduli disaccoppiati e un file README.md:
1. data_engine.py --> Preprocessing, scaling e ricostruzione inversa
2. generative_core.py --> Architettura VAE (PyTorch), training e sampling
3. backend.py --> API REST (FastAPI) + Analista LLM sandboxed
4. app.py  --> Dashboard interattiva e chat (Streamlit)

### Dettaglio dei Componenti
1. **Data Engine (`data_engine.py`)**:
   * Rimuove colonne interamente vuote e gestisce i valori nulli (`NaN`) tramite **mediana** (variabili numeriche, robusta agli outlier) e **moda** (variabili categoriche/binarie).
   * Normalizza le feature numeriche in `[0, 1]` con `MinMaxScaler` e codifica le categoriche con `OneHotEncoder`.
   * Implementa la funzione inversa (`ricostruisci`) con clipping di sicurezza `[0, 1]` e ripristino dei tipi interi originali.

2. **Generative Core (`generative_core.py`)**:
   * **Encoder**: Comprime il vettore di input in uno spazio latente 8-dimensionale parametrizzato da media e log-varianza.
   * **Reparameterization Trick**: Campiona z per consentire la backpropagation.
   * **Decoder**: Ricostruisce i dati tramite strati densi (`ReLU`) e attivazione finale `Sigmoid`.
   * **Loss Function (beta-VAE)**: Combina *Reconstruction Loss* (MSE) e *KL Divergence* pesata con beta = 0.01 per prevenire il *posterior collapse* sui dati tabellari.

3. **Analytic Backend (`backend.py`)**:
   * Espone gli endpoint REST `/upload`, `/train`, `/generate` e `/chat` tramite **FastAPI**.
   * **Privacy & Security**: L'endpoint `/chat` invia all'LLM (ospitato in locale su **LM Studio**) *esclusivamente* lo schema delle colonne (`dtypes`), mai i dati. Il codice Python generato dall'LLM viene filtrato tramite regex e eseguito in un ambiente isolato (`exec` senza `__builtins__`) per produrre grafici Matplotlib codificati in Base64.

4. **User Interface (`app.py`)**:
   * Interfaccia web in **Streamlit** per caricare il CSV, avviare l'addestramento, scaricare il dataset sintetico e verificare:
     * **Fedeltà statistica**: Confronto affiancato delle matrici di correlazione (Heatmap) e sovrapposizione degli istogrammi delle singole variabili.
     * **Privacy Check**: Conteggio dei record sintetici identici agli originali (*Exact Match = 0*).
     * **Chatbot Analitico**: Interfaccia conversazionale con visualizzazione del codice generato e del grafico risultante.

---

## Requisiti e Installazione

### 1. Dipendenze Python
Assicurati di avere Python 3.10+ installato, quindi installa le librerie necessarie:

```bash
pip install numpy pandas scikit-learn torch fastapi uvicorn python-multipart openai pydantic matplotlib requests streamlit
```

### 2. Configurazione LLM Locale (LM Studio)
1. Avvia **LM Studio** e carica un modello compatibile (es. `openai/gpt-oss-20b` o altro modello instruct).
2. Avvia il server locale sulla porta standard **`1234`** (`http://localhost:1234/v1`).
*(Nota: per usare le API cloud di OpenAI, aggiornare `client` e `MODELLO` all'inizio di `backend.py`).*

---

## Avvio dell'Applicazione

Apri **due terminali** nella cartella del progetto:

**Terminale 1 — Avvio del Backend (FastAPI):**
```bash
uvicorn backend:app --port 8000
```

**Terminale 2 — Avvio del Frontend (Streamlit):**
```bash
streamlit run app.py
```

L'interfaccia sarà accessibile dal browser all'indirizzo **`http://localhost:8501`**.

---

## Flusso di Utilizzo

1. **Upload**: Trascina un dataset tabellare CSV nell'interfaccia (es. *Pima Indians Diabetes Dataset*).
2. **Addestra e genera**: Clicca sul pulsante per avviare il preprocessing, l'addestramento del VAE (300 epoche) e la generazione dei record sintetici.
3. **Validazione**: Esamina le tabelle a confronto, le heatmap di correlazione, le distribuzioni univariata e il *Privacy Check*, oppure scarica `sintetico.csv`.
4. **Analisi LLM**: Scrivi una domanda nella chat in basso (es. *"Qual è la distribuzione dell'età per i pazienti con Outcome 1?"*) per ottenere codice e grafico generati automaticamente.
