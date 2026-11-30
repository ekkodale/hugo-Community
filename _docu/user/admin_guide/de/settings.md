# Einstellungen
## Allgemein
Der **Allgemein**-Tab bietet Optionen zur Konfiguration von **Authentifizierungseinstellungen** und allgemeinen Systemeigenschaften. Zu den Authentifizierungseinstellungen gehören das Aktivieren oder Deaktivieren neuer Registrierungen, das Bereitstellen von Rückmeldungen für ausstehende Benutzer sowie das Festlegen der JWT-Ablaufzeit. Zu den Systemeigenschaften gehört unter anderem das Aktivieren von Beta-Funktionen.

---

## Verbindungen
Im Reiter **Verbindungen** können Sie die **OpenAI API**-Verbindung oder die **Ollama**-Verbindung konfigurieren. Es wird empfohlen, **LiteLLM** zu verwenden, da es API-Schlüssel für alle unterstützten LLMs verwaltet. LiteLLM bietet eine einheitliche Schnittstelle, fungiert als Proxy-Manager zum Schutz der tatsächlichen API-Schlüssel und stellt virtuelle Schlüssel mit Budget- und Ratenbegrenzung bereit.

![Verbindungen-Tab](/_docu/user/admin_guide/de/screenshots/Connections.png)

<div style="border-left: 4px solid yellow; padding: 10px;">
<strong>💡 Empfehlung:</strong> Verwenden Sie LiteLLM, um OpenAI-API-Schlüssel zu verwalten.
</div>

---

## Modelle
Der **Modelle**-Tab zeigt eine Liste aller im System verfügbaren LLMs an, die je nach Nutzungsanforderungen aktiviert oder deaktiviert werden können.

Jedes Modell kann entweder als öffentlich (für alle zugänglich) oder privat (geschützt und nur für bestimmte Benutzer oder Gruppen sichtbar) konfiguriert werden. Darüber hinaus können Administratoren *Systemprompts* anpassen, *Parameter* festlegen, benutzerdefinierte *Wissensdatenbanken* integrieren, benutzerdefinierte *Tools* hinzufügen und benutzerdefinierte *Funktionen* definieren, um die Ergebnisse zu optimieren. Funktionen wie **Websuche** oder **Bilderzeugung** können ebenfalls für jedes Modell aktiviert werden, um dessen Fähigkeiten zu erweitern.

![Modelle-Tab](/_docu/user/admin_guide/de/screenshots/Models.png)

<div style="border-left: 4px solid yellow; padding: 10px;">
<strong>💡 Empfehlung:</strong> Es wird empfohlen, allgemeine Modelle schlicht zu halten und benutzerdefinierte Modelle gezielt einzusetzen, um spezifische Anwendungsfälle abzudecken und Ergebnisse effizient zu optimieren.
</div>

---

## Werkzeuge
Im **Werkzeuge**-Tab können Administratoren Erweiterungen wie MCPs hinzufügen, um die Fähigkeiten des LLMs zu erweitern. Für jedes Tool können Sichtbarkeit, Authentifizierungsanforderungen, Name und Beschreibung konfiguriert werden.

![Werkzeuge-Tab](/_docu/user/admin_guide/de/screenshots/Tools.png)

---

## Dokumente
Im **Dokumente**-Tab erfolgt die Verarbeitung von Dateien. Administratoren können hier die Extraktion, Einbettung und den Abruf von Inhalten aus einer Vielzahl von Quellen verwalten. Diese Funktion ist unerlässlich, um unstrukturierte Daten, wie PDFs, Bilder mit Text, handgeschriebene Dokumente und mehr, in strukturierte und aussagekräftige Informationen umzuwandeln.

### Inhaltsextraktion
Für die Extraktion von Informationen kann eine **Content Extraction Engine** aus folgenden Optionen gewählt werden: *Docling*, *Mistral* oder auch eine benutzerdefinierte externe Engine. Administratoren können außerdem Parameter wie **Chunk-Größe** und **Überlappung** konfigurieren:

- **Chunk-Größe**: Bestimmt die Größe der Textabschnitte. Diese sollte klein genug sein, um eine effiziente Verarbeitung zu ermöglichen, aber groß genug, um einen ausreichenden Kontext zu gewährleisten.
- **Überlappung**: Verbessert die Kontinuität des Kontexts über die Abschnitte hinweg, erhöht jedoch den Verarbeitungsaufwand.

![Dokumente-Tab: Einbettung und Abruf](/_docu/user/admin_guide/de/screenshots/Documents.png)

Weitere Informationen finden Sie in der [Dokumentation zur Dokumentenextraktion](https://docs.openwebui.com/features/document-extraction/).

---

### Einbettung
Die Einbettung wandelt verarbeitete Inhalte in vektorisierte Darstellungen um, die für die Suche und den Abruf verwendet werden können. Die **Embedding Engine** und das **Embedding Model** können in diesem Tab konfiguriert werden.

<div style="border-left: 4px solid yellow; padding: 10px;">
<strong>💡 Empfehlung:</strong> Für optimale Ergebnisse wird empfohlen, <strong>LiteLLM</strong> für OpenAI anstelle von <strong>Ollama</strong> zu verwenden. Derzeit liefert das <a href="https://huggingface.co/Qwen/Qwen3-Embedding-0.6B">Qwen3 Embedding</a>-Modell die beste Leistung.
</div>

---

### Retrieval-Augmented Generation (RAG)
Retrieval-Augmented Generation (RAG) verbessert die Gesprächsfähigkeiten, indem es relevante Informationen aus verschiedenen Quellen integriert (z. B. lokale Dokumente, entfernte Dateien, Webseiten und Multimedia-Inhalte wie YouTube-Videos). Diese abgerufenen Informationen werden mit einer vordefinierten RAG-Vorlage kombiniert und dem Benutzerprompt vorangestellt, um fundierte und kontextrelevante Antworten zu liefern.

Administratoren können die folgenden Abrufeinstellungen konfigurieren:

- **Re-Ranking Model**: Wählen Sie ein Modell, um abgerufene Inhalte zu priorisieren.
- **Top K**: Legen Sie die maximale Anzahl der abgerufenen Top-Dokumente fest.
- **Top K Reranker**: Passen Sie die erneute Rangfolge der abgerufenen Dokumente an.
- **Relevanzschwelle**: Definieren Sie einen Mindest-Relevanz-Score, damit Dokumente als Ressourcen in den Modellantworten erscheinen.

<div style="border-left: 4px solid dodgerblue; padding: 10px;">
<strong>💬 Hinweis:</strong> Die Wahl von Top K, Top K Reranker und Relevanzschwelle sollte mit der Anzahl der verfügbaren Dokumente und den Anforderungen des Systems abgestimmt werden. Wenn z. B. nur 10 Dokumente verfügbar sind, bietet die Verwendung von Top K = 5 und Top K Reranker = 3 weniger Mehrwert im Vergleich zur Verarbeitung von 100 Dokumenten. Auf der anderen Seite führt bei 10.000 Dokumenten ein starkes Vertrauen auf den Ranker zu zusätzlicher Komplexität. Diese Parameter sollten daher sorgfältig ausgewogen werden.
</div>

Zusätzlich erlaubt die **RAG-Vorlage** individuelle Anpassungen, z. B. wie Benutzerfragen verarbeitet und wie Modellantworten strukturiert werden, einschließlich der Möglichkeit, relevante Quellen hervorzuheben und zu benennen. Weitere Informationen finden Sie in der [RAG-Dokumentation](https://docs.openwebui.com/features/rag).

![Dokumente-Tab: Retrieval und Dateien](/_docu/user/admin_guide/de/screenshots/Documents2.png)

---

### Dateien: Hochladebeschränkungen
Administratoren können außerdem folgende Begrenzungen festlegen:

- **Dateiendungen**: Spezifizieren Sie erlaubte Dateiformate.
- **Uploadgröße**: Legen Sie maximale Dateigrößen fest.
- **Anzahl der Uploads**: Begrenzen Sie die Anzahl hochladbarer Dateien.

Diese Einstellungen gewährleisten einen reibungslosen Betrieb und helfen, potenzielle Probleme beim Hochladen zu vermeiden.

---

## Websuche
Die Option, Webquellen zu durchsuchen, um die angeforderte Information abzurufen, kann im **Websuche**-Tab aktiviert werden. Administratoren können eine Suchmaschine aus einer Vielzahl von Optionen auswählen, darunter *Google PSE*, *Bing* oder *DuckDuckGo*. Detaillierte Anweisungen zur Einrichtung finden Sie in der [Dokumentation zur Websuche in Open WebUI](https://docs.openwebui.com/category/-web-search).

Darüber hinaus können Administratoren die Suchlogik anpassen, indem sie Filter hinzufügen oder die Ergebnisse vorverarbeiten. Für zusätzliche Flexibilität kann eine selbst gehostete Websuche-API angeschlossen werden, indem die Option *Externe* ausgewählt wird.

![Websuche-Tab](/_docu/user/admin_guide/de/screenshots/Websearch.png)

Die Web Loader Engine kann so konfiguriert werden, dass entweder ein vereinfachtes Tool für Standard-Scraping oder eine fortschrittlichere und dynamische Option wie *Playwright* verwendet wird. Administratoren können außerdem die Sprache und die Proxy-URL angeben, um den Inhalt von YouTube-Videos zu analysieren.

---

## Code-Ausführung
Der **Code-Ausführung**-Tab bietet leistungsstarke Tools zum Ausführen von Python-Skripten, Analysieren von Daten und Visualisieren von Informationen direkt in der Plattform. Open WebUI integriert [Code-Ausführungsfunktionen](https://docs.openwebui.com/features/code-execution/) in die Chat-Oberfläche, sodass Benutzer Ideen nahtlos in umsetzbare Ergebnisse umsetzen können.

![Code-Ausführung](/_docu/user/admin_guide/de/screenshots/CodeExecution.png)

Benutzer können Python-Skripte mit Bibliotheken wie *pandas* und *matplotlib* unter Verwendung von *Pyodide* oder *Jupyter* ausführen, Flussdiagramme und Diagramme mit MermaidJS-Syntax erstellen und interaktive Ausgaben wie HTML, SVG und JavaScript-Visualisierungen anzeigen – alles ohne zusätzlichen Aufwand.

<div style="border-left: 4px solid green; padding: 10px;">
<strong>ℹ️ Information:</strong> Die Code-Ausführung in Open WebUI birgt ein minimales Risiko, da das Frontend eine eigenständige <strong>WASM (WebAssembly)-Python-Umgebung</strong> enthält, die Code sicher in einer Sandbox ausführt. Diese Sandbox stellt sicher, dass der Benutzer-Code die Sandbox nicht verlassen kann, ohne genehmigte APIs zu verwenden und strenge Sicherheitskontrollen einzuhalten. Darüber hinaus unterliegen alle Module den Sicherheitsrichtlinien ihrer Einbettungsumgebung. Weitere Details finden Sie unter
<a href="https://webassembly.org/docs/security/" target="_blank">Sicherheit - WebAssembly</a> und
<a href="https://docs.openwebui.com/features/code-execution/python" target="_blank">Code-Ausführung</a>.
</div>

---

## Oberfläche
Im **Oberfläche**-Tab können Administratoren die Benutzererfahrung anpassen, indem sie konfigurieren, wie Chat-Titel, Schlagwörter, Folgefragen, Websuchanfragen, Bildaufforderungen und Funktionsaufrufe generiert werden.

![Oberfläche](/_docu/user/admin_guide/de/screenshots/Interface.png)

<div style="border-left: 4px solid yellow; padding: 10px;">
<strong>💡 Empfehlung:</strong> Im <a href="/_docu/user/self_help_models/prompts/">Prompts-Verzeichnis</a> finden Sie Beispiele für Systemaufforderungen.
</div>

Um Benutzer vor der Eingabe von Prompts besser zu leiten, können Administratoren **Standard-Prompt-Vorschläge** aktivieren. Diese Vorschläge können mit einem Titel, einem Untertitel und der eigentlichen Aufforderung definiert werden. Sie können außerdem einfach importiert oder als JSON-Dateien exportiert werden, um sie portabel zu machen.

---

## Audio
Der **Audio**-Tab verwaltet sowohl [Text-to-Speech](https://docs.openwebui.com/category/%EF%B8%8F-text-to-speech) als auch [Speech-to-Text](https://docs.openwebui.com/category/-speech-to-text)-Funktionen. Für Speech-to-Text sind die Engines *Whisper* und *OpenAI* verfügbar. Für Text-to-Speech stehen die Optionen *Transformers* und *OpenAI* zur Verfügung. Jede Methode erfordert die Auswahl eines spezifischen Modells, das Ihren Anforderungen entspricht.

![Audio](/_docu/user/admin_guide/de/screenshots/Audio.png)

---

## Bilder
Im **Bilder**-Tab können Sie eine Engine zur Bilderzeugung auswählen, wie z. B. *AUTOMATIC1111*, *ComfyUI* oder *OpenAI DALL·E*. Detaillierte Anweisungen zur Einrichtung dieser Engines finden Sie in der [Open WebUI-Dokumentation](https://docs.openwebui.com/tutorials/images). Laden Sie eine `workflow.json`-Datei hoch oder definieren Sie eine solche, um die Leistung der Bilderzeugung anzupassen und zu optimieren.

![Bilder](/_docu/user/admin_guide/de/screenshots/Images.png)

## Pipelines
Pipelines sind optional, können aber die Funktionalitäten erheblich erweitern, indem sie benutzerdefinierte Logiken hinzufügen, Python-Bibliotheken integrieren (z. B. für KI-Agenten oder Home-Automation-APIs) und eine nahtlose Kompatibilität mit Clients gewährleisten, die OpenAI API-Spezifikationen unterstützen.
Weitere Informationen finden Sie in der [Pipelines-Dokumentation](https://docs.openwebui.com/pipelines/).

<div style="border-left: 4px solid yellow; padding: 10px;">
<strong>💡 Empfehlung:</strong> Bevorzugen Sie Funktionen (Functions) gegenüber Pipelines.
</div>

---

## Datenbanken
Um Daten auf einen anderen Server zu migrieren, ein Backup zu erstellen oder Ihre Konfiguration als JSON-Datei zu exportieren, verwenden Sie den **Datenbank**-Tab. Während der Import von Konfigurationen innerhalb der Benutzeroberfläche unterstützt wird, finden Sie ein ausführliches Tutorial zum Importieren der Datenbank, Chats und Benutzer [hier](https://docs.openwebui.com/tutorials/database).

### Backups

<div style="border-left: 4px solid red; padding: 10px;">
<strong>⚠️ Warnung:</strong> Stellen Sie sicher, dass Sie keine Daten verlieren, indem Sie einen Backup-Plan in Betracht ziehen.
</div>

Die offizielle [Open WebUI-Dokumentation](https://docs.openwebui.com/tutorials/maintenance/backups/) empfiehlt dringend, einen Backup-Plan zu implementieren, um Ihre Daten und Konfigurationen vor potenziellen Verlusten zu schützen.