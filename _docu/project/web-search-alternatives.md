# Alternatives to Built-In Web Search Engines in Open WebUI

## 1. Use an External Web Search API

Open WebUI supports an *“external”* search engine option, which lets you define **any custom search endpoint**. This avoids relying on the built-in engines:

1. In **Admin Panel → Settings → Web Search**, enable Web Search.
2. Choose **“external”** as the search engine.
3. Set the **External Search URL** to your API (e.g., `http://localhost:8000/search`).
4. Provide an **API key** if required.
5. Save and use the function, using `+` before your turn to trigger the tool.

Your custom endpoint just needs to respond with JSON like:

```json
[
  {
    "link": "https://example.com",
    "title": "Example Title",
    "snippet": "A summary of the page..."
  },
  ...
]
```

---

## 2. Use Self-Hosted SearXNG for Privacy & Compliance

SearXNG is an open-source, self-hosted metasearch engine that aggregates results from multiple sources while protecting user privacy. Integrating SearXNG with Open WebUI offers:

- **GDPR compliance**: Data stays within your network/EU, avoiding third-party exposure
- **Customizable engines**: Limit results to GDPR-friendly sources (e.g., Qwant, Mojeek, Wikipedia)
- **No tracking or profiling**: SearXNG does not log or profile user queries
- **Full control**: Host behind a corporate firewall and configure access, retention, and encryption

**Setup Steps:**
1. Deploy SearXNG on an internal server (see [SearXNG docs](https://docs.searxng.org/))
2. In **Admin Panel → Settings → Web Search**, select SearXNG as the search engine
3. Set the SearXNG instance URL (e.g., `http://localhost:8080/search`)
4. Optionally restrict engines to GDPR-compliant sources in SearXNG config
5. Enforce HTTPS and access controls for added security

**Best Practices:**
- Store chat/search data in the EU
- Enable at-rest encryption and retention policies
- Add privacy consent banners and documentation links in the UI

---

## 3. Build Custom Pipelines for Full Control

For more flexibility, you can create **Open WebUI pipelines** or **LLM tools** that:

1. Accept the user query
2. Call any web search or internal service programmatically (e.g., via Python)
3. Scrape or process the result
4. Feed selected content back into the model response

---

## Summary: How Web Search Works Without the Built-In Engines

| Method                     | Description                                                |
| -------------------------- | ---------------------------------------------------------- |
| **External API**           | Use Admin settings → “external” → your own endpoint        |
| **Self-Hosted SearXNG**    | Deploy SearXNG internally for privacy and compliance       |
| **Custom Pipelines/Tools** | Full control: make HTTP calls, scrape, and format directly |