# 2. GENERATIVE CORE: Variational Autoencoder (VAE) con strati densi in PyTorch
# impara la struttura dei pazienti del dataset Pima (trasformati nel DataEngine) e crea nuovi pazienti sintetici realistici
import torch
import torch.nn as nn
import torch.nn.functional as F

LATENT_DIM = 8      # dimensione dello spazio latente (il "collo di bottiglia" in cui viene compresso ogni paziente)
BETA = 0.01      
EPOCHS = 300
BATCH_SIZE = 64
LR = 1e-3

# Il Dataset Pima ha 10 feature in ingresso: 8 colonne numeriche + 1 colonna Outcome che, con il OneHotEncoder, 
# si sdoppia in 2 colonne: Outcome_0 e Outcome_1, per un totale di 8 + 2 = 10

class VAE(nn.Module):
    def __init__(self, input_dim):
        super().__init__()
        # Encoder: Prende le 10 feature del paziente, le fa passare attraverso 128 neuroni densi  
        # e le comprime in due vettori da 8 numeri: mu (media) e logvar (logaritmo della varianza)
        self.fc1 = nn.Linear(input_dim, 128)
        self.fc_mu = nn.Linear(128, LATENT_DIM)
        self.fc_logvar = nn.Linear(128, LATENT_DIM)
        # Decoder: Prende il codice compresso (8 numeri), lo ri-espande attraverso 128 neuroni e restituisce in uscita 10 numeri
        self.fc2 = nn.Linear(LATENT_DIM, 128)
        self.fc3 = nn.Linear(128, input_dim)

    # attivazione ReLU
    def encode(self, x):
        h = F.relu(self.fc1(x))
        return self.fc_mu(h), self.fc_logvar(h)

    # Reparameterization Trick: Implementazione della funzione di sampling per permettere la backpropagation
    # Non si può fare backpropagation attraverso un campionamento casuale puro; 
    # quindi si separa la parte deterministica (μ e σ) dal rumore casuale puro calcolando z = μ + ε ⋅ σ
    def reparameterize(self, mu, logvar):
        # Da logvar ricavo la deviazione standard
        std = torch.exp(0.5 * logvar)
        # Estraggo un rumore eps da N(0,1)
        eps = torch.randn_like(std)
        # Calcolo z = mu + eps · std
        return mu + eps * std

    # attivazione ReLU e Sigmoid() che schiaccia tutti i valori nell'intervallo [0, 1]
    def decode(self, z):
        h = F.relu(self.fc2(z))
        return torch.sigmoid(self.fc3(h))

    def forward(self, x):
        mu, logvar = self.encode(x)
        z = self.reparameterize(mu, logvar)
        return self.decode(z), mu, logvar


def vae_loss_function(recon_x, x, mu, logvar):
    # mse (Errore di Ricostruzione): misura quanto il paziente ricostruito recon_x assomiglia al paziente originale x. Se è basso, la rete ha imparato bene a copiare i dati
    mse = F.mse_loss(recon_x, x, reduction="sum")
    # kl (Divergenza KL): costringe (mu e logvar) a restare ordinate e vicine a una campana gaussiana standard attorno allo zero
    kl = -0.5 * torch.sum(1 + logvar - mu.pow(2) - logvar.exp())
    # BETA: peso della KL (con 1 --> posterior collapse: il modello ignora i dati e genera pazienti tutti uguali alla media)
    return mse + BETA * kl


def addestra(X):
    dati = torch.tensor(X)
    loader = torch.utils.data.DataLoader(dati, batch_size=BATCH_SIZE, shuffle=True) # shuffle=True mescola i pazienti a ogni epoca per evitare bias sull'ordine
    model = VAE(dati.shape[1])
    optimizer = torch.optim.Adam(model.parameters(), lr=LR)

    model.train()
    for epoca in range(EPOCHS):
        totale = 0
        for x in loader:
            # azzera i gradienti precedenti
            optimizer.zero_grad()
            recon_x, mu, logvar = model(x)
            # misura dell'errore
            loss = vae_loss_function(recon_x, x, mu, logvar)
            # propaga gradienti all'indietro
            loss.backward()
            # aggiorna i pesi
            optimizer.step()
            totale += loss.item()
        if (epoca + 1) % 50 == 0:
            print(f"Epoca {epoca + 1}/{EPOCHS} - loss {totale / len(dati):.4f}")

    # modello in modalità inferenza 
    # restituisce il modello addestrato e la loss media finale
    model.eval()
    return model, totale / len(dati)


# Una volta addestrato il modello, l'encoder non serve più
def genera(model, n):
    # garantisce che, anche se il modello venisse salvato su disco o ricaricato in un altro script o nell'API FastAPI, la generazione parta sempre nella modalità corretta
    model.eval()
    # Encoder "spento": z dalla normale standard, poi solo decoder
    with torch.no_grad():
        z = torch.randn(n, LATENT_DIM)
        return model.decode(z).numpy()