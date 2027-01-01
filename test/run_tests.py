"""Offline tests. Asli Amazon / tracking sites par nahi jaate."""
import sys, types, ast, glob, os, builtins, py_compile, pathlib, json
APP = pathlib.Path(__file__).resolve().parent.parent / "app"
sys.path.insert(0, str(APP)); sys.dont_write_bytecode = True
RES = []
def test(name):
    def wrap(f):
        try: f(); RES.append(("PASS", name, ""))
        except Exception as e: RES.append(("FAIL", name, f"{type(e).__name__}: {str(e)[:200]}"))
    return wrap

real = True
try: import fastapi
except ImportError:   # sirf import ke liye nakli fastapi
    real = False
    class _A:
        def __init__(s, *a, **k): pass
        def __getattr__(s, n): return lambda *a, **k: (lambda f=None, *x: f)
    for n, names in {"fastapi": "FastAPI APIRouter UploadFile File Form HTTPException Request", "fastapi.responses": "FileResponse JSONResponse HTMLResponse StreamingResponse", "fastapi.middleware": "", "fastapi.middleware.cors": "CORSMiddleware", "pydantic": "BaseModel"}.items():
        m = sys.modules[n] = types.ModuleType(n)
        for a in names.split(): setattr(m, a, _A)
        m.__getattr__ = lambda n: _A
    sys.modules["fastapi"].File = sys.modules["fastapi"].Form = lambda *a, **k: None

for f in sorted(APP.glob("*.py")):
    @test(f"compile {f.name}")
    def _(): compile(f.read_text(encoding="utf-8"), f.name, "exec")
for m in "worker tools sites similar link_binding link_sources server".split():
    @test(f"import {m}")
    def _(): __import__(m)

@test("title match: galat book reject, sahi pass")
def _():
    import worker as W
    q = "THE BOOK OF VALOR Martha MacCallum"
    assert not W.title_author_match(q, "Unknown Valor by Martha MacCallum")
    assert W.title_author_match(q, "The Book of Valor by Martha MacCallum")
@test("Best Sellers: 50 ASIN padhe jate hain")
def _():
    import worker as W
    ids = json.dumps([{"id": f"B{i:09d}"} for i in range(50)])
    assert len(W.best_links(f"<div data-client-recs-list='{ids}'></div>", "https://x")) == 50
@test("ISBN pub date 2021 rule")
def _():
    import tools as T
    assert T._date_ok({"pub_date": "1 May 2023"}) is True
    assert T._date_ok({"pub_date": "1 May 2018"}) is False
    assert T._date_ok({}) is None
@test("11+3 link sources, naam alag")
def _():
    from link_sources import LINK_SOURCES as L
    assert len(L) == 14 and len({s["name"] for s in L}) == 14

from playwright.sync_api import sync_playwright
for page_name in ("index.html", "tools.html"):
    @test(f"{page_name} browser me bina JS error")
    def _():
        with sync_playwright() as p:
            b = p.chromium.launch(); pg = b.new_page(); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.route("http*://**", lambda r: r.abort())
            pg.goto((APP / page_name).as_uri()); pg.wait_for_timeout(2500); b.close()
        assert not errs, errs[:3]

@test("ISBN flow: 2 tab, .in -> .com (nakli pages)")
def _():
    import tools as T, worker as W
    nav = '<div id="nav-global-location-popover-link">Deliver to United Kingdom</div>'
    def serve(route):
        u = route.request.url; A, B = "9788172234980", "9780061122415"
        if "/dp/" in u:
            i, pr = (A, "250") if "8172234988" in u else (B, "900")
            body = f'{nav}<span id="productTitle">Alpha</span><div id="bylineInfo"><span class="author"><a>Ravi Kumar</a> (Author)</span></div><span id="productSubtitle">Paperback – 1 May 2023</span><div id="corePriceDisplay_desktop_feature_div"><span class="a-price"><span class="a-offscreen">₹{pr}</span></span></div><div id="detailBullets_feature_div"><ul><li><span><span>ISBN-13 : </span><span>{i}</span></span></li></ul></div>'
        elif "/s?" in u:
            a = "8172234988" if ".in" in u and A in u else "0061122416"
            body = f'{nav}<div data-component-type="s-search-result" data-asin="{a}"><h2><a href="/dp/{a}">Alpha</a></h2>Ravi Kumar</div>'
        else: body = nav
        route.fulfill(status=200, content_type="text/html; charset=utf-8", body=body)
    seen = []
    def launch(p, *a, **k):
        ctx = p.chromium.launch().new_context(); ctx.route("**/*", serve); ctx.route = lambda *a, **k: None
        ctx.on("page", lambda pg: seen.append(pg))
        return ctx, ctx.new_page(), True
    W.launch_browser_session = launch
    T.time.sleep = lambda s: None
    j = T.JOBS["isbn"]; j.update(ids=["9788172234980"], rows={}, run=True)
    T.run("isbn", "edge", 1, 20, "")
    st = j["rows"]["9788172234980"]["status"]
    assert len(seen) == 2 and "9780061122415" in str(j["rows"]) and not st.startswith("NOT READ"), (len(seen), j["rows"])

@test("javascript:void(0) link nahi khulta")
def _():
    import worker as W
    assert W.safe_goto_url(None, "javascript:void(0);") is False

@test("export column ka default kram")
def _():
    import re
    s = (APP / "index.html").read_text(encoding="utf-8")
    block = s[s.index("let COLUMNS_CONFIG = ["):]
    keys = re.findall(r'key: "(\w+)"', block[:block.index("];")])
    assert keys[:14] == "source work_date isbn13 title currency price author publisher binding language pub_date weight mrp sales_rank".split(), keys[:14]
    assert len(keys) == len(set(keys))

@test("product page par jhootha captcha nahi")
def _():
    import worker as W
    class L:
        def count(self): return 1
    class P:
        def locator(self, s): return L()
    assert W.has_human_captcha_challenge(P(), "<p>I am human</p>") is False

@test("Track123: status, date-time, remark sahi jagah se")
def _():
    s = (APP / "ext" / "track.js").read_text(encoding="utf-8")
    fn = s[s.index("function snap(ids)"):s.index("function engine(c)")]
    card = lambda n, st, rm, dt: f"<div style='display:flex;justify-content:space-between'><div><div>{st}</div><div>{n}</div></div><div><div>{rm}</div><div>{dt}</div></div></div>"
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page()
        pg.set_content(card("AAA111", "Delivered", "Left at front door", "2026-12-30 10:15") + card("BBB222", "In transit", "Arrived at hub", "2026-12-29 08:00"))
        rows = pg.evaluate("(" + fn + ")", ["AAA111", "BBB222"])["rows"]; b.close()
    got = [(r["id"], r["status"], r["date"], r["remark"]) for r in rows]
    assert got == [("AAA111", "Delivered", "2026-12-30 10:15", "Left at front door"), ("BBB222", "In transit", "2026-12-29 08:00", "Arrived at hub")], got

@test("price na mile to .com wala ISBN = US")
def _():
    import tools as T
    old = T._book, T._find, T._open
    a = {"title": "Alpha", "author": "A Kumar", "binding": "Paperback", "isbn": "9788100000001", "price": "200"}
    u = {"title": "Alpha", "binding": "Hardcover", "isbn": "9780000000002"}
    T._book = lambda j, p, base, mkt, isbn=None, url=None: a if isbn == a["isbn"] else {}
    T._find = lambda *x, **k: {"hardcover": u}
    T._open = lambda *x: None
    T._in_book, keep = (lambda j, p, t: a), T._in_book
    try: r = T.read_isbn({}, None, a["isbn"])
    finally: T._book, T._find, T._open = old; T._in_book = keep
    assert r.get("us_isbn") == u["isbn"] and r.get("india_isbn") == a["isbn"], r

@test("final Excel me har courier ki sheet, ID text")
def _():
    import io, tools as T, openpyxl
    got = {}
    old, T.Response = T.Response, lambda body, **k: got.update(b=body)
    T.JOBS["ups"].update(ids=["1Z1BH0910317069207"], rows={}); T.JOBS["fedex"].update(ids=["387527048358"], rows={})
    T.export_all(); T.Response = old
    wb = openpyxl.load_workbook(io.BytesIO(got["b"]))
    assert {"UPS", "FEDEX"} <= set(wb.sheetnames) and wb["FEDEX"]["A2"].value == "387527048358"

@test("FedEx: ek table se kai ID ka data")
def _():
    import carriers as C
    html = "<table><tr><th>Tracking ID</th><th>Ship date</th><th>Status</th><th>Service</th></tr>" + "".join(f"<tr><td>{i}</td><td>12/1/26</td><td>{s}</td><td>Ground</td></tr>" for i, s in (("111111111111", "Delivered"), ("222222222222", "In transit"))) + "</table>"
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(); pg.set_content(html)
        got = C.table_rows(pg, ["111111111111", "222222222222"]); b.close()
    assert got["222222222222"] == {"ship_date": "12/1/26", "status": "In transit", "service": "Ground"} and len(got) == 2, got

@test("tools: tracking me ISBN tab nahi, #isbn me sirf ISBN; bulk box nahi")
def _():
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("http*://**", lambda r: r.abort())
        url = (APP / "tools.html").as_uri()
        pg.goto(url); assert not pg.is_visible("#t_isbn") and pg.is_visible("#t_ups") and not pg.query_selector("#all")
        pg.fill("#ids", "111"); pg.click("#t_ups"); assert pg.input_value("#ids") == ""
        pg2 = b.new_page(); pg2.goto(url + "#isbn"); assert not pg2.is_visible("#t_ups"); b.close()
    assert not errs, errs

@test("USPS: safed page par F5, data milte hi aage")
def _():
    import tools as T
    class P:
        loads = 0
        def goto(s, *a, **k): s.loads += 1
        reload = goto
        def evaluate(s, js): return [] if s.loads < 2 else [{"trackingNumber": "A1", "status": "Delivered"}]
        def inner_text(s, *a, **k): return "" if s.loads < 2 else "x" * 100
    clock = [0]
    old = T.time.sleep, T.time.time, T.wait_unblocked
    T.time.sleep = lambda s: clock.__setitem__(0, clock[0] + s); T.time.time = lambda: clock[0]; T.wait_unblocked = lambda *a: None
    try: pg = P(); r = T.read_usps({"run": True}, pg, ["A1"], "u=", 45)
    finally: T.time.sleep, T.time.time, T.wait_unblocked = old
    assert r["A1"]["status"] == "Delivered" and pg.loads == 2 and clock[0] <= 6, (r, pg.loads, clock)

@test("7 din wali books yaad rehti hain")
def _():
    import worker as W, tempfile, os
    old, W.SEEN_FILE = W.SEEN_FILE, os.path.join(tempfile.mkdtemp(), "s.json")
    try:
        W.remember_seen("B000000001"); W.remember_seen("B000000002")
        assert set(W.recent_seen()) == {"B000000001", "B000000002"}
    finally: W.SEEN_FILE = old

@test("3 din ka repeat rule aur blueprint ka version")
def _():
    import worker as W
    assert W.SEEN_DAYS == 3
    root = APP.parent
    v = (root / "VERSION.txt").read_text().strip()
    text = (root / "00_AI_READ_FIRST.md").read_text(encoding="utf-8")
    assert f"Current version: {v}" in text and f"- {v}:" in text, "blueprint update karna bhool gaye"

@test("tracking ke naye button")
def _():
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("http*://**", lambda r: r.abort())
        pg.goto((APP / "tools.html").as_uri())
        text = pg.inner_text("#btns") + pg.inner_text("#chips")
        b.close()
    assert not errs and all(x in text for x in ("Next Batch", "Save Queue", "Reset All", "Not Read")), (errs, text)

@test("dusri bhasha ke edition nahi khulte, saari print binding milti hain")
def _():
    import link_binding as LB
    html = ('<div id="tmmSwatches"><ul><li><a href="/dp/B000000001?ref=tmm_hrd_swatch_0">Hardcover</a></li>'
            '<li><a href="/dp/B000000002?ref=tmm_pap_swatch_0">Paperback</a></li></ul></div>'
            '<a href="/dp/B000000003?ref=tmm_pap_swatch_0">Spanish Edition Paperback</a>')
    found, _ = LB.binding_links(html)
    assert set(found) == {"B000000001", "B000000002"}, found

@test("extension ka search aur rang")
def _():
    js = (APP.parent / "extension" / "chrome" / "ui.js").read_text(encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page()
        pg.set_content("<button>Reset All</button><table><tr><th>ID</th></tr><tr><td>1 Delivered</td></tr><tr><td>2 Transit</td></tr></table>")
        pg.add_script_tag(content=js); pg.fill(".wbar input", "deliver"); pg.wait_for_timeout(100)
        text, cls = pg.inner_text(".wbar b"), pg.get_attribute("button", "class"); b.close()
    assert text == "1/2" and cls == "w4", (text, cls)

@test("Scholastic product page: saare field padhe jate hain")
def _():
    import sites as S
    body = ("<div>Free shipping for orders above ₹500</div><div>Cart ₹0.00</div><div id=p></div><script>setTimeout(()=>p.innerHTML="
            "'<h3>EYE OF THE DRAGON</h3><div>ISBN: 9789359543512</div><div>Author: <a>Glenn Dakin</a></div><div>Binding: Paperback</div>"
            "<div>Pages: 320</div><div>Language: English</div><div>Availability: Out Of Stock</div><div>₹450</div>',500)</script>")
    url = "https://homelearning.scholastic.co.in/products/view-product/5212"
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page()
        pg.route("**/*", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=body))
        r = S.read_scholastic(pg, url); b.close()
    got = [r.get(k) for k in ("title", "isbn13", "author", "binding", "pages", "language", "price", "publisher")]
    assert got == ["EYE OF THE DRAGON", "9789359543512", "Glenn Dakin", "Paperback", "320", "English", "450", ""], got

for r in RES: print(*r, sep=" | ")
print(f"\nPASS {sum(r[0]=='PASS' for r in RES)} / {len(RES)}" + ("" if real else "  (fastapi nahi mila: API routes test nahi hue)"))
sys.exit(any(r[0] == "FAIL" for r in RES))
