#!/usr/bin/env python3
"""Sviluppatore di Gradus (workflow sviluppatore.yml).

  python3 agenti/sviluppatore.py prepara  <id>   # scrive la modifica su un ramo proposta/<id> e la sottopone ai controlli
  python3 agenti/sviluppatore.py pubblica <id>   # solo dopo il sì di Davide nell'app: la porta su main
  python3 agenti/sviluppatore.py scarta   <id>   # cancella il ramo
  python3 agenti/sviluppatore.py prepara  prova  # prova completa che alla fine cancella tutto

La richiesta sta in gradus/agenti/<id> (tipo «modifica»). Claude lavora in una cartella che contiene SOLO index.html, può leggere e
modificare file ma non eseguire comandi né navigare, e non riceve credenziali oltre alla propria. La repo è pubblica: nei registri
non si stampano mai richieste, risposte o errori grezzi.
"""
import datetime, json, os, re, subprocess, sys, tempfile, time, urllib.request
from agente import accedi, db
from controlli import controlla

QUI = os.path.dirname(os.path.abspath(__file__)); RADICE = os.path.dirname(QUI)
REPO = os.environ.get("GITHUB_REPOSITORY", "davidelodi18/gradus")
SISTEMA = """Sei lo Sviluppatore di Gradus. Ricevi una richiesta di Davide e prepari la modifica in index.html, nella cartella corrente.
Davide la vedrà in anteprima e deciderà se pubblicarla. Fai ciò che chiede e nient'altro.

""" + open(os.path.join(QUI, "ISTRUZIONI.md"), encoding="utf-8").read() + """
## Come rispondi
Alla fine rispondi SOLO con un oggetto JSON, senza altro testo:
{"fatto": true oppure false,
 "titolo": "che cosa cambia, massimo 60 caratteri, senza dati personali (sarà pubblico)",
 "riassunto": "per Davide, in italiano, dandogli del tu: che cosa è cambiato e dove lo vede, 2-6 frasi o un breve elenco con '- '. Di' anche i dubbi e i dati che andrebbero verificati. Se fatto è false: perché, e che cosa ti serve.",
 "foto": [{"rotta": "#/lezione/<id> o altra pagina dell'app", "testo": "parole visibili vicino alla modifica"}]}
Nel campo foto metti 1 o 2 punti in cui la modifica si vede."""


def git(*a, ok=True):
    r = subprocess.run(["git", "-C", RADICE, *a], capture_output=True, text=True)
    if ok and r.returncode: raise RuntimeError("operazione su GitHub non riuscita (" + a[0] + ")")
    return r.stdout


def spingi(*a):
    git("push", "--quiet", f"https://x-access-token:{os.environ['GH_TOKEN']}@github.com/{REPO}.git", *a)


def leggi(rif): return git("show", f"{rif}:index.html")


def salva(testo):
    with open(os.path.join(RADICE, "index.html"), "w", encoding="utf-8", newline="") as f: f.write(testo)


def commit(messaggio):
    git("add", "index.html")
    git("-c", "user.name=Gradus Sviluppatore", "-c", "user.email=davidelodi18@users.noreply.github.com", "commit", "-q", "-m", messaggio)


VER = re.compile(r'window\.APP_VER = "(\d+)\.(\d+) \([^"]*"')
MESI = "gen feb mar apr mag giu lug ago set ott nov dic".split()


def versione(testo, principale, titolo):
    """Il numero segue sempre quello online: è ciò che fa comparire «Aggiorna ora»."""
    m = VER.search(principale); o = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=1)))
    t = re.sub(r'["\\<>]', "", titolo)[:60]
    nuova = f'window.APP_VER = "{m.group(1)}.{int(m.group(2)) + 1} ({o.day} {MESI[o.month - 1]} {o.year}): {t}"'
    return VER.sub(lambda _: nuova, testo, count=1), f"{m.group(1)}.{int(m.group(2)) + 1}"


def claude(prompt, cartella, sessione=None):
    amb = {k: os.environ[k] for k in ("PATH", "HOME", "CLAUDE_CODE_OAUTH_TOKEN") if k in os.environ}
    cmd = ["claude", "-p", "--model", "sonnet", "--tools", "Read,Edit,Grep,Glob", "--permission-mode", "acceptEdits", "--strict-mcp-config",
           "--setting-sources", "", "--max-turns", "90", "--output-format", "json", "--system-prompt", SISTEMA]
    if sessione: cmd += ["--resume", sessione]
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=1080, cwd=cartella, env=amb)
    except subprocess.TimeoutExpired:
        raise RuntimeError("la modifica è troppo lunga: prova a dividerla in richieste più piccole")
    try: j = json.loads(p.stdout)
    except Exception: raise RuntimeError("Claude non ha risposto (codice %s)" % p.returncode)
    testo = str(j.get("result", ""))
    if j.get("subtype") == "error_max_turns": raise RuntimeError("la modifica è troppo grande: prova a dividerla in richieste più piccole")
    if j.get("is_error"): raise RuntimeError("limite di utilizzo raggiunto" if "limit" in testo.lower() else "Claude ha restituito un errore")
    m = re.search(r"\{[\s\S]*\}", testo)
    try: esito = json.loads(m.group(0), strict=False)
    except Exception: esito = {"fatto": True, "titolo": "Modifica", "riassunto": testo.strip()[:3000], "foto": []}
    return esito, j.get("session_id")


def prepara(rid, r, scrivi):
    git("fetch", "--quiet", "origin", "+refs/heads/*:refs/remotes/origin/*")
    principale = leggi("origin/main"); partenza = "origin/main"; base = str(r.get("base") or "")
    if re.fullmatch(r"[A-Za-z0-9_-]{4,40}", base) and git("rev-parse", "--verify", "--quiet", f"origin/proposta/{base}", ok=False).strip():
        partenza = f"origin/proposta/{base}"
    origine = git("merge-base", "origin/main", partenza).strip(); rif = leggi(origine); inizio = leggi(partenza)
    with tempfile.TemporaryDirectory() as cartella:
        file = os.path.join(cartella, "index.html")
        with open(file, "w", encoding="utf-8", newline="") as f: f.write(inizio)
        esito, sessione = claude("RICHIESTA DI DAVIDE\n" + str(r["prompt"])[:20000], cartella)
        for giro in range(3):
            with open(file, encoding="utf-8", newline="") as f: testo = f.read()
            if testo == inizio:
                scrivi({"stato": "chiarimento", "riassunto": str(esito.get("riassunto") or "Non ho modificato nulla.")[:6000]}); print("nessuna modifica"); return
            errori, avvisi, foto = controlla(rif, testo, esito.get("foto") or [])
            print(f"controlli, giro {giro + 1}: {len(errori)} problemi")
            if not errori: break
            if giro == 2: raise RuntimeError("la modifica non ha superato i controlli: " + " ".join(errori)[:600])
            esito, sessione = claude("I controlli automatici hanno trovato questi problemi. Correggili in index.html e rispondi di nuovo con il JSON completo.\n- " + "\n- ".join(errori), cartella, sessione)
    titolo = re.sub(r"\s+", " ", str(esito.get("titolo") or "Modifica")).strip()[:60]
    testo, _ = versione(testo, principale, titolo)
    git("checkout", "--quiet", "--detach", partenza); salva(testo); commit("Proposta: " + titolo)
    spingi("--force", f"HEAD:refs/heads/proposta/{rid}")
    righe = git("diff", "--numstat", origine, "HEAD", "--", "index.html").split()
    scrivi({"stato": "proposta", "titolo": titolo, "riassunto": str(esito.get("riassunto", ""))[:6000], "avvisi": avvisi or None, "foto": foto or None,
            "righe": {"piu": int(righe[0]), "meno": int(righe[1])}, "prompt": None})
    if partenza != "origin/main":
        spingi("--delete", f"refs/heads/proposta/{base}"); return base


def pubblica(rid, r, scrivi):
    git("fetch", "--quiet", "origin", "+refs/heads/*:refs/remotes/origin/*")
    ramo = f"origin/proposta/{rid}"
    if not git("rev-parse", "--verify", "--quiet", ramo, ok=False).strip(): raise RuntimeError("la proposta non c'è più: chiedila di nuovo")
    principale = leggi("origin/main"); origine = git("merge-base", "origin/main", ramo).strip(); titolo = str(r.get("titolo") or "Modifica")
    testo = leggi(ramo)
    if origine != git("rev-parse", "origin/main").strip():  # nel frattempo l'app è cambiata: si uniscono le due versioni
        piatta = lambda x: VER.sub('window.APP_VER = "0.0 ()"', x, count=1)
        with tempfile.TemporaryDirectory() as c:
            n = []
            for k, x in enumerate((testo, leggi(origine), principale)):
                n.append(os.path.join(c, str(k)))
                with open(n[-1], "w", encoding="utf-8", newline="") as f: f.write(piatta(x))
            u = subprocess.run(["git", "merge-file", "-p", *n], capture_output=True, text=True)
        if u.returncode: raise RuntimeError("nel frattempo l'app è cambiata negli stessi punti: premi Rifai e la preparo sulla versione nuova")
        testo = u.stdout
    testo, numero = versione(testo, principale, titolo)
    errori, _, _ = controlla(principale, testo)
    print(f"controlli finali: {len(errori)} problemi")
    if errori: raise RuntimeError("i controlli finali non sono passati: " + " ".join(errori)[:400])
    git("checkout", "--quiet", "--detach", "origin/main"); salva(testo); commit(f"Gradus {numero}: {titolo}")
    spingi("HEAD:refs/heads/main"); spingi("--delete", f"refs/heads/proposta/{rid}")
    online = pagine(git("rev-parse", "HEAD").strip())
    scrivi({"stato": "pubblicata", "versione": numero, "online": online, "foto": None})


def api(metodo, percorso):
    q = urllib.request.Request(f"https://api.github.com/repos/{REPO}/{percorso}", method=metodo, data=b"" if metodo == "POST" else None,
                               headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"], "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(q, timeout=30) as x: return json.loads(x.read().decode() or "{}")


def pagine(sha):
    """Un invio fatto da un'automazione non aggiorna il sito da solo: bisogna chiederlo."""
    try:
        api("POST", "pages/builds")
        for _ in range(24):
            time.sleep(10); u = api("GET", "pages/builds/latest")
            if u.get("commit") == sha and u.get("status") == "built": print("sito aggiornato"); return True
            if u.get("commit") == sha and u.get("status") == "errored": break
    except Exception as e: print("sito: richiesta non riuscita,", type(e).__name__)
    return False


def scarta(rid, r, scrivi):
    git("fetch", "--quiet", "origin", "+refs/heads/*:refs/remotes/origin/*")
    if git("rev-parse", "--verify", "--quiet", f"origin/proposta/{rid}", ok=False).strip(): spingi("--delete", f"refs/heads/proposta/{rid}")
    scrivi({"stato": "scartata", "foto": None, "prompt": None})


def esegui(azione, rid, tok, uid):
    r = db("GET", f"agenti/{rid}", tok)
    attesi = {"prepara": "attesa", "pubblica": "pubblicazione", "scarta": "scarto"}
    if not isinstance(r, dict) or r.get("tipo") != "modifica" or r.get("stato") != attesi[azione] or (azione == "prepara" and not r.get("prompt")):
        print("Richiesta assente o già evasa"); return False
    scrivi = lambda x: db("PATCH", f"agenti/{rid}", tok, {"errore": None, "letta": None, "da": uid, "fine": int(time.time() * 1000), **x})
    try:
        vecchia = {"prepara": prepara, "pubblica": pubblica, "scarta": scarta}[azione](rid, r, scrivi)
        if vecchia: db("PATCH", f"agenti/{vecchia}", tok, {"stato": "sostituita", "foto": None})
        print(azione + ": fatto"); return True
    except Exception as e:
        motivo = str(e) if isinstance(e, RuntimeError) else "imprevisto (" + type(e).__name__ + ")"
        # se fallisce la pubblicazione la proposta resta lì
        db("PATCH", f"agenti/{rid}", tok, {"stato": "proposta" if azione != "prepara" else "errore", "errore": motivo[:900], "letta": None})
        print(azione + ": non riuscita"); return False


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("prepara", "pubblica", "scarta") or not re.fullmatch(r"[A-Za-z0-9_-]{4,40}", sys.argv[2]): sys.exit("Argomenti non validi")
    azione, rid = sys.argv[1:]; tok, uid = accedi()
    if rid != "prova": sys.exit(0 if esegui(azione, rid, tok, uid) else 1)
    if azione == "pubblica":  # COLLAUDO
        k = "prova-collaudo"
        try:
            db("PUT", f"agenti/{k}", tok, {"tipo": "modifica", "stato": "attesa", "ts": 1, "prompt": "Nel componente LezioniPronte l'anteprima scrive «1 esercizi» quando c'è un solo esercizio: deve scrivere «1 esercizio»."})
            assert esegui("prepara", k, tok, uid); assert db("GET", f"agenti/{k}", tok)["stato"] == "proposta"
            db("PATCH", f"agenti/{k}", tok, {"stato": "pubblicazione"}); assert esegui("pubblica", k, tok, uid)
            r = db("GET", f"agenti/{k}", tok); print("OK collaudo", r["versione"], "online", r["online"])
        finally: db("DELETE", f"agenti/{k}", tok)
        from agente import scrivi_lezioni
        t = time.time(); x = scrivi_lezioni(open(os.path.join(QUI, "collaudo.txt"), encoding="utf-8").read())
        print("OK autore", round(time.time() - t), "s"); print("LEZIONE " + x)
        return
    k = "prova-modifica"; su = lambda x: db("PATCH", f"agenti/{k}", tok, x)
    try:
        db("PUT", f"agenti/{k}", tok, {"tipo": "modifica", "stato": "attesa", "ts": 1, "prompt": "Pagina: lezione fin-int-obbligazioni.\nAggiungi in fondo agli esercizi un nuovo vero/falso sulla duration, con spiegazione."})
        assert esegui("prepara", k, tok, uid), "prepara"
        r = db("GET", f"agenti/{k}", tok); print("stato", r["stato"], "foto", len(r.get("foto") or []), "righe", r.get("righe"))
        su({"stato": "scarto"}); assert esegui("scarta", k, tok, uid), "scarta"
        assert db("GET", f"agenti/{k}", tok)["stato"] == "scartata"; print("OK prova")
    finally: db("DELETE", f"agenti/{k}", tok)


if __name__ == "__main__":
    main()
