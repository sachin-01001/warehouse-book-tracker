"""Goodreads / Simon & Schuster India / Scholastic India. Data usi site se; jo na mile wo blank."""
import json, random, re, time
from urllib.parse import urljoin
from bs4 import BeautifulSoup
import worker as W

def links(page, pat):
    hrefs = page.eval_on_selector_all("a[href]", "a=>a.map(x=>x.href)")
    return list(dict.fromkeys(h.split("?")[0] for h in hrefs if re.search(pat, h)))

def collect(page, url, count=None):
    count = max(0, int(count or 0))   # 0 ya khali = All
    if "goodreads" in url:
        pat, pages = r"/book/show/\d", [url] + [f"{url}?page={n}" for n in range(2, (count or 100) + 1)]
    elif "simonandschuster" in url:
        pat, pages = r"97[89]\d{10}", [url] + [f"{url}?Nrpp=80&No={80 * k}" for k in range(1, 3 if count < 0 else count or 100)]
    else:
        pat, pages = r"/products/view-product/\d+", [url]
    found = {}
    for attempt in (1, 2):
        for n, u in enumerate(pages, 1):
            if W._stopped() or not W.safe_goto_url(page, u):
                continue
            page.wait_for_timeout(4000)
            W.scroll_whole_page(page)
            stuck = False
            if "scholastic" in url:
                for label in ("Newest", "List View"):   # ho sake to
                    try:
                        page.get_by_text(label, exact=False).first.click(timeout=4000)
                        page.wait_for_timeout(2000)
                    except Exception:
                        pass
                for _ in range(3 if count < 0 else count or 100):
                    before = len(links(page, pat))
                    try:
                        page.get_by_text(re.compile(r"load more", re.I)).first.click(timeout=8000)
                    except Exception:
                        break
                    end = time.time() + 20
                    while time.time() < end and len(links(page, pat)) <= before:
                        page.wait_for_timeout(1000)
                    if len(links(page, pat)) <= before:
                        stuck = True
                        break
            new = set(links(page, pat)) - set(found)
            found.update(dict.fromkeys(links(page, pat)))
            if not new:
                break
            W.update_progress(status_msg=f"Page {n}: kul {len(found)} books mili")
        if not stuck or attempt == 2:
            break
        page.context.clear_cookies(domain=re.compile("scholastic"))   # sirf isi site ka
        page.evaluate("()=>{localStorage.clear();sessionStorage.clear()}")
    return list(found)

def parse(html, url):
    soup = BeautifulSoup(html, "lxml")
    ld = {}
    for s in soup.select("script[type='application/ld+json']"):
        try:
            d = json.loads(s.string)
            for x in d if isinstance(d, list) else d.get("@graph", [d]):
                if x.get("@type") in ("Book", "Product"):
                    ld.update(x)
        except Exception:
            pass
    text = soup.get_text("\n", strip=True)
    def label(names):
        m = re.search(rf"^(?:{names})\s*:?[ \t]*\n?:?\s*(.{{1,80}})$", text, re.I | re.M)
        return m.group(1).strip() if m else ""
    def name(v):
        v = v if isinstance(v, list) else [v]
        return ", ".join(str(a.get("name", "") if isinstance(a, dict) else a or "") for a in v).strip(", ")
    offer = ld.get("offers") or {}
    offer = offer[0] if isinstance(offer, list) else offer
    h1 = soup.select_one("h1")
    isbn = re.search(r"97[89]\d{10}", f"{ld.get('isbn') or ld.get('gtin13') or ''} {url} {label('ISBN(?:-?13)?')}".replace("-", ""))
    return {"title": ld.get("name") or (h1.get_text(" ", strip=True) if h1 else ""),
            "author": name(ld.get("author")) or label("Authors?|By"),
            "isbn13": isbn.group(0) if isbn else "",
            "publisher": name(ld.get("publisher")) or label("Publisher|Imprint"),
            "pub_date": str(ld.get("datePublished") or label("Publication Date|Publish Date|Published|First published")),
            "binding": str(ld.get("bookFormat") or label("Format|Binding")).split("/")[-1],
            "language": name(ld.get("inLanguage")) or label("Language"),
            "pages": str(ld.get("numberOfPages") or label("Pages|No\\. of Pages|Page Count|Number of Pages")),
            "weight": label("Weight|Item Weight"),
            "price": str(offer.get("price", "")), "mrp": label("MRP"),
            "currency": offer.get("priceCurrency", ""), "url": url}

def parse_scholastic(text, url):
    """Product page: title, uske neeche 'ISBN:', 'Author:', 'Binding:' ... phir price."""
    lines = [x.strip() for x in text.split("\n") if x.strip()]
    at = next((n for n, x in enumerate(lines) if re.match(r"ISBN\s*:", x, re.I)), None)
    if not at:
        return {}
    def label(name):
        for n, x in enumerate(lines[at:], at):
            m = re.match(rf"{name}\s*:\s*(.*)$", x, re.I)
            if m:   # value usi line me ya agli line me
                nxt = lines[n + 1] if n + 1 < len(lines) and ":" not in lines[n + 1] else ""
                return m.group(1).strip() or nxt
        return ""
    price = re.search(r"₹\s*([\d,]+(?:\.\d+)?)", "\n".join(lines[at:]))   # header/cart ka ₹ nahi
    price = price.group(1).replace(",", "") if price else ""
    isbn = re.search(r"97[89]\d{10}", label("ISBN").replace("-", ""))
    return {"title": lines[at - 1], "isbn13": isbn.group(0) if isbn else "", "author": label("Author"),
            "binding": label("Binding"), "pages": label("Pages"), "language": label("Language"),
            "publisher": label("Publisher"), "price": price, "mrp": price,
            "currency": "INR" if price else "", "url": url}

def read_scholastic(page, url):
    """JavaScript page: 'ISBN:' dikhne tak ruko, 3 koshish."""
    for _ in range(3):
        try:
            page.goto(url, timeout=60000, wait_until="domcontentloaded")
            page.wait_for_function("() => /ISBN\\s*:/i.test(document.body.innerText) && /Binding\\s*:/i.test(document.body.innerText)", timeout=20000)
        except Exception:
            pass   # jitna dikh raha hai utna padho
        try:
            row = parse_scholastic(page.inner_text("body"), url)
        except Exception:
            row = {}
        if row:
            return row
    return {}

def print_format(page, row):
    """S&S: eBook ho to print binding kholo; sirf eBook ho to None."""
    if not re.search(r"e-?book", row.get("binding", ""), re.I):
        return row
    for label in ("Hardcover", "Paperback", "Board Book"):
        try:
            page.get_by_role("link", name=re.compile(label, re.I)).first.click(timeout=4000)
            page.wait_for_timeout(3000)
            new = parse(page.content(), page.url.split("?")[0])
        except Exception:
            continue
        if new["isbn13"] not in ("", row.get("isbn13")) and not re.search(r"e-?book", new["binding"], re.I):
            return new
    return None

def amazon_fill(page, row):
    """Goodreads par jo nahi hota wo Amazon.com se, ISBN se."""
    keys = ("price", "publisher", "weight", "mrp", "sales_rank")
    ten = W.isbn13_to_10(row.get("isbn13", "")) if row.get("isbn13") else ""
    if not ten or all(row.get(k) for k in keys):
        return
    url = f"https://www.amazon.com/dp/{ten}"
    try:
        if W.safe_goto_url(page, url):
            W.ensure_us_location(page, "amazon.com")
            a = W.parse_product_page_dom(page.content(), url, "amazon.com") or {}
            if not row.get("price") and a.get("price"):
                row["currency"] = a.get("currency", "")
            for k in keys:
                row[k] = row.get(k) or a.get(k, "")
    except Exception:
        pass

def run(page, source, done, fields, add_rows, count=None):
    urls, n = collect(page, source["url"], count), 0
    for i, u in enumerate(urls, 1):
        if W._stopped():
            break
        W.update_progress(current_item=f"{source['name']} [book {i}/{len(urls)}]")
        W._book_timer()
        row = {}
        scholastic = "scholastic" in u
        if scholastic:
            row = read_scholastic(page, u)
            if row and not row["publisher"]:
                row["publisher"] = source["name"]
        for _ in range(0 if scholastic else 3):
            if W.safe_goto_url(page, u):
                try:   # title dikhte hi padho
                    page.wait_for_selector("h1", timeout=10000)
                    page.wait_for_timeout(300)
                except Exception:
                    pass
                row = parse(page.content(), u)
                if row["title"]:
                    break
        if "simonandschuster" in u and row.get("title"):
            row = print_format(page, row)
            if row is None:
                continue
        if "goodreads" in u and row.get("title"):
            amazon_fill(page, row)
        if not row.get("title"):
            row = {"title": f"NOT READ: {u}", "url": u}
        if row.get("isbn13") and row["isbn13"] in done:
            continue
        row = W.apply_selected_fields_to_row(row, fields)
        n += 1
        row.update(_any_lang=True, priority=n, search_source=source["name"], asin=row.get("isbn13", ""),
                   marketplace=u.split("/")[2])
        add_rows([row])
        time.sleep(random.uniform(2, 4))
    return n
