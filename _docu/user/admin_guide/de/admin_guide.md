# Admin-Handbuch für Open WebUI
Willkommen im **Admin-Handbuch** für **Open WebUI**, der ultimativen Ressource für Administratoren, um das volle Potenzial von **Open WebUI** auszuschöpfen und zu optimieren. Diese Anleitung ist speziell für Systemadministratoren konzipiert und bietet Ihnen die Werkzeuge, Anleitungen und bewährten Verfahren, die erforderlich sind, um Funktionen anzupassen, Einstellungen zu konfigurieren und die Ausgabequalität zu verbessern.
Egal, ob Sie **Open WebUI** zum ersten Mal einrichten, die KI-Fähigkeiten optimieren oder Probleme beheben möchten – dieses Handbuch dient als Ihr bevorzugtes Nachschlagewerk. Durch das Befolgen der hier enthaltenen Anweisungen können Administratoren Systemoperationen effektiv verwalten, sicherstellen, dass sich Open WebUI nahtlos in bestehende Arbeitsabläufe integriert, und überlegene Ergebnisse erzielen, die auf die Ziele ihrer Organisation abgestimmt sind.

### **Was Sie in diesem Handbuch lernen**

- Wie Sie auf das **Admin-Panel** des **Open WebUI**-Systems zugreifen.
- Wie Sie **Benutzer** und **Zugriffsrechte** verwalten.
- Wie Sie **KI-Sprachmodelle** an spezifische Anforderungen anpassen, **Tools** (MCPs wie Sequential Thinking) und **Funktionen** (z. B. RAG, Websuche, Code-Ausführung, TTS, Bilderzeugung, ...) hinzufügen.
- **Best Practices** für die Konfiguration und Workflow-Gestaltung.
Klar und umfassend gestaltet, stellt dieses Handbuch sicher, dass Administratoren aller Erfahrungsstufen die leistungsstarken Werkzeuge von **Open WebUI** sicher und präzise einsetzen können.

---

## Inhaltsverzeichnis
1. [Konfiguration von Open WebUI](#konfiguration-von-open-webui)
2. [Überblick: Das Admin-Panel](#überblick-das-admin-panel)
3. [Zugriffskontrolle](./users.md#zugriffskontrolle) (siehe: [Benutzer](./users.md))
   1. [Benutzerübersicht](./users.md#benutzerübersicht)
   2. [Gruppen](./users.md#gruppen)
4. [Funktionen](/_docu/project/custom-models-vs-agents.md#how-agents-work-in-open-webui) (siehe: Pipe, Filter und Actions)
5. [Einstellungen](./settings.md)
   1. [Allgemein](./settings.md#allgemein)
   2. [Verbindungen](./settings.md#verbindungen)
   3. [Modelle](./settings.md#modelle)
   4. [Werkzeuge](./settings.md#werkzeuge)
   5. [Dokumente](./settings.md#dokumente)
   6. [Websuche](./settings.md#websuche)
   7. [Code-Ausführung](./settings.md#code-ausführung)
   8. [Oberfläche](./settings.md#oberfläche)
   9. [Audio](./settings.md#audio)
   10. [Bilder](./settings.md#bilder)
   11. [Pipelines](./settings.md#pipelines)
   12. [Datenbanken](./settings.md#datenbanken)
   13. [Backups](./settings.md#backups)

## Konfiguration von Open WebUI
Open WebUI bietet eine Vielzahl von Umgebungsvariablen, mit denen verschiedene Aspekte der Anwendung angepasst und konfiguriert werden können. Die [Dokumentation zu den Umgebungsvariablen](https://docs.openwebui.com/getting-started/env-configuration/) dient als umfassende Referenz und enthält Informationen zu Variablentypen, Standardwerten und detaillierten Beschreibungen. Diese Seite wird regelmäßig aktualisiert, um neue Variablen und erweiterte Konfigurationsoptionen aufzunehmen.

Zusätzlich zur Definition von Umgebungsvariablen in einer Konfigurationsdatei können Administratoren neue Konfigurationen ganz einfach direkt über das **Admin-Panel** in Open WebUI testen oder anwenden. Das Admin-Handbuch ist darauf ausgelegt, Administratoren dabei zu helfen, sich effektiv im **Admin-Panel** zurechtzufinden und es zu nutzen.

## Überblick: Das Admin-Panel

![AdminPanel](/_docu/user/admin_guide/de/screenshots/AdminPanel.png)

Administratoren können auf das Admin-Panel zugreifen, indem sie auf ihren Namen klicken und "Admin Panel" auswählen.