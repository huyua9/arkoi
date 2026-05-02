# Contributing to Arkoi

Thanks for your interest. Arkoi started as a personal experiment around a real threat — SEO poisoning — and there's genuine room to grow it. This document covers how to contribute effectively.

---

## Before you start

Read the README, especially the **How it works** and **Known limitations** sections. Understanding the core philosophy matters here — Arkoi is not trying to be VirusTotal. It is specifically about detecting deceptive search result placement. Contributions that drift from that focus will be declined.

---

## Ways to contribute

### 1. Expand the vendor registry

The most accessible contribution. If you work in an industry or with software not yet covered, adding vendors to `query_parser.py` is straightforward.

Each entry looks like this:

```python
"vendorname": {
    "canonical": ["vendor.com"],          # official domains
    "trusted":   ["docs.vendor.com"],     # trusted subdomains / partners
},
```

And product aliases map product names to vendor keys:

```python
"productname": "vendorname",
```

Guidelines:
- Only add vendors where you can verify the canonical domain yourself
- Trusted domains should be officially operated by the vendor — not community sites or third-party mirrors
- If unsure whether a domain belongs in `canonical` vs `trusted`, use `trusted`
- Open a PR with the vendor name in the title: `vendor: add Bentley Systems`

### 2. Signal improvements

Signals live in `signals.py`. Each signal check is an isolated function that returns a typed enum value. Good contributions here:

- Improving the keyword stuffing density check to reduce false positives
- Better WHOIS reliability — the current implementation times out frequently on privacy-protected domains
- Additional threat intel sources beyond URLhaus (e.g. PhishTank, OpenPhish)
- Smarter rank anomaly detection — currently uses simple position thresholds

If you're changing signal logic, include before/after examples in your PR description showing the verdicts for real queries.

### 3. Engine and fetcher improvements

`fetcher.py` handles SearXNG queries. Useful work here:

- Testing which SearXNG engines reliably return results and which don't
- Improving result deduplication — currently deduplicates by bare domain, which collapses legitimate subdomains
- Handling SearXNG pagination for deeper result sets

### 4. Bug reports

Open an issue with:
- The exact query you ran
- The full terminal output
- Your SearXNG version and which engines you have enabled
- Python version

The most useful bug reports include a result that was incorrectly classified and why you think it's wrong.

---

## What we're not looking for right now

- A web UI or API wrapper — keeping this CLI-only is intentional for now
- Integration with commercial threat intel APIs that require keys — the tool should work with zero configuration beyond SearXNG
- Numeric scoring systems — the categorical verdict model is a deliberate design choice, not an oversight
- Replacing the SearXNG dependency with direct scraping — that's a legal and reliability problem

If you think one of these is wrong, open an issue to discuss before building anything.

---

## Development setup

```bash
git clone https://github.com/404saint/arkoi.git
cd arkoi
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

There are no automated tests yet — this is an open issue and a good first contribution. If you want to add a test suite, `query_parser.py` is the best starting point since it has no I/O dependencies.

---

## Pull request guidelines

- One logical change per PR
- If you're changing verdict logic, show example query outputs before and after
- Keep the module boundaries — don't mix signal logic into the verdict engine, don't put formatting into signals
- Match the existing code style — type hints, docstrings, section comments

---

## Open issues to pick up

Check the [Issues tab](https://github.com/404saint/arkoi/issues). Issues labelled `good first issue` are well-scoped and don't require deep knowledge of the codebase.

Current known areas that need work:

- WHOIS timeout still prints socket errors to stderr in some environments
- `UNKNOWN` age on many domains due to WHOIS privacy — needs a fallback heuristic
- Only 3/6 engines responding on some SearXNG configs — needs investigation
- YouTube and Reddit showing as SUSPICIOUS due to rank anomaly when ranked highly by Yandex
- No test suite

---

## Code of conduct

Be direct and technical. Disagreements about approach are fine — attack the idea, not the person. This is a small project and there's no patience for noise.