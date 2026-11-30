# Web Search Functionality in Open WebUI

## 1. What Is Web Search in Open WebUI?

Open WebUI’s web search feature allows users to query the internet directly from the chat interface. It integrates search results from various providers (e.g., Bing, SearXNG, DuckDuckGo) into chat responses, supporting Retrieval-Augmented Generation (RAG) workflows. This enables more informed and up-to-date answers by supplementing model knowledge with real-time web data.

## 2. How to Enable or Disable Web Search

-   **Access the Admin Panel:**  
    Go to **Admin Panel → Settings → Web Search**.
-   **Toggle Web Search:**  
    In the **General** section, use the switch to enable or disable the web search tool for all users.
-   **User Experience:**  
    When enabled, users can trigger web searches using the `#` command or through RAG pipelines. Results appear as links or embedded content in chat.

## 3. Changing Web Search Providers

Open WebUI supports multiple search providers:

-   **Built-in Providers:**  
    Choose from Bing, DuckDuckGo, or others.
-   **Self-Hosted SearXNG:**  
    For privacy and compliance, you can deploy your own SearXNG instance and configure Open WebUI to use it.
-   **External API:**  
    Select “external” as the provider and specify a custom search endpoint (must return results in the expected JSON format). See the official documentation for more details: [Open WebUI External Web Search API Specification](https://docs.openwebui.com/tutorials/web-search/external#api-specification).

**To change providers:**

1. In **Admin Panel → Settings → Web Search**, select your preferred provider from the dropdown.
2. For SearXNG or external APIs, enter the endpoint URL and any required API keys.
3. Save your changes.

## 4. GDPR Compliance and Risks

Web search functionality can impact GDPR compliance depending on your configuration:

| Provider Type                          | GDPR Risk Level | Notes                                                                     |
| -------------------------------------- | --------------- | ------------------------------------------------------------------------- |
| Self-Hosted SearXNG                    | Low             | Data stays within your network/EU, third-party exposure is still possible |
| Remote Search (Bing, DuckDuckGo, etc.) | High            | Queries may leave the EU; ensure region controls or DPA                   |
| External API (custom)                  | Varies          | Depends on your endpoint’s location and data handling                     |

**Key Considerations:**

-   **Cloud APIs (e.g., Bing/Azure):** User queries may be sent outside the EU, potentially exposing personal data.
-   **Self-Hosted SearXNG:** Minimizing third-party risk.
-   **Chat Data Storage:** Ensure at-rest encryption, retention policies, and admin access controls.
-   **Consent & Transparency:** Add privacy policy links and consent banners for users.
-   **Documentation:** Maintain a Data Protection Impact Assessment (DPIA) and document all data flows.

## 5. Best Practices for GDPR Compliance

-   Prefer self-hosted SearXNG or GDPR-friendly engines.
-   Store all data in the EU and enable encryption.
-   Limit admin access and consider end-to-end encryption.
-   Set up clear retention and deletion policies for chat/search data.
-   Provide users with transparent information and opt-in/opt-out options.
