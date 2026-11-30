# Settings

## General
The **General** tab provides options to configure **Authentication** settings and general system **Features**. Authentication settings include enabling or disabling new user sign-ups, providing feedback for pending users, and setting the JWT expiration time. System features include enabling beta features, among other options.

---

## Connections
The Connection tab allows you to configure the **OpenAI API** connection or **Ollama** connection. It is recommended to use **LiteLLM**, which manages API keys for all supported LLMs. LiteLLM offers a unified interface, acts as a proxy manager to safeguard actual API keys, and provides virtual keys with budget and rate limit controls.

![Connection Tab](/_docu/user/admin_guide/screenshots/Connections.png)

<div style="border-left: 4px solid yellow; padding: 10px;">
<strong>💡 Recommendation:</strong> Use LiteLLM to manage Open AI API keys.
</div>

---

## Models
The **Models** tab displays a list of all LLMs available in the system, which can be enabled or disabled based on usage requirements. 

Each model can be customized to be either public (accessible to everyone) or private (restricted to specific users or groups). Additionally, administrators can configure *system prompts*, adjust *parameters*, integrate custom *knowledge bases*, add custom *tools*, and define custom *functions* to refine results. Features such as Web Search or Image Generation can also be enabled for individual models, expanding their capabilities.

![Models Tab](/_docu/user/admin_guide/screenshots/Models.png)


<div style="border-left: 4px solid yellow; padding: 10px;">
<strong>💡 Recommendation:</strong> For best practices, it is recommended to keep general models straightforward, while utilizing custom models to address specific use cases and optimize outcomes effectively.
</div>

---

## Tools
The Tools tab allows administrators to add extensions, such as MCPs, to enhance the capabilities of the LLM. For each tool, administrators can configure its visibility, authentication requirements, name, and description.

![Tools Tab](/_docu/user/admin_guide/screenshots/Tools.png)

---

## Documents

The **Documents** tab is where file processing is handled, allowing administrators to manage the extraction, embedding, and retrieval of content from a variety of sources. This feature is essential for turning unstructured data, such as PDFs, images containing text, handwritten documents, and more, into structured and meaningful information.

### Content Extraction

To extract information, a **Content Extraction Engine** can be selected from options like *Docling*, *Mistral*, or even a custom external engine. Administrators can also configure parameters such as **chunk size** and **overlap**:

- **Chunk Size**: Determines the size of text chunks. It should be small enough to enable efficient processing while being large enough to retain sufficient context.
- **Overlap**: Improves the continuity of context across chunks but increases processing effort.

![Documents Tab: Embedding and Retrieval](/_docu/user/admin_guide/screenshots/Documents.png)

For more details, refer to the [Document Extraction documentation](https://docs.openwebui.com/features/document-extraction/).

---

### Embedding

Embedding transforms processed content into vectorized representations for use in search and retrieval. The **Embedding Engine** and the **Embedding Model** can be configured in this tab. 

<div style="border-left: 4px solid yellow; padding: 10px;">
<strong>💡 Recommendation:</strong> To achieve the best results, it is advised to use <strong>LiteLLM</strong> for OpenAI rather than <strong>Ollama</strong>. Currently, the <a href="https://huggingface.co/Qwen/Qwen3-Embedding-0.6B">Qwen3 Embedding</a> model delivers superior performance.
</div>

---

### Retrieval-Augmented Generation (RAG)

Retrieval-Augmented Generation (RAG) enhances conversational capabilities by integrating retrieved information from various sources (e.g., local documents, remote files, web pages, and multimedia files like YouTube videos). This context is combined with a predefined RAG template before being prefixed to a user’s prompt, resulting in highly informed and contextually relevant responses.

Administrators can configure the following retrieval settings:

- **Re-Ranking Model**: Select a model to prioritize retrieved content.
- **Top K**: Set the maximum number of top documents retrieved.
- **Top K Reranker**: Adjust the reranking of retrieved documents.
- **Relevance Threshold**: Define a minimum relevance score for documents to appear as resources in the model’s answers.

<div style="border-left: 4px solid dodgerblue; padding: 10px;">
<strong>💬 Remark:</strong> The choice of Top K, Top K Reranker, and Relevance Threshold should align with the number of available documents and the system’s needs. For instance, if only 10 documents are available, using Top K = 5 and Top K Reranker = 3 provides limited value compared to when 100 documents are available. On the other hand, with 10,000 documents, relying heavily on the ranker introduces additional complexity, so these parameters should be carefully balanced.
</div>

Additionally, the **RAG Template** allows further customization of how user questions are processed and how model responses are structured, including the ability to highlight and name relevant sources.

To learn more, see the [RAG documentation](https://docs.openwebui.com/features/rag).


![Documents Tab: Retrieval and Files](/_docu/user/admin_guide/screenshots/Documents2.png)

---

### Files: Upload Restrictions

Administrators can also place limits on:

- **File Extensions**: Specify allowed file types.
- **File Sizes**: Enforce maximum file size limits.
- **File Counts**: Restrict the number of files that can be uploaded.

These controls ensure smooth operation and help prevent issues during the uploading process.

---

## Web Search

The option to crawl web sources for retrieving requested information can be enabled in the **Web Search** tab. Administrators can select a web search engine from a variety of options, including *Google PSE*, *Bing*, or *DuckDuckGo*. Detailed setup instructions are available in the [Open WebUI Web Search documentation](https://docs.openwebui.com/category/-web-search).

Additionally, administrators can customize the search logic by adding filters or preprocessing the results. For further flexibility, a self-hosted web search API can be connected by selecting the *External* option.

![Web Search Tab](/_docu/user/admin_guide/screenshots/Websearch.png)

The Web Loader Engine can be configured to use a simplified default scraping tool or a more advanced and dynamic option like *Playwright*. Additionally, administrators can specify the Language and Proxy URL for analyzing the content of YouTube videos.

---

## Code Execution

The **Code Execution** tab enables powerful tools for running Python scripts, analyzing data, and visualizing information directly within the platform. Open WebUI integrates [code execution](https://docs.openwebui.com/features/code-execution/) capabilities into the chat interface, allowing users to seamlessly transform ideas into actionable results.

![Code Execution](/_docu/user/admin_guide/screenshots/CodeExecution.png)

Users can execute Python scripts with libraries like *pandas* and *matplotlib* using *Pyodide* or *Jupyter*, render flowcharts and diagrams with MermaidJS syntax, and interact with rich outputs like HTML, SVG, and JavaScript visualizations—all without additional setup.

<div style="border-left: 4px solid green; padding: 10px;">
<strong>ℹ️ Information:</strong> Code execution in Open WebUI poses minimal risk as the frontend includes a self-contained <strong>WASM (WebAssembly) Python environment</strong>, which runs code securely within a sandbox. This sandbox ensures that users' code cannot escape without utilizing approved APIs, maintaining strict security controls. Additionally, every module adheres to the security policies of its embedding environment. For more details, refer to
<a href="https://webassembly.org/docs/security/" target="_blank">Security - WebAssembly</a> and
<a href="https://docs.openwebui.com/features/code-execution/python" target="_blank">Code Execution</a>.
</div>

---

## Interface
In the **Interface** tab, administrators can tailor the user experience by configuring how chat titles, chat tags, follow-up questions, web search queries, image prompts, and tool function calls are generated.

![Interface](/_docu/user/admin_guide/screenshots/Interface.png)

<div style="border-left: 4px solid yellow; padding: 10px;">
<strong>💡 Recommendation:</strong> Refer to the <a href="/_docu/user/self_help_models/prompts/">Prompts directory</a> for examples of system prompts.
</div>

To enhance user guidance before prompting, administrators can enable **Default Prompt Suggestions**. These suggestions can be defined with a title, subtitle, and the actual prompt, and they can be easily imported or exported as JSON files for portability.

---

## Audio

The **Audio** tab manages both [Text-to-Speech](https://docs.openwebui.com/category/%EF%B8%8F-text-to-speech) and [Speech-to-Text](https://docs.openwebui.com/category/-speech-to-text) functionalities. For Speech-to-Text, available engines include the *Whisper* and *OpenAI*. For Text-to-Speech, options include the *Transformers* or *OpenAI*. Each method requires selecting a specific model to suit your needs.

![Audio](/_docu/user/admin_guide/screenshots/Audio.png)

---

## Images

In the **Images** tab, you can select an Image Generation Engine, such as *AUTOMATIC1111*, *ComfyUI*, or *OpenAI DALL·E*. Detailed setup instructions for these engines are available in the [Open WebUI documentation](https://docs.openwebui.com/tutorials/images). Upload or define a `workflow.json` file to customize and optimize the performance of image generation.


![Images](/_docu/user/admin_guide/screenshots/Images.png)

## Pipelines

Pipelines are optional but can significantly enhance functionality by adding custom logic, integrating Python libraries (e.g., AI agents or home automation APIs), and providing seamless compatibility with clients supporting OpenAI API specs.
For more information, refer to the [Pipelines documentation](https://docs.openwebui.com/pipelines/).

<div style="border-left: 4px solid yellow; padding: 10px;">
<strong>💡 Recommendation:</strong> Prefer Functions over Pipelines.
</div>

---

## Databases

To migrate data to another server, create a backup, or export your configuration as a JSON file, use the **Database** tab. While configuration import is supported within the UI, a detailed tutorial on importing the database, chats, and users can be found [here](https://docs.openwebui.com/tutorials/database).

### Backups

<div style="border-left: 4px solid red; padding: 10px;">
<strong>⚠️ Warning:</strong> Make sure you will not lose data by considering a backup plan
</div>

The official [Open Web UI documentation](https://docs.openwebui.com/tutorials/maintenance/backups/) strongly recommends implementing a backup plan to safeguard your data and configurations against potential loss.
