# Open WebUI Web Search & GDPR Compliance

## 1. Web Search Integration

Open WebUI supports **Web Search** as part of its RAG (Retrieval-Augmented Generation) features. You can:

- Query the web via search providers (e.g., Bing, SearXNG, DuckDuckGo)
- Integrate results into chat context using the `#` command or RAG pipelines
- Choose between local (self-hosted) and remote (cloud) search options

---

## 2. GDPR Implications

- **Cloud search APIs** (e.g., Bing/Azure): Queries may leave the EU and be processed globally, increasing GDPR risk.
- **Self-hosted search engines** (e.g., SearXNG): Data stays within your network, minimizing third-party exposure.
- **Local hosting**: All chat and search data remains under your control.

---

## 3. Recommended: SearXNG for Compliance

For a GDPR-compliant setup, use a self-hosted SearXNG instance. See the SearXNG section in [Alternatives to Built-In Web Search Engines](web-search-alternatives.md#2-use-self-hosted-searxng-for-privacy--compliance) for setup and best practices.

---

## 4. Additional Compliance Tips

- Enable at-rest encryption for chat/search data
- Set clear retention and deletion policies
- Add privacy policy links and consent banners in the UI
- Restrict admin access and consider end-to-end encryption (E2EE)
- Maintain documentation (DPIA, DPA, access logs)

---

## 5. Summary

- Prefer self-hosted SearXNG for GDPR compliance (see [alternatives doc](web-search-alternatives.md))
- Store all data in the EU, encrypt, and control access
- Be transparent with users and document your data flows