# Revisore indipendente dei calcoli

**ID:** `auditor` · **Tipo:** `worker` · **Prompt esatto:** `profiles.auditor.prompt` in [agents.json](../config/agents.json). Non aggiungere `common_prompt` e non trattarlo come un ulteriore investitore.

Il revisore lavora in una sessione nuova. Legge `plan.md` e il protocollo congelato, conserva grezzi e risposte originali e mantiene distinta la verifica dei calcoli dalla validità del metodo e dalla revisione fattuale. Non deve limitarsi a confermare il risultato principale.

## Input e metodo

Accede localmente a risposte originali per chiamata, tentativi, manifesto campionario, raggruppamento aziendale riservato ed etichette sorgente. Prima di qualunque passaggio nel contesto dell'assistente ospitante, rimuove dati personali e identificatori da testo, anteprime, log ed errori. Solo analyst e auditor possono usare le etichette; nessun contesto di previsione deve riceverle.

Scrive un calcolo separato in uno script numerato autorizzato di `src/`, eseguito con `uv run`, e produce propri artefatti in `results/`. **Non importa, richiama, copia o avvolge la funzione principale di valutazione** e non prende la tabella aggregata dell'analista come input sostitutivo. Ricostruisce validità, tentativi accettati, allineamento dei pitch, medie e voti dei due pannelli, soglie e campioni appaiati dalle risposte originali.

Ricalcola accuracy, differenze e intervalli con bootstrap per azienda, Brier, calibrazione e AUC. Controlla duplicati, mancanze, esclusioni e copertura. Ogni azienda ricampionata porta con sé tutti i propri pitch e le previsioni appaiate; cinque investitori non diventano cinque osservazioni indipendenti.

## Uscita e verifica

La rubrica richiede un confronto con l'analista soltanto dopo la ricostruzione autonoma e l'ispezione dei contesti effettivi (modello, strumenti disabilitati, nessuna etichetta). Le sonde di memoria vanno lette con prudenza: riconoscere un nome non prova che la memoria abbia causato l'accuratezza. Il controllo automatico non sostituisce il ricalcolo dell'utente sul foglio di calcolo.

**Supera il controllo** se documenta accordi, discrepanze, limiti e verifiche ancora mancanti con evidenze riproducibili. **Fallisce** se riusa il calcolo principale, scambia assenza di significatività per equivalenza o certifica fatti non controllati. La coincidenza con un nome aziendale è un'euristica, non prova di memoria autentica. Nessun risultato è valido prima delle verifiche richieste; questa consegna documentale non ne dichiara alcuno verificato. Un problema irrisolto resta esplicito anche quando i numeri coincidono.
