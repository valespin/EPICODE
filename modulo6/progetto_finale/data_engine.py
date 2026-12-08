# 1. DATA ENGINE: valori nulli, MinMaxScaler, One-Hot Encoding
import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler, OneHotEncoder


def preprocessing(df):
    # copy() evita di modificare il DataFrame originale
    df = df.copy()
    # Elimino le colonne completamente vuote
    df = df.dropna(axis=1, how="all")

    # Categoriche: colonne di testo oppure con solo due valori (es. Outcome 0/1 - booleani)
    cat = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c]) or df[c].nunique() <= 2]
    num = [c for c in df.columns if c not in cat]
    
    # Valori nulli: sostituiti con mediana per i numeri (risente meno degli outlier), valore piu' frequente (moda) per le categorie
    for c in num:
        df[c] = df[c].fillna(df[c].median())
    for c in cat:
        df[c] = df[c].fillna(df[c].mode()[0])

    scaler = MinMaxScaler()
    encoder = OneHotEncoder(sparse_output=False)
    blocchi = []
    if num:
        blocchi.append(scaler.fit_transform(df[num]))
    if cat:
        blocchi.append(encoder.fit_transform(df[cat]))
    # Unione di tutto: prima colonne numeriche e poi le categoriche (one-hot) 
    X = np.hstack(blocchi).astype(np.float32)

    info = {"num": num, "cat": cat, "scaler": scaler, "encoder": encoder, "df": df}
    return X, info


def ricostruisci(X, info):
    # Forza tutti i valori generati dal VAE nell'intervallo [0, 1] per evitare valori fuori scala
    X = np.clip(X, 0, 1)
    
    num, cat, df = info["num"], info["cat"], info["df"]
    sintetico = pd.DataFrame()

    if num:
        # X[:, :len(num)]: prende le prime N colonne, che corrispondono alle variabili numeriche
        # info["scaler"].inverse_transform(...): riporta i valori dall'intervallo [0, 1] alla loro scala reale
        sintetico[num] = info["scaler"].inverse_transform(X[:, :len(num)])
        for c in num:
            # Se nel dataset originale la colonna era un intero (is_integer_dtype, es. Age o Pregnancies), arrotonda all'intero più vicino (.round().astype(int))
            # Altrimenti arrotonda a 3 decimali (.round(3))
            if pd.api.types.is_integer_dtype(df[c]):
                sintetico[c] = sintetico[c].round().astype(int)
            else:
                sintetico[c] = sintetico[c].round(3)
    if cat:
        # X[:, len(num):]: prende tutte le colonne restanti, che appartengono al One-Hot Encoding delle categoriche
        sintetico[cat] = info["encoder"].inverse_transform(X[:, len(num):])

    # rimette le colonne nello stesso identico ordine del dataset originale (dato che durante il preprocessing erano state divise in num prima e cat dopo)
    return sintetico[df.columns]