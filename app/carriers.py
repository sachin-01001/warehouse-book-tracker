"""Aramex, DPD, FedEx, UPS tracking + courier pehchaan. Live sites par abhi jaancha nahi gaya."""
import os, re, time
SITES = {"aramex": "https://www.aramex.com/ae/en/track/results?ShipmentNumber={}",
         "dpd": "https://track.dpd.co.uk/search?reference={}",
         "fedex": "https://www.fedex.com/fedextrack/?trknbr={}",
         "ups": "https://www.ups.com/track?loc=en_US&tracknum={}&requester=ST/"}
DT = re.compile(r"\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{4}-\d\d-\d\d|\d{1,2} [A-Z][a-z]{2,8}(?: \d{4})?|[A-Z][a-z]{2,8} \d{1,2}(?:, ?\d{4})?")
ST = re.compile(r"delivered|out for delivery|in transit|on the way|shipment|collected|picked up|exception|held|returned|label created|created", re.I)
FEDEX = {"ship_date": "Ship date", "shipper": "Shipper city, state|From", "recipient": "Recipient city, state|To",
         "status": "Status", "delivered": "Delivered date|Delivered", "scheduled": "Scheduled delivery date|Scheduled delivery", "service": "Service"}

def detect(line):
    """'Carrier <tab> ID' ya sirf ID -> (kind, id). Pata na chale to kind ''."""
    ids = [t for t in re.findall(r"[0-9A-Za-z]{8,}", line) if sum(c.isdigit() for c in t) >= 8]
    if not ids:
        return "", ""
    i, name = ids[-1].upper(), line.lower()
    for word, kind in (("usps", "usps"), ("aramex", "aramex"), ("dhl", "dhl"), ("dpd", "dpd"), ("fedex", "fedex"), ("ups", "ups"), ("track123", "t123")):
        if word in name:
            return kind, i
    for pat, kind in ((r"1Z\w{16}", "ups"), (r"9[1-5]\d{18,24}", "usps"), (r"61\d{14}", "dhl"), (r"\d{12}", "fedex"), (r"\d{11}", "aramex"), (r"\d{10}", "dpd")):
        if re.fullmatch(pat, i):
            return kind, i
    return "", i

def has(num, text):
    return num in re.sub("[ \u00a0]", "", text)   # DPD number tod kar likhta hai

def _after(lines, head, n=1):
    i = next((i for i, x in enumerate(lines) if re.match(head, x, re.I)), None)
    return lines[i + n] if i is not None and i + n < len(lines) else ""

def _stage(t):
    for pat, s in ((r"out for delivery", "Out for Delivery"), (r"return|way back", "Returning"), (r"not delivered|undelivered", "Exception"),
                   (r"(has been|was|parcel|shipment) delivered|^delivered", "Delivered"), (r"created", "Created")):
        if re.search(pat, t, re.I):
            return s
    return "In Transit"

def parse(kind, text):
    lines = [x.strip() for x in text.split("\n") if x.strip()]
    if kind == "aramex":
        remark, when = _after(lines, r"latest update"), _after(lines, r"latest update", 2)
        if not DT.search(when):
            return {}
        t = re.search(r"\d{1,2}:\d\d\s*[AP]M", when, re.I)
        place = ", ".join(x for x in (_after(lines, r"destination$", 2), _after(lines, r"destination$")) if x)
        return {"status": _stage(remark), "date": DT.search(when).group(0), "time": t.group(0) if t else "", "location": place, "remark": remark}
    if kind == "dpd":
        m = re.search(r"(\d{1,2} [A-Z][a-z]{2} \d{4})\s+(\d\d:\d\d)\s+([^\n\t]+)[\n\t]+\s*([^\n\t]+)", text)
        return {"status": _stage(m[4]), "date": m[1], "time": m[2], "location": m[3].strip(), "remark": m[4].strip()} if m else {}
    if kind == "ups":
        row = _generic(kind, text)
        if row:   # status pehle jaisa hi
            m = re.match(r"(.*?),?\s*(\d\d/\d\d/\d{4}),?\s*(?:at )?(\d{1,2}:\d\d\s*[AP]\.?M\.?)?", _after(lines, r"last location"))
            if m:
                row.update(location=m[1], date=m[2], time=(m[3] or "").replace(".", ""))
            remark = _after(lines, r"latest update")
            if remark:
                row["remark"] = remark
            elif re.search(r"help and support", row.get("remark", ""), re.I):
                row["remark"] = ""
        return row
    return _generic(kind, text)

def _generic(kind, text):
    lines = [x.strip() for x in text.split("\n") if x.strip()]
    if kind == "fedex":
        out = {}
        for key, names in FEDEX.items():
            for n, line in enumerate(lines[:-1]):
                if re.fullmatch(f"(?:{names}):?", line, re.I):
                    out[key] = lines[n + 1]
                    break
        return out if out.get("status") else {}
    # history ka sabse upar (latest) event
    start = next((n for n, x in enumerate(lines) if re.search(r"history|progress|activity|journey", x, re.I)), 0)
    d = next((n for n in range(start, len(lines)) if DT.search(lines[n])), None)
    status = next((x for x in lines if ST.search(x) and len(x) < 60), "")
    if d is None or not status:
        return {}
    near = [x for x in lines[d + 1:d + 5] if not DT.search(x) and not re.fullmatch(r"[\d: apmAPM.]+", x)]
    place = next((x for x in near if "," in x and len(x) < 60), "")
    remark = next((x for x in near if x != place and len(x) > 8), "")
    tm = next((x for x in lines[d:d + 2] if re.search(r"\d{1,2}:\d\d", x)), "")
    return {"status": status, "date": lines[d] if tm in ("", lines[d]) else f"{lines[d]} {tm}", "location": place, "remark": remark}

def read(j, kind, page, num, wait, blocked, unblock):
    page.goto(SITES[kind].format(num), timeout=90000, wait_until="domcontentloaded")
    typed, end = False, time.time() + wait
    while time.time() < end and j["run"]:
        time.sleep(0.5)
        t0 = time.time()
        unblock(j, page)
        end += time.time() - t0   # CAPTCHA ka hold wait me nahi ginte
        text = page.inner_text("body")
        row = parse(kind, text) if has(num, text) else {}
        if row:
            return row
        if not typed and not has(num, text):   # direct link na chale to box me ID daalo
            box = page.locator("input[type=text]:visible:not([placeholder*=ostcode]), input[type=search]:visible, textarea:visible").first
            if box.count():
                box.fill(num)
                box.press("Enter")
                typed = True
    os.makedirs("debug", exist_ok=True)   # jaanch ke liye page ka text
    with open(f"debug/{kind}_{num}.txt", "w", encoding="utf-8") as f:
        f.write(page.url + "\n" + page.inner_text("body"))
    return {}

FEDEX_MULTI = "https://www.fedex.com/apps/fedextrack/?tracknumbers={}"
COLS = {"ship_date": r"ship date", "shipper": r"shipper|from", "recipient": r"recipient|^to\b", "status": r"status",
        "delivered": r"deliver(ed|y) date|^delivered", "scheduled": r"scheduled", "service": r"service"}
TABLE_JS = """ids => {
  const cells = r => [...r.querySelectorAll('th,td,[role=columnheader],[role=cell],[role=gridcell]')].map(c => c.innerText.trim());
  const out = {};
  for (const t of document.querySelectorAll('table,[role=table],[role=grid]')) {
    const rows = [...t.querySelectorAll('tr,[role=row]')];
    if (rows.length < 2) continue;
    const head = cells(rows[0]);
    for (const r of rows.slice(1)) { const id = ids.find(i => r.innerText.includes(i)); if (id) out[id] = {head, cells: cells(r)}; }
  }
  return out;
}"""

def table_rows(page, ids):
    """Result table se har ID ki row, heading ke hisaab se."""
    out = {}
    for num, r in page.evaluate(TABLE_JS, ids).items():
        row = {}
        for key, pat in COLS.items():
            n = next((n for n, h in enumerate(r["head"]) if re.search(pat, h.replace("\n", " "), re.I)), None)
            if n is not None and n < len(r["cells"]):
                row[key] = r["cells"][n]
        if row.get("status"):
            out[num] = row
    return out

def read_fedex(j, page, ids, wait, blocked, unblock):
    """30 ID ek saath; jo table me na mile wo ek-ek karke."""
    page.goto(FEDEX_MULTI.format(",".join(ids)), timeout=90000, wait_until="domcontentloaded")
    found, end = {}, time.time() + wait
    while time.time() < end and j["run"] and len(found) < len(ids):
        time.sleep(0.5)
        unblock(j, page)
        found.update(table_rows(page, ids))
    for num in ids:
        if num not in found and j["run"]:
            j["msg"] = f"FedEx {num}: batch me nahi mila, akele check"
            row = read(j, "fedex", page, num, wait, blocked, unblock)
            if row:
                found[num] = row
    return found

def read_pair(j, kind, page, ids, wait, blocked, unblock):
    """2 ID do tab me saath load; jo na mile wo akele."""
    tabs = [page] + [page.context.new_page() for _ in ids[1:]]
    found = {}
    try:
        for tab, num in zip(tabs, ids):
            try:
                tab.goto(SITES[kind].format(num), timeout=90000, wait_until="commit")
            except Exception:
                pass
        end = time.time() + wait
        while time.time() < end and j["run"] and len(found) < len(ids):
            time.sleep(0.5)
            for tab, num in zip(tabs, ids):
                t0 = time.time()
                unblock(j, tab)
                end += time.time() - t0
                try:
                    text = tab.inner_text("body", timeout=2000)
                    row = parse(kind, text) if has(num, text) else {}
                except Exception:
                    row = {}
                if row:
                    found[num] = row
    finally:
        for tab in tabs[1:]:
            tab.close()
    for num in ids:
        if num not in found and j["run"]:
            row = read(j, kind, page, num, wait, blocked, unblock)
            if row:
                found[num] = row
    return found
