# AI: SABSE PEHLE YE FILE PADHO
Current version: v89

## 0. Pakke niyam (har AI, har baar)
1. Poora project dobara analyse mat karo. Ye file padho, phir Section 6 se sirf zaroori function kholo.
2. User ki maang clear na ho to ek chhota sawaal pucho. Jawab Hindi/Hinglish me, chhota.
3. "list banao" = code mat badlo. "update/final" = code badlo. Sirf maanga hua badlo.
4. **Har code update ke saath isi file ko update karna ZAROORI hai** (user na kahe tab bhi):
   - `VERSION.txt` aur upar "Current version" badhao
   - Section 3-4 me rule badlo (purana rule hatao), Section 5 me pending, Section 6 me code map
   - Section 7 Changelog me ek line: `- vNN: kya badla (test hua / nahi)`
5. `python tests/run_tests.py` chalao (version bhool gaye to test FAIL hoga).
6. Live site par test nahi hua to saaf likho. Andaze se "ho gaya" mat bolo; screenshot / saved HTML / `app/debug/*.txt` maango. CAPTCHA bypass nahi.
7. Poora project ZIP wapas do, is file ke saath. ZIP me password, `.env`, `private/`, data files mat daalo.

## Kaam karne ka tareeka (senior web developer + DSA)
1. Pehle problem ki asli wajah dhoondho, andaze se fix mat karo.
2. Sahi data structure chuno (jaise repeat check ke liye set/dict) aur batao ki badi list par speed kaisi rahegi.
3. Chhota, saaf code; sirf zaroori badlav.
4. Edge cases dekho: khali input, page load fail, duplicate, CAPTCHA.
5. Test chala kar batao kya check hua aur kya nahi.

Blueprint har update par bina puche update karo; sirf ZIP ke andar rakho, alag file mat do.

## 1. Project kya hai
Local Windows tool: FastAPI server + Playwright browser (Edge/Chrome/Firefox) + HTML UI. Amazon se book data, ISBN India/US matching, courier tracking.
Chalana: `START.bat` -> `http://localhost:8000`. Network: `NETWORK_ON.bat` (admin, ek baar) -> `http://<PC-IPv4>:8000`. Browser aur CAPTCHA main PC par.

## 2. Folders
`app/` code (user data: link_runs.json, private/, .env yahin) | `docs/` | `tests/run_tests.py` (offline, nakli pages). `docs/BLUEPRINT.md`, `docs/README.md` purane hain: unki jagah yahi file maanein.

## 3. Business rules (latest; inhe na todein)
**Common:** Large Print nahi. Non-English edition search page par hi hatao. amazon.com delivery = United Kingdom. amazon.in se Sales Rank nahi (blank); rank sirf .com se. Jo field na mile wo blank. Tracking/ISBN Excel me text rahe (`="..."`).

**ISBN:** ISBN na mile to "Not Found". Box set ISBN: sirf box set ka data, andar ki books nahi.

**Title+Author:** pehle result se max 5 tak sahi title+author. Output sirf Hardcover / Paperback / Board book. Sahi match me sirf Kindle ho tabhi: milti-julti print book (author zaroori + title ya cover ~70%), na mile to Kindle data. Box set ho to andar ki books kholo.

**Top N:** sirf main search list; Kindle nahi; English data na ho to count nahi; page na padha jaye to failed list; har 30 books par browser restart.

**Link Working:** pages manual number / All (khali = All, Best Sellers/New Releases ko chhod kar); "Load more", "Show more", "Show more results", Next sab usi hisaab se. Page poora load ho tab aage. Sponsored/sidebar/also-bought nahi. 2-4 sec gap; pichhle 3 din me aayi books skip (checkbox; reset: app/seen_books.json delete), 3 koshish phir NOT READ. Date manual lagti hai (✔), highlight nahi. Early Access: banners bhi. Best Sellers/New Releases: 50 per page. Goodreads, Simon & Schuster India, Scholastic India: saara data usi site se.

**India/US ISBN** (sirf Book Extraction section me, Tracking me nahi): do tab (.in, .com). .in par ISBN search -> product page -> ISBN match -> title, author, binding -> .com par search (page 1 aur 2).
- .in Paperback -> US Paperback ya Hardcover; dono ho to behtar (chhota) .com sales rank. Baaki sab me same binding.
- .in Paperback ke against .in Hardcover nahi.
- Sasta = India ISBN, mehnga = US. .in price na ho to .com wala US maano (status me likho).
- .in se US ISBN lo to .com par khulna zaroori.
- US pub date 2021 se aaj tak; date na mile aur baaki sahi ho to de do.

**Export column kram:** Vendor Name (source), Working Date Effective, ISBN, Title, Currency, List Price, Author, Publisher, BINDING, LANGUAGE, PUB DATE, Weight, MRP, Sales Rank, phir baaki. User ka arrange save rahe.

## 4. Tracking
Har courier ka alag tab, apni ID paste karo, Run. Bulk multi-courier box user ne hatwaya hai: wapas na jodein. Har tab ka CSV + ek Final Excel (har courier ki sheet). Output hamesha input number ke saamne. Har 4-5 load par us site ka data clear.
- USPS (35 batch): data dikhte hi capture; 3s me load na ho to F5 (6 baar 3s, aakhri 2 baar 12s); chhooti ID aakhir me 2 round dobara; date/location sirf Delivered par. DHL (10). Track123 (100): ID, us ke upar Status; dusri taraf Date-Time, us ke upar Remark (sirf ye 4).
- Aramex: Latest Update ke niche remark, date, time; location = destination; status remark se.
- DPD: table ki upar wali row (date, time, location, remark); CAPTCHA par hold; postcode box me kuch nahi.
- Sales Rank Finder tab hata diya; uski jagah "ISBN Data" (Book Extraction wali isbn working).
- S&S: eBook ho to print binding; sirf eBook skip. Goodreads: price/publisher/weight/MRP/rank khali ho to Amazon.com se.
- FedEx (30 batch): Ship date, Shipper, Recipient, Status, Delivered date, Scheduled date, Service.
- UPS: user ka process 25 ek saath, phir har ID ke package history se latest date-time, status, remark (code 2 tab me 2-2 ID karta hai). Location/date/time = Last Location; remark = Latest Update; status logic na badlein.

## 5. Pending / kamzor jagah (yahin se shuru karein)
1. Scholastic India: data nahi aa raha. Zaroorat: ek product page ka saved HTML + URL.
2. Amazon par kabhi binding chhoot jati hai. Zaroorat: example ISBN/link.
3. Aramex, DPD, FedEx, UPS live test nahi (fail text `app/debug/` me).
4. Saari nayi Amazon/ISBN working live test baaki.
5. API routes ke tests nahi likhe.
6. Security: LAN par khula, CORS `*`, ADMIN_TOKEN optional.

## 6. Code map (file: functions)
- `app/carriers.py` (111 lines): detect, parse, read, table_rows, read_fedex
- `app/link_binding.py` (242 lines): is_foreign_text, foreign_hint_asins, page_language, print_kind, is_kindle_page, binding_links, expand_hidden_formats, click_to_find, save_debug, extract_link_book
- `app/link_sources.py` (39 lines): find_source
- `app/server.py` (936 lines): require_admin, load_link_runs, record_link_runs, resume_after_captcha, mark_link_source, link_sources, start_extraction, get_progress, admin_get_settings, admin_set_settings, admin_test_proxies, admin_jobs, admin_stop_job, admin_stop_all, admin_activity, admin_clear_activity
- `app/similar.py` (48 lines): _words, _hash, held_info, candidates
- `app/sites.py` (115 lines): links, collect, parse, run
- `app/tools.py` (405 lines): alive, blocked, wait_unblocked, _tab, clean_site, read_tracking, read_rank, _open, _book, _price, _words, _date_ok, _find, _rank, _in_book, read_isbn, run, start_all, export_all, ui, state, command
- `app/worker.py` (2854 lines): _twister_binding_map, discover_binding_candidates, reveal_binding_slider, organic_search_urls, http_extract_bindings, update_progress, strip_amount_from_binding, classify_binding_priority, extract_box_set_individual_book_urls, detect_binding_label, _binding_rank, _launch_browser_session_raw, _launch_with_recovery, launch_browser_session, ensure_us_location, dismiss_location_modal, has_human_captcha_challenge, wait_if_captcha_present, safe_goto_url, _norm_binding_word, binding_fallback, parse_product_page_dom, extract_all_visible_bindings_from_current_page, extract_book_urls_from_listing_html, fixed_page_links, load_full, best_links, run_fixed_link_source, should_relaunch_for_visibility, title_author_match, run_extraction_worker
- `app/index.html`: main UI (COLUMNS_CONFIG, fetchProgress, triggerBackendExtract, renderResultsTable)
- `app/tools.html`: Tracking, Sales Rank, India/US ISBN UI
- `app/ext/track.js`, `app/ext/usps_content.js`: Track123/DHL/USPS page readers

- Speed: Turbo default on; DHL/Track123/courier polling 0.5s; India/US search page 2 sirf zarurat par.

## 7. Changelog
- v89: Aramex, DPD, UPS extraction; CAPTCHA hold; Sales Rank tab ki jagah ISBN Data; S&S eBook; Goodreads fields (nakli text test; live nahi)
- v88: sirf Scholastic product page reader (ISBN:/Author:/Binding: labels, publisher na ho to source naam) (nakli page test)
- v87: extension/chrome, extension/firefox joda (Master v5 + theme.css, ui.js: rang, search, filtered/not-found copy); project UI me same rang (offline test; browser me extension load test nahi)
- v86: dusri bhasha (Spanish, German...) edition links khulte hi nahi; Link Working pehle sirf book ka format area dekhta hai (offline test)
- v85: tracking UI rangeen; Next Batch, Save Queue, Not Read copy, Reset All, status filter, Queue/Saved count (offline test). Browser extension nahi badli.
- v84: blueprint me "kaam karne ka tareeka" niyam joda; code nahi badla (offline test)
- v83: repeat-skip 7 se 3 din; ye file ZIP me sabse upar, har update me isey update karne ka niyam (offline test)
- v82: USPS chhod kar speed badlav (live test nahi)
- v81: USPS 3 sec me load na ho to F5 (live test nahi)
- v79: khali Pages = All; courier tabs alag; India/US sirf Book Extraction me
- v77-78: Aramex, DPD, FedEx (30 batch), UPS; Final Excel (live test nahi)
