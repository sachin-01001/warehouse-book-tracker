"""Tracking (USPS / DHL / Track123) aur Sales Rank Finder. Scraping JS extension se (ext/)."""
import io, os, re, time, random, threading, traceback
import carriers
from fastapi.responses import Response
from datetime import date, datetime
from urllib.parse import quote
from bs4 import BeautifulSoup
from fastapi import APIRouter
from fastapi.responses import FileResponse
from playwright.sync_api import sync_playwright
import worker as W

router = APIRouter()
HERE = os.path.dirname(os.path.abspath(__file__))
_read = lambda n: open(os.path.join(HERE, n), encoding="utf-8").read()
_t = _read("ext/track.js")
SNAP_JS = "ids=>{" + _t[_t.index("function fill("):_t.index("function engine(")]
USPS_JS = ("()=>{let out=[];const chrome={runtime:{onMessage:{addListener:f=>f({action:'EXTRACT_USPS'},null,r=>out=r.data)}}},browser=chrome;\n"
           + _read("ext/usps_content.js") + "\nreturn out}")
CFG = {"usps": (35, "https://tools.usps.com/go/TrackConfirmAction?tLabels="),
       "dhl": (10, "https://webtrack.dhlecs.com/orders?trackingNumber="),
       "t123": (100, "https://www.track123.com/"), "rank": (1, ""), "isbn": (1, ""),
       "aramex": (1, ""), "dpd": (1, ""), "fedex": (30, ""), "ups": (2, "")}
JOBS = {k: {"ids": [], "rows": {}, "run": False, "msg": "", "thread": None} for k in CFG}

def alive(j):
    return bool(j["thread"] and j["thread"].is_alive())

def blocked(page):
    try:
        if page.locator("iframe[src*='bframe']:visible, iframe[title*='challenge']:visible").count():
            return True   # photo wala CAPTCHA iframe me hota hai
        t = page.title() + " " + page.inner_text("body", timeout=5000)[:600]
    except Exception:
        return False
    return bool(re.search(r"captcha|access denied|verify you are human|too many requests|robot check|characters you see", t, re.I))

def wait_unblocked(j, page):
    """Kisi bhi tab par CAPTCHA ho to poori working hold."""
    while j["run"]:
        tab = next((t for t in page.context.pages if not t.is_closed() and blocked(t)), None)
        if not tab:
            return
        j["msg"] = "CAPTCHA / block: khule tab me solve karein, working hold hai (ya Stop)"
        try:
            tab.bring_to_front()
        except Exception:
            pass
        time.sleep(3)

def _tab(j, page, url):
    """.in aur .com ke alag tab."""
    return j.get("tabs", {}).get("com" if "amazon.com" in url else "in", page)

def clean_site(ctx, page):
    try:
        page.evaluate("()=>{localStorage.clear();sessionStorage.clear()}")
        origin = page.evaluate("location.origin")
        ctx.new_cdp_session(page).send("Storage.clearDataForOrigin", {"origin": origin, "storageTypes": "all"})
    except Exception:
        pass   # Firefox me CDP nahi hota
    ctx.clear_cookies()   # alag profile hai, Amazon wale cookies safe

def read_usps(j, page, ids, base, wait):
    """Data dikhte hi capture. 3 sec me load na ho to F5; aakhri 2 baar zyada intezar."""
    q = ",".join(quote(i) for i in ids)
    target = base.replace("{id}", q) if "{id}" in base else base + q
    found = {}
    for load in range(8):
        if not j["run"]:
            break
        try:
            if load:
                j["msg"] = f"Page load nahi hua, F5 ({load}/7)"
                page.reload(timeout=30000, wait_until="commit")
            else:
                page.goto(target, timeout=30000, wait_until="commit")
        except Exception:
            continue
        start, last, calm = time.time(), 0, 0
        while j["run"] and time.time() - start < wait:
            time.sleep(0.5)
            wait_unblocked(j, page)
            try:
                for r in page.evaluate(USPS_JS):
                    if r["trackingNumber"] in ids and r.get("status"):
                        found[r["trackingNumber"]] = {k: r.get(k, "") for k in ("status", "remark", "date", "location")}
                blank = len(page.inner_text("body", timeout=2000).strip()) < 50
            except Exception:
                blank = True
            calm = calm + 1 if found and len(found) == last else 0
            last = len(found)
            if len(found) == len(ids) or calm >= 6:   # sab mil gaye, ya 3 sec se naya kuch nahi
                return found
            if not found and time.time() - start >= (3 if load < 6 else 12):
                break   # safed / atka hua: F5 (slow net ke liye aakhri 2 baar 12 sec)
        if found:
            break
    return found

def read_tracking(j, kind, page, ids, url, wait):
    base = url or CFG[kind][1]
    if kind == "usps":
        return read_usps(j, page, ids, base, wait)
    if kind == "t123":
        page.goto(base, timeout=90000)
        for _ in range(120):
            if page.evaluate(SNAP_JS + "return fill(ids)}", ids):
                break
            time.sleep(0.5)
    else:
        q = ",".join(quote(i) for i in ids)
        page.goto(base.replace("{id}", q) if "{id}" in base else base + q, timeout=90000)
    found, last, same = {}, None, 0
    end = time.time() + wait
    while j["run"] and time.time() < end:
        time.sleep(0.5)
        wait_unblocked(j, page)
        try:
            if kind == "usps":
                for r in page.evaluate(USPS_JS):
                    if r["trackingNumber"] in ids:   # sirf input wala number
                        found[r["trackingNumber"]] = {k: r.get(k, "") for k in ("status", "remark", "date", "location")}
            else:
                for i, r in zip(ids, page.evaluate(SNAP_JS + "return snap(ids)}", ids).get("rows") or []):
                    if r:
                        found[i] = {k: r.get(k, "") for k in ("status", "remark", "date", "details")}
        except Exception:
            continue   # page abhi load ho raha hai
        sig = str(found)
        same = same + 1 if sig == last else 0
        last = sig
        if len(found) == len(ids) and same >= 4:   # 2 sec se badlaav nahi
            break
    return found

def read_rank(j, page, isbn):
    t = W.clean_isbn(isbn)
    ten = t if len(t) == 10 else W.isbn13_to_10(t)
    base = "https://www.amazon.com"
    page.goto(f"{base}/dp/{ten}" if ten else f"{base}/s?k={t}&i=stripbooks", timeout=60000, wait_until="domcontentloaded")
    wait_unblocked(j, page)
    if not ten:
        top = W.organic_search_urls(page.content(), base, 1, True)
        if not top:
            return {}
        page.goto(top[0], timeout=60000, wait_until="domcontentloaded")
        wait_unblocked(j, page)
        if t not in page.content().replace("-", ""):
            return {}
    if not page.locator("#productTitle").count():
        return {}
    d = W.parse_product_page_dom(page.content(), page.url, "amazon.com", "")
    return {"title": d.get("title", ""), "sales_rank": d.get("sales_rank", ""), "status": "OK" if d.get("sales_rank") else "Rank nahi mila"}

def _open(j, page, url):
    wait_unblocked(j, page)
    page.goto(url, timeout=60000, wait_until="domcontentloaded")
    try:
        page.wait_for_selector("#productTitle, div[data-asin]", timeout=15000)
    except Exception:
        pass
    wait_unblocked(j, page)

def _book(j, page, base, mkt, isbn=None, url=None):
    """ISBN ya URL se product page kholo aur details lo."""
    page = _tab(j, page, url or base)
    ten = isbn and (isbn if len(isbn) == 10 else W.isbn13_to_10(isbn))
    _open(j, page, url or (f"{base}/dp/{ten}" if ten else f"{base}/s?k={isbn}&i=stripbooks"))
    if not url and not page.locator("#productTitle").count():
        top = W.organic_search_urls(page.content(), base, 1, True)
        if not top:
            return {}
        _open(j, page, top[0])
    if not page.locator("#productTitle").count():
        return {}
    d = W.parse_product_page_dom(page.content(), page.url, mkt, "")
    d["isbn"] = d.get("isbn13") or d.get("isbn10") or ""
    return d

def _price(d):
    m = re.search(r"\d[\d,]*(\.\d+)?", str(d.get("price", "")))
    return float(m.group(0).replace(",", "")) if m else 0

def _words(x):
    return set(re.findall(r"[a-z0-9]+", x.split(":")[0].split("(")[0].lower())) - {"the", "a", "an", "and", "novel"}

def _date_ok(d):
    """True = 2021 se aaj tak, False = bahar, None = date nahi mili."""
    text = str(d.get("pub_date") or "").strip()
    year = re.search(r"(19|20)\d\d", text)
    if not year:
        return None
    for fmt in ("%d %B %Y", "%B %d, %Y", "%d %b %Y", "%b %d, %Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return date(2021, 1, 1) <= datetime.strptime(text, fmt).date() <= date.today()
        except ValueError:
            pass
    return 2021 <= int(year.group(0)) <= date.today().year

def _find(j, page, base, mkt, a, title, surname, allowed, skip, old=None):
    """Search page 1 aur 2: same title+author, allowed binding, alag ISBN. {binding: details}"""
    page = _tab(j, page, base)
    q = quote(a["title"].split(":")[0].split("(")[0] + " " + str(a["author"]).split(",")[0])
    found, tried = {}, set()
    for n in (1, 2):
        if len(found) == len(allowed):
            break
        urls = []
        _open(j, page, f"{base}/s?k={q}&i=stripbooks&page={n}")
        html = page.content()
        cards = BeautifulSoup(html, "lxml")
        for u in W.organic_search_urls(html, base, 30, True):   # foreign edition yahin hatte hain
            card = cards.select_one(f"div[data-asin='{u.rstrip('/').rsplit('/', 1)[-1]}']")
            text = card.get_text(" ", strip=True).lower() if card else ""
            if not card or (title <= set(re.findall(r"[a-z0-9]+", text)) and surname in text):
                urls.append(u)   # list me hi title+author check
        for u in [x for x in dict.fromkeys(urls) if x not in tried]:
            if len(found) == len(allowed) or not j["run"]:
                break
            tried.add(u)
            b = _book(j, page, base, mkt, url=u)
            if not b or _words(b["title"]) != title or surname not in str(b["author"]).lower():
                continue
            links = {}
            for bind in allowed - set(found) - {str(b["binding"]).lower()}:
                tab = page.locator("#tmmSwatches a").filter(has_text=re.compile(re.escape(bind), re.I))
                href = tab.first.get_attribute("href") if tab.count() else ""
                if href and not href.startswith("javascript"):
                    links[bind] = base + href if href.startswith("/") else href
            for x in [b] + [_book(j, page, base, mkt, url=h) for h in links.values()]:
                kind = str(x.get("binding", "")).lower()
                if x and kind in allowed and x["isbn"] and x["isbn"] not in skip:
                    if old is not None and _date_ok(x) is False:
                        old.append(x["isbn"])   # 2021 se purani: agli dekho
                        continue
                    found.setdefault(kind, x)
    return found

def _rank(d):
    m = re.search(r"\d[\d,]*", str(d.get("sales_rank", "")))
    return int(m.group(0).replace(",", "")) if m else 0

def _in_book(j, page, t):
    """.in par ISBN search karo, product page kholo, ISBN match ho tabhi lo."""
    base = "https://www.amazon.in"
    tab = _tab(j, page, base)
    same = {t, W.isbn13_to_10(t) if len(t) == 13 else t}
    _open(j, tab, f"{base}/s?k={t}&i=stripbooks")
    urls = W.organic_search_urls(tab.content(), base, 3, False)
    if len(t) == 10 or W.isbn13_to_10(t):
        urls.append(f"{base}/dp/{t if len(t) == 10 else W.isbn13_to_10(t)}")
    for u in urls:
        d = _book(j, page, base, "amazon.in", url=u)
        if d and same & {d.get("isbn13"), d.get("isbn10")}:
            return d
    return {}

def read_isbn(j, page, isbn):
    """.in se title/author/binding -> US ISBN (.com), sasta (.in price) = India ISBN."""
    IN, US = "https://www.amazon.in", "https://www.amazon.com"
    t = W.clean_isbn(isbn)
    j["msg"] = f"{t}: .in par search"
    a = _in_book(j, page, t)
    if not a:
        return {"status": ".in par is ISBN ki book nahi mili"}
    title, binding = _words(a["title"]), str(a["binding"]).lower()
    name = re.findall(r"[a-z]+", str(a["author"]).split(",")[0].lower())
    if not (title and name and binding):
        return {"status": ".in par title/author/binding nahi mila"}
    skip = {t, a["isbn"], a.get("isbn10")}
    # sirf .in Paperback ke liye US ka Paperback ya Hardcover; baaki me same binding
    allowed = {"paperback", "hardcover"} if binding == "paperback" else {binding}
    j["msg"] = f"{t}: .com par search"
    old = []
    found = _find(j, page, US, "amazon.com", a, title, name[-1], allowed, skip, old)
    note, other = "", None
    if found:
        ranked = [x for x in found.values() if _rank(x)]
        if ranked:
            other = min(ranked, key=_rank)   # chhota number = behtar rank
        else:
            other = found.get("paperback") or next(iter(found.values()))
            note = "Rank nahi mila, check karein"
    else:   # .in par sirf same binding
        same = _find(j, page, IN, "amazon.in", a, title, name[-1], {binding}, skip)
        other = same.get(binding)
    if not other:
        return {"status": "2021 ke baad ka ISBN nahi mila" if old else "Dusra ISBN nahi mila"}
    if other["isbn"] in old:
        return {"status": "2021 ke baad ka ISBN nahi mila"}
    code, kind = other["isbn"], str(other["binding"]).lower()
    pa, pb = _price(a), _price(_book(j, page, IN, "amazon.in", code))
    mine = a["isbn"] or t
    def done(india, us, us_book):
        ok = _date_ok(us_book)
        if ok is False:
            return {"india_isbn": india, "status": "2021 ke baad ka ISBN nahi mila"}
        status = note or "OK"
        return {"india_isbn": india, "us_isbn": us, "status": status + (" (pub date nahi mili)" if ok is None else "")}
    if not (pa and pb) and found:   # .in par price nahi: .com wala ISBN hi US
        r = done(mine, code, other)
        if r.get("us_isbn"):
            r["status"] += " (.in price nahi mila, .com wala US maana)"
        return r
    if not (pa and pb) or pa == pb:
        return {"status": f"Price se tay nahi hua (mila: {code}), check karein"}
    if pa < pb:   # doosra mehnga = US
        if not found and not _book(j, page, US, "amazon.com", code):
            return {"india_isbn": mine, "status": f".com par nahi khula ({code})"}
        return done(mine, code, other)
    if kind != binding:
        return {"status": f"Binding alag aur sasta mila ({code}), check karein"}
    return done(code, mine, a)

def run(kind, browser, size, wait, url):
    j = JOBS[kind]
    session = None
    try:
        with sync_playwright() as p:
            session, page, _ = W.launch_browser_session(p, browser, "tool_" + kind)
            if kind in ("rank", "isbn"):
                page.context.route("**/*", lambda r: r.abort() if r.request.resource_type in ("image", "font", "media") and "captcha" not in r.request.url.lower() else r.continue_())   # CAPTCHA ki photo dikhe
                j["tabs"], j["pre"] = {}, None
                if kind == "isbn":
                    com = page.context.new_page()
                    j["tabs"] = {"in": page, "com": com}
                com_tab = j["tabs"].get("com", page)
                com_tab.goto("https://www.amazon.com", timeout=90000, wait_until="domcontentloaded")
                wait_unblocked(j, com_tab)
                if not W.ensure_us_location(com_tab, "amazon.com") and kind == "isbn":
                    j["msg"] = "United Kingdom set nahi hua, .com tab me haath se set karein (20 sec)"
                    time.sleep(20)
            for rnd in range(3 if kind == "usps" else 1):   # jinka status nahi aaya, aakhir me dobara
                todo = [i for i in j["ids"] if i not in j["rows"] or (rnd and str(j["rows"][i].get("status", "")).startswith("NOT READ"))]
                for n, at in enumerate(range(0, len(todo), size)):
                    if not j["run"]:
                        break
                    batch = todo[at:at + size]
                    if n and n % 4 == 0 and kind not in ("rank", "isbn"):
                        clean_site(page.context, page)
                    found, j["err"] = {}, "page nahi khula"
                    for attempt in range(1, 2 if kind == "usps" else 4):   # USPS: baaki ID aakhir me
                        left = [i for i in batch if i not in found]
                        if not left or not j["run"]:
                            break
                        j["msg"] = f"{len(j['rows'])}/{len(j['ids'])} done, batch {n + 1}, koshish {attempt}"
                        try:
                            if kind in ("rank", "isbn"):
                                r = (read_rank if kind == "rank" else read_isbn)(j, page, left[0])
                                if r:
                                    found[left[0]] = r
                            elif kind == "fedex":
                                found.update(carriers.read_fedex(j, page, left, wait * attempt, blocked, wait_unblocked))
                            elif kind == "ups":
                                found.update(carriers.read_pair(j, kind, page, left, wait * attempt, blocked, wait_unblocked))
                            elif kind in carriers.SITES:
                                r = carriers.read(j, kind, page, left[0], wait * attempt, blocked, wait_unblocked)
                                if r:
                                    found[left[0]] = r
                            else:
                                found.update(read_tracking(j, kind, page, left, url, wait * attempt))
                        except Exception as e:
                            j["err"] = f"{type(e).__name__}: {str(e).splitlines()[0][:160] if str(e) else ''}"
                            j["msg"] = "Load fail - " + j["err"]
                            traceback.print_exc()   # run.bat wali window me
                            time.sleep(5 * attempt)
                    if not j["run"]:
                        j["rows"].update(found)
                        break
                    for i in batch:
                        j["rows"][i] = found.get(i) or {"status": "NOT READ: " + j.get("err", "page nahi khula")}
                    time.sleep(random.uniform(1, 2.5) if kind == "rank" else random.uniform(1, 2) if kind == "usps" else random.uniform(3, 6))
                    if j.get("one"):
                        j["run"] = False
            W.close_browser_session(session)
        j["msg"] = "Complete" if j["run"] else "Ruka hua hai, Resume dabayein"
    except Exception as e:
        j["msg"] = f"Error: {str(e)[:150]}"
    j["run"] = False

@router.get("/toolsx/export")
def export_all():
    """Ek Excel, har section ki alag sheet. Number text hi rehte hain."""
    from openpyxl import Workbook
    wb = Workbook()
    wb.remove(wb.active)
    for kind, j in JOBS.items():
        if kind in ("rank", "isbn") or not j["ids"]:
            continue
        ws = wb.create_sheet(kind.upper())
        cols = list(dict.fromkeys(k for r in j["rows"].values() for k in r if k != "id"))
        ws.append(["Tracking Number", *cols])
        for i in j["ids"]:
            ws.append([i, *[str(j["rows"].get(i, {}).get(c, "")) for c in cols]])
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.data_type = "s"
    if not wb.sheetnames:
        wb.create_sheet("Khali")
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": "attachment; filename=tracking_final.xlsx"})

@router.get("/tools")
def ui():
    return FileResponse(os.path.join(HERE, "tools.html"))

@router.get("/tools/{kind}")
def state(kind: str):
    j = JOBS[kind]
    return {"msg": j["msg"], "run": alive(j), "rows": [{"id": i, **j["rows"].get(i, {})} for i in j["ids"]]}

@router.post("/tools/{kind}/{cmd}")
def command(kind: str, cmd: str, body: dict):
    j = JOBS[kind]
    if cmd in ("stop", "pause"):
        j["run"] = False
        return {"ok": True}
    if alive(j):
        return {"error": "Abhi chal raha hai, pehle Stop karein"}
    if cmd == "clear":
        j.update(ids=[], rows={}, msg="Cleared")
        return {"ok": True}
    j["one"] = cmd == "next"   # Next Batch: ek batch karke ruk jao
    if cmd == "start" or (cmd == "next" and not j["ids"]):
        j["ids"] = list(dict.fromkeys(x for x in re.split(r"[\s,;]+", body.get("ids", "")) if len(x) >= 8))
        j["rows"] = {}
    elif cmd == "retry":
        j["rows"] = {k: v for k, v in j["rows"].items() if not str(v.get("status", "")).startswith(("NOT READ", "Rank nahi mila"))}
    size = max(1, min(CFG[kind][0], int(body.get("batch") or CFG[kind][0])))
    j["run"] = True
    j["thread"] = threading.Thread(target=run, daemon=True, args=(kind, body.get("browser", "edge"), size, max(10, int(body.get("wait") or 45)), body.get("url", "").strip()))
    j["thread"].start()
    return {"ok": True}
