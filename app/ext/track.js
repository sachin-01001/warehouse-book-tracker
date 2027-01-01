(() => {
const api = typeof browser !== "undefined" ? browser : chrome;
const sleep = ms => new Promise(r => setTimeout(r, ms));
function fill(ids) {
  const vis = e => e.offsetParent !== null;
  const box = [...document.querySelectorAll("textarea")].find(vis) || [...document.querySelectorAll("input[type=text],input:not([type])")].find(vis);
  const btn = [...document.querySelectorAll("button,[role=button],a,div,span")].find(e => vis(e) && /^(track|search|submit|track shipment)$/i.test((e.textContent || "").trim()));
  if (!box || !btn) return false;
  const proto = box.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, "value").set.call(box, ids.join(box.tagName === "TEXTAREA" ? "\n" : ","));
  box.dispatchEvent(new Event("input", { bubbles: true }));
  setTimeout(() => btn.click(), 500);
  return true;
}
function snap(ids) { // abhi page par jo dikh raha hai
  const ST = /delivered|in transit|out for delivery|info received|not found|no tracking|exception|expired|delivery failed|failed attempt|available for pickup|pick ?up|pending|en route|processed|arrived|departed|electronic notification|tendered/i;
  const body = document.body.innerText;
  if (/access denied|captcha|verify you are human|too many requests/i.test(document.title + " " + body.slice(0, 600))) return { blocked: true };
  const leaves = (function all(root) { return [...root.querySelectorAll("*")].flatMap(e => e.shadowRoot ? [e, ...all(e.shadowRoot)] : [e]); })(document.body).filter(e => !e.children.length && !/^(SCRIPT|STYLE|TEXTAREA)$/.test(e.tagName));
  const DT = /\d{4}-\d{2}-\d{2}|\d{1,2}\/\d{1,2}\/\d{4}|[A-Z][a-z]{2,8} \d{1,2},? \d{4}/;
  const row = (id, t) => {   // ID ke upar status; dusri taraf date-time, uske upar remark
    const lines = t.split("\n").map(x => x.trim()).filter(Boolean);
    const k = lines.findIndex(x => x.includes(id)), d = lines.findIndex(x => DT.test(x));
    const above = k > 0 && ST.test(lines[k - 1]) ? lines[k - 1] : (t.match(ST) || [""])[0];
    const remark = d > 0 && !lines[d - 1].includes(id) && lines[d - 1] !== above ? lines[d - 1] : "";
    return { id, status: above, remark, date: d < 0 ? "" : lines[d], details: "" };
  };
  return { rows: ids.map(id => {
    let el = leaves.find(e => e.textContent.includes(id));
    let part = "";
    while (el && el !== document.body) {
      const t = el.innerText || "";
      if (ids.some(o => o !== id && t.includes(o))) break;
      if (ST.test(t) && DT.test(t)) return row(id, t);
      if (ST.test(t) && !part) part = t;
      el = el.parentElement;
    }
    if (part) return row(id, part);
    if (ids.length === 1 && body.includes(id)) return ST.test(body) ? row(id, body) : { id, status: "CHECK DETAILS", remark: "", date: "", details: body.slice(0, 5000) };
    return null;
  }), text: body.slice(0, 5000) };
}
function engine(c) {
  let busy = false, fails = 0;
  const p = c.p, get = async () => api.storage.local.get(["Ids", "At", "Rows", "Run", "Tab", "Url", "Size", "Msg"].map(k => p + k));
  const val = async k => (await get())[p + k];
  const set = o => api.storage.local.set(Object.fromEntries(Object.entries(o).map(([k, v]) => [p + k, v])));
  const exec = async (tabId, func, ids) => { try { return (await api.scripting.executeScript({ target: { tabId }, func, args: [ids] }))[0].result; } catch (e) { return null; } };
  async function open(url) {
    let tab = await val("Tab");
    try { if (!tab) throw 0; await api.tabs.update(tab, { url, active: true }); }
    catch (e) { tab = (await api.windows.create({ url, focused: false })).tabs[0].id; await set({ Tab: tab }); }
    await sleep(2000);
    return tab;
  }
  async function read(ids) { // 3 koshish, har baar zyada intezar
    const best = ids.map(() => null);
    for (let a = 1; a <= 3; a++) {
      const g = await api.storage.local.get([p + "Method", p + "Wait"]);
      const first = g[p + "Method"] || (c.fill ? "box" : "url");
      const method = c.fill || a === 2 ? (c.fill ? "box" : first === "url" ? "box" : "url") : first;
      const site = await val("Url");
      const tab = await open(method === "box" && !c.fill ? (site || "https://webtrack.dhlecs.com/home") : c.url(ids, site));
      if (method === "box") {
        let ok = false;
        for (let i = 0; i < 45 && !ok && await val("Run"); i++) { ok = await exec(tab, fill, ids); if (!ok) await sleep(2000); }
        if (!ok) continue;
      }
      let last = "", same = 0;
      for (let i = 0; i < Math.max(30, (g[p + "Wait"] || 15) * 3) * a; i++) {
        await sleep(2000);
        if (!await val("Run")) return { stopped: true };
        const s = await exec(tab, snap, ids);
        if (!s) continue;
        if (s.blocked) return { blocked: true };
        s.rows.forEach((r, k) => { if (r && (!best[k] || r.status !== "CHECK DETAILS")) best[k] = r; });
        if (s.text) await set({ Debug: s.text });
        const n = best.filter(Boolean).length, sig = JSON.stringify(s.rows);
        same = sig === last ? same + 1 : 0; last = sig;
        await set({ Msg: `Load ho raha hai: ${n}/${ids.length} mile (koshish ${a})` });
        if (n === ids.length && same >= (best.some(r => r.status === "CHECK DETAILS") ? 8 : 2)) {
          await set({ Method: method, Wait: Math.round(((g[p + "Wait"] || i) + i) / 2) });
          return { rows: best };
        }
        if (n && same >= 15) break;
      }
      if (best.every(Boolean)) break;
      if (best.some(Boolean) && (a > 1 || !c.fill)) break;
    }
    return { rows: best };
  }
  async function loop() {
    if (busy) return;
    busy = true;
    const alive = setInterval(() => api.runtime.getPlatformInfo(), 20000);
    try {
      while (await val("Run")) {
        const ids = await val("Ids") || [], at = await val("At") || 0;
        if (at >= ids.length) { await set({ Run: false, Msg: "Complete ✅ Excel export karein" }); break; }
        const batch = ids.slice(at, at + (c.size || await val("Size") || 100));
        const res = await read(batch);
        if (res.stopped) break;
        if (res.blocked) { await set({ Run: false, Msg: "Site ne roka (captcha/access). Tab check karke Start/Resume dabayein." }); break; }
        if (!c.fill && batch.length > 1) for (let k = 0; k < batch.length; k++) {
          if (res.rows[k] || !await val("Run")) continue;
          const one = await read([batch[k]]);
          if (one.rows) res.rows[k] = one.rows[0];
        }
        if (!await val("Run")) break;
        if (res.rows.every(r => !r)) {
          if (++fails >= 5) { fails = 0; await set({ Run: false, Msg: "Page padh nahi paya. Ye batch save hai, Resume dabayein." }); break; }
          await set({ Msg: `Load nahi hua, 60 sec me isi batch ko phir try karenge (${fails}/5)` }); await sleep(60000); continue;
        }
        fails = 0;
        const rows = res.rows.map((r, k) => c.row(r || { id: batch[k], status: "NOT READ", remark: "", date: "", details: "" }));
        await set({ Rows: [...(await val("Rows") || []), ...rows], At: at + batch.length, Msg: "Running" });
        await sleep(3000 + Math.random() * 3000);
      }
    } catch (e) { await set({ Run: false, Msg: "Error: " + e.message }); }
    finally { clearInterval(alive); busy = false; }
  }
  const alarm = p + "-keep";
  api.runtime.onMessage.addListener(m => { if (m && m.action === c.start) { api.alarms.create(alarm, { periodInMinutes: 1 }); loop(); } });
  api.alarms.onAlarm.addListener(a => { if (a.name === alarm) loop(); });
  api.runtime.onStartup.addListener(async () => { await set({ Tab: 0 }); loop(); });
}
engine({ p: "tw", start: "TW_START", fill: true, url: (ids, u) => u || "https://www.track123.com/", row: r => [r.id, r.status, r.remark, r.date, r.details] });
engine({ p: "dhl", start: "DHL_START", size: 10, row: r => ({ id: r.id, status: r.status, date: r.date, details: r.details }), url: (ids, site) => {
  const q = ids.map(encodeURIComponent).join(","), u = (site || "https://webtrack.dhlecs.com/home").trim();
  if (u.includes("{id}")) return u.replace("{id}", q);
  if (/dhlecs\.com|dhlglobalmail\.com/i.test(u)) return "https://webtrack.dhlecs.com/orders?trackingNumber=" + q;
  if (/dhl\.com/i.test(u)) return u.split("?")[0] + "?tracking-id=" + q;
  return u + q;
} });
})();
