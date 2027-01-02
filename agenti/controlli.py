"""Controlli automatici su una proposta di modifica: apre l'app vera in Chrome con un database finto.

controlla(vecchio, nuovo, foto) -> (errori, avvisi, immagini). Il database di Davide non viene mai toccato.
"""
import base64, json, re
from playwright.sync_api import sync_playwright

INDIRIZZO = "http://localhost/gradus/"
FINTO = r"""(()=>{const S=window.__S={db:JSON.parse(localStorage.getItem("__srv")||"null")};const cbs=[];
const setp=(o,p,v)=>{const k=p.split("/");let c=o;for(let i=0;i<k.length-1;i++){c[k[i]]=c[k[i]]||{};c=c[k[i]]}if(v===null)delete c[k.at(-1)];else c[k.at(-1)]=v};
const auth={currentUser:{uid:"u1",email:"prova@example.com"},onAuthStateChanged(f){setTimeout(()=>f(auth.currentUser),0);return()=>{}},signOut(){return Promise.resolve()}};
const snap=()=>({val:()=>S.db&&JSON.parse(JSON.stringify(S.db))});const no=()=>Promise.reject(Object.assign(new Error("PERMISSION_DENIED: Permission denied"),{code:"PERMISSION_DENIED"}));
const db={ref:(p)=>({once:no,set:no,on(e,f){if(p===".info/connected"){setTimeout(()=>f({val:()=>true}),5);return f}cbs.push(f);setTimeout(()=>f(snap()),20);return f},off(){},
update(u){S.db=S.db||{};const ks=Object.keys(u);for(const a of ks)for(const b of ks)if(a!==b&&b.startsWith(a+"/"))return Promise.reject(new Error("percorsi sovrapposti "+a));ks.forEach(k=>setp(S.db,k,u[k]));localStorage.setItem("__srv",JSON.stringify(S.db));cbs.forEach(f=>f(snap()));return Promise.resolve()}})};
window.firebase={apps:[],initializeApp(){this.apps.push(1)},auth:()=>auth,database:()=>db}})();"""
PAGINE = ["#/oggi", "#/aree", "#/ripasso", "#/progressi", "#/contenuti", "#/opzioni", "#/risposte", "#/modifiche", "#/pdf", "#/pdf/report", "#/allena", "#/prova/controllo/0"]


def protetti(html):
    """Le parti che una proposta non può cambiare."""
    out = {}
    for nome, da, a in (("la configurazione di Firebase", "const FIREBASE_CONFIG = {", "\n};"), ("la gestione del token", "const AG_TOKEN =", "\nconst AG = "),
                        ("le regole del database", "const mieRegole =", "\n"), ("la schermata di accesso", "function Login(", "\n}\n")):
        i = html.find(da); j = html.find(a, i + 1)
        out[nome] = html[i:j] if i >= 0 and j > i else None
    return out


def controlla(vecchio, nuovo, foto=(), servi=None, chrome=None):
    errori, avvisi, immagini = [], [], []
    for nome, testo in protetti(vecchio).items():
        if testo is not None and testo not in nuovo:
            errori.append(f"Hai cambiato {nome}: rimettila identica a prima.")
    host = lambda h: set(re.findall(r"https?://([A-Za-z0-9.-]+)", h))
    nuovi_host = sorted(host(nuovo) - host(vecchio))
    if nuovi_host:
        avvisi.append("Compaiono indirizzi esterni nuovi: " + ", ".join(nuovi_host))
    if errori:
        return errori, avvisi, immagini
    with sync_playwright() as pw:
        b = pw.chromium.launch(**({"executable_path": chrome} if chrome else {"channel": "chrome"}))

        def pagina(html):
            c = b.new_context(viewport={"width": 390, "height": 780}, locale="it-IT", timezone_id="Europe/Rome")
            p = c.new_page(); p.guasti = []
            p.on("pageerror", lambda e: p.guasti.append(str(e)[:300])); p.on("dialog", lambda d: d.dismiss())
            def instrada(rt):
                u = rt.request.url
                if u.startswith("http://localhost"):
                    return rt.fulfill(body=html, content_type="text/html") if u.split("?")[0].split("#")[0].endswith("/gradus/") else rt.fulfill(status=404)
                if "firebase" in u and u.endswith(".js"):
                    return rt.fulfill(body=FINTO if "firebase-app" in u else "", content_type="text/javascript")
                if "api.github.com" in u or "googleapis.com/v1" in u:
                    return rt.abort()
                return servi(rt) if servi else rt.continue_()
            c.route("**/*", instrada)
            return p

        def apri(p, dati=None):
            p.goto(INDIRIZZO)
            if dati is not None:
                p.evaluate("x=>localStorage.setItem('__srv',JSON.stringify(x))", dati); p.reload()
            p.wait_for_selector("nav.bottom", timeout=60000); p.wait_for_timeout(500)
            return p.evaluate("__S.db")
        try:
            p0 = pagina(vecchio); A = apri(p0); p0.context.close()
        except Exception:
            b.close(); raise RuntimeError("i controlli non riescono ad aprire la versione attuale")
        p = pagina(nuovo)
        try:
            C = apri(p)
        except Exception:
            errori.append("L'app non si apre più. Errori: " + " | ".join(p.guasti[:3])); b.close(); return errori, avvisi, immagini
        # l'utente di oggi, con qualche progresso, riceve l'aggiornamento
        finto = json.loads(json.dumps(A)); ids = list(finto["lessons"])
        finto["progress"] = {k: {"best": 80, "last": 75, "ultimo": "2026-12-20", "storico": [{"t": 1, "d": "2026-12-20", "p": 80}], "errori": [0]} for k in ids[::3]}
        finto["quesiti"] = {f"{k}~0": {"l": k, "i": 0, "box": 2, "due": "2026-12-28", "ok": 1, "ko": 1, "visto": "2026-12-20"} for k in ids[::3]}
        finto["note"] = {ids[0]: "appunto di prova"}; finto["settings"] = {"bloccoLivelli": False}
        p2 = pagina(nuovo); B = apri(p2, finto); guasti = p.guasti + p2.guasti
        for ramo in ("progress", "quesiti", "note", "settings"):
            if B.get(ramo) != finto[ramo]:
                errori.append(f"L'aggiornamento altera i dati di Davide ({ramo}).")
        cambiate = []
        for k, l in C["lessons"].items():
            v = A["lessons"].get(k)
            pulita = lambda x: {q: x.get(q) for q in ("titolo", "argomento", "livello", "modulo", "teoria", "esercizi", "vocaboli", "minuti")}
            if v is None or pulita(v) != pulita(l): cambiate.append(k)
            if k not in B["lessons"]:
                errori.append(f"La lezione nuova {k} non arriva a chi usa già l'app: alza SEED_VERSION e metti lo stesso numero in v."); continue
            n = B["lessons"][k]
            if n.get("teoria") != l.get("teoria") or n.get("esercizi") != l.get("esercizi"):
                errori.append(f"La modifica alla lezione {k} non arriva a chi usa già l'app: aumenta rev di 1, alza SEED_VERSION e non cambiare tipo o ordine degli esercizi.")
            elif v is not None and pulita(n) != pulita(l):
                avvisi.append(f"Nella lezione «{l['titolo']}» titolo, argomento, livello o lessico cambiano solo per chi comincia da zero.")
            for i, e in enumerate(l.get("esercizi") or []):
                o = e.get("opzioni") or []
                if e["tipo"] == "multipla" and not (isinstance(e.get("risposta"), int) and 0 <= e["risposta"] < len(o) and len(set(o)) == len(o)):
                    errori.append(f"{k}, esercizio {i + 1}: opzioni doppie o risposta fuori elenco.")
                if e["tipo"] == "numerico" and not isinstance(e.get("risposta"), (int, float)):
                    errori.append(f"{k}, esercizio {i + 1}: la risposta deve essere un numero.")
                if e["tipo"] != "aperta" and not e.get("spiegazione"):
                    errori.append(f"{k}, esercizio {i + 1}: manca la spiegazione.")
        for k in A["lessons"]:
            if k not in C["lessons"]: errori.append(f"È sparita la lezione {k}.")
        for k, a in C["areas"].items():
            n = B["areas"].get(k) or {}
            if any(n.get(q) != a.get(q) for q in ("nome", "descrizione", "livelli", "moduli")):
                errori.append(f"La modifica all'area {k} non arriva a chi usa già l'app: aumenta il suo rev e SEED_VERSION.")

        def visita(rotta, nome):
            prima = len(p2.guasti)
            p2.evaluate("h=>{location.hash=h}", rotta); p2.wait_for_timeout(220)
            testo = p2.inner_text("main") if p2.locator("main").count() else p2.inner_text("body")
            if len(p2.guasti) > prima: errori.append(f"{nome}: errore nella pagina: {p2.guasti[-1]}")
            if len(testo.strip()) < 15: errori.append(f"{nome}: la pagina è vuota.")
            if re.search(r"\bundefined\b|\bNaN\b|\[object Object\]", testo): errori.append(f"{nome}: compare un valore non valido (undefined o NaN).")
            largo = p2.evaluate("document.documentElement.scrollWidth-innerWidth")
            if largo > 0: errori.append(f"{nome}: il contenuto esce dallo schermo di {largo} px su un telefono da 390 px.")
        for r in PAGINE + ["#/area/" + k for k in C["areas"]]:
            visita(r, "Pagina " + r)
        campione = cambiate[:12] + [k for k in C["lessons"] if k not in cambiate][::12]
        for k in campione:
            if k not in B["lessons"]: continue
            l = C["lessons"][k]; nome = f"Lezione {k}"; visita("#/lezione/" + k, nome)
            if p2.locator(".teoria").count() and k in cambiate:
                t = p2.locator(".teoria").first.inner_text()
                if "**" in t or "`" in t or re.search(r"^#+ ", t, re.M): errori.append(f"{nome}: nella teoria restano simboli di formattazione.")
            # ogni risposta indicata come giusta deve essere accettata
            try:
                for el, e in zip(p2.query_selector_all("section.ex"), l["esercizi"]):
                    if e["tipo"] == "multipla": [x for x in el.query_selector_all(".opt") if x.inner_text().strip() == str(e["opzioni"][e["risposta"]]).strip()][0].click()
                    elif e["tipo"] == "vf": el.query_selector('text="%s"' % ("Vero" if e["risposta"] else "Falso")).click()
                    elif e["tipo"] == "numerico": el.query_selector("input").fill(str(e["risposta"]).replace(".", ","))
                    elif e["tipo"] == "completa": el.query_selector("input").fill(e["risposta"][0])
                    elif e["tipo"] == "aperta": el.query_selector("textarea").fill("prova")
                if any(e["tipo"] == "mossa" for e in l["esercizi"]): continue
                p2.click('text="Correggi"', timeout=4000); p2.wait_for_selector("#risultato", timeout=4000)
                ko = p2.locator(".mark.ko").count()
                if ko: errori.append(f"{nome}: {ko} esercizi non accettano la risposta indicata come giusta.")
            except Exception:
                errori.append(f"{nome}: non si riesce a svolgere gli esercizi.")
        if guasti: errori.append("Errori JavaScript: " + " | ".join(dict.fromkeys(guasti[:3])))
        if not errori:
            p3 = pagina(nuovo); apri(p3, {**B, "progress": {}, "quesiti": {}})
            for f in list(foto)[:2]:
                try:
                    p3.evaluate("h=>{location.hash=h}", str(f.get("rotta", "#/oggi"))); p3.wait_for_timeout(700)
                    if f.get("testo"):
                        q = p3.get_by_text(str(f["testo"])[:80], exact=False).first
                        if q.count(): q.evaluate("e=>{const r=e.getBoundingClientRect();window.scrollBy(0,r.top-150)}"); p3.wait_for_timeout(250)
                    immagini.append("data:image/jpeg;base64," + base64.b64encode(p3.screenshot(type="jpeg", quality=55)).decode())
                except Exception: pass
        b.close()
    return list(dict.fromkeys(errori))[:25], list(dict.fromkeys(avvisi))[:5], immagini
