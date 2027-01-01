# Warehouse Ops & Book Data Extractor

A local Windows tool for book data extraction and courier tracking, with a web interface and browser extensions.

## Features
- Book data extraction (Amazon by ISBN, ASIN or link, plus publisher and book sites)
- Shipment tracking: Aramex, DPD, FedEx, UPS, USPS, DHL, Track123
- CSV export
- Pauses on CAPTCHA so you can solve it manually
- Chrome and Firefox extensions

## Requirements
- Windows with Python 3 added to PATH
- Edge, Chromium or Firefox

## Run
1. Double-click `START.bat` (the first run installs dependencies).
2. Open http://localhost:8000

## Project layout
| Path | Contents |
|---|---|
| `app/` | Server, extractors and web pages |
| `extension/` | Browser extensions |
| `tests/` | Tests (`python tests/run_tests.py`) |
| `00_AI_READ_FIRST.md` | Project rules and changelog |

## Notes
- The server listens on all network interfaces. Use it only on a trusted network, and set `ADMIN_TOKEN` to protect the admin endpoints.
- Websites change often, so some extractors may need updates.
- Follow the terms of use of the sites you access.
