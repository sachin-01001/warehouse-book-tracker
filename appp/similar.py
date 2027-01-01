"""Title+Author: sahi match sirf Kindle ho to milti-julti English print book dhoondo."""
import io, re
from bs4 import BeautifulSoup
import worker as W

def _words(t):
    return set(re.findall(r"[a-z0-9]+", (t or "").split(":")[0].lower())) - {"the", "a", "an", "of", "and", "with"}

def _hash(page, url):
    from PIL import Image
    img = Image.open(io.BytesIO(page.context.request.get(url, timeout=15000).body())).convert("L").resize((9, 8))
    p = list(img.getdata())
    return [p[r * 9 + c] > p[r * 9 + c + 1] for r in range(8) for c in range(8)]

def held_info(soup):
    """Kindle page se title, author surname aur cover."""
    title = soup.select_one("#productTitle")
    author = soup.select_one("#bylineInfo .author a")
    img = soup.select_one("#landingImage, #ebooksImgBlkFront, #imgTagWrapperId img")
    name = re.findall(r"[a-z]+", author.get_text().lower()) if author else []
    return {"title": title.get_text(strip=True) if title else "", "surname": name[-1] if name else "",
            "cover": img.get("src", "") if img else ""}

def candidates(page, search_html, base, held):
    """(url, title_poora_match) - author zaroori; title ya cover 70%+."""
    cards = BeautifulSoup(search_html, "lxml")
    want = _words(held["title"])
    if not held["surname"] or not want:
        return
    for u in W.organic_search_urls(search_html, base, 10, True, books_only=True):   # foreign edition yahin hat jate hain
        card = cards.select_one(f"div[data-asin='{u.rsplit('/', 1)[-1]}']")
        if not card:
            continue
        text = card.get_text(" ", strip=True).lower()
        if held["surname"] not in re.findall(r"[a-z]+", text):
            continue
        h2 = card.select_one("h2")
        got = _words(h2.get_text(" ", strip=True) if h2 else "")
        ok = len(want & got) / len(want) >= 0.7
        img = card.select_one("img.s-image")
        if not ok and img and held["cover"]:
            try:
                a, b = _hash(page, held["cover"]), _hash(page, img["src"])
                ok = sum(x == y for x, y in zip(a, b)) / 64 >= 0.7
            except Exception:
                pass
        if ok:
            yield u, got == want
