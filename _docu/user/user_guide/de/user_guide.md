# Handbuch für Open WebUI

Willkommen bei __Open WebUI__, einer vielseitigen Plattform, die es Ihnen ermöglicht, das volle Potenzial von KI\-Modellen zu nutzen\. Dieses Handbuch bietet Ihnen eine strukturierte Übersicht über alle Kernfunktionen und Menüs, damit Sie Chats effizient startest und verwaltest, eigene Modelle erstellst und die Plattform an deine individuellen Bedürfnisse anpasst\.

## Inhaltsverzeichnis

- 1\. Die Chat\-Oberfläche: Alle Funktionen rund um die Interaktion im Chat\.
- 2\. Hauptnavigation: Verwalte deine Chats und Notizen\.
- 3\. Arbeitsbereich: Erstelle eigene Modelle, Wissensdatenbanken und Prompts\.
- 4\. Benutzereinstellungen: Passe dein Profil und die Oberfläche an\.

![Image 1](/_docu/user/user_guide/de/images/image1.png)

# Die Chat\-Oberfläche: Alle Funktionen im Überblick

Der Chatbereich ist das Herzstück der Anwendung\. Hier interagierst du direkt mit den KI\-Modellen\. Dieses Kapitel erklärt alle Elemente, von der Modellauswahl über die Eingabe bis hin zu den Verwaltungsoptionen\.

## Modellauswahl

In der oberen linken Ecke des Chat\-Fensters können Sie das gewünschte Modell für die Unterhaltung auswählen:

- __Externe Modelle:__ Greifen Sie auf bekannte Modelle wie __Gemini__ und __OpenAI \(GPT\)__ zu\.

__Hinweis__: Die verfügbaren externen Modelle können je nach Konfiguration Ihrer Installation abweichen und müssen vom Administrator freigeschaltet werden\.

- __Interne Tools:__ Nutzen Sie selbst erstellte KI\-Werkzeuge und spezialisierte Assistenten\. Wie Sie eigene Modelle erstellen, erfahren Sie im Abschnitt „Arbeitsbereich“\.

__Beispiele für interne Tools__: Fachspezifische Expertenmodelle oder Onboarding\-Assistenten

- __Verordnungen:__ Erhalten Sie spezialisierte Antworten auf rechtliche Fragen mit Expertenmodellen\.

__Verfügbarkeit__: Die angezeigten Modelle können je nach Ihrer Systemkonfiguration variieren\.

![Image 2](/_docu/user/user_guide/de/images/image2.png)

## Interaktion mit dem Chat

Das Textfeld „Wie kann ich Ihnen heute helfen?" ist die Eingabemaske für Ihre Fragen\. Sie können Ihre Eingabe auf verschiedene Weisen anpassen und erweitern:

- __Wissensdatenbanken \(\#\)__: Geben Sie das Rautenzeichen \# gefolgt von einem Stichwort ein, um auf spezifische Wissensdatenbanken \(z\. B\. aus deinem eigenen Wiki\) zuzugreifen\.
- __Modellauswahl \(@\)__: Mit dem At\-Zeichen @ können Sie verschiedene Modelle direkt im Chat auswählen\.
- __Prompts \(/\)__: Geben Sie ein Schrägstrich\-Zeichen / gefolgt von einem Stichwort ein, um Prompts \(aus deinem Arbeitsbereich → Prompts\) aufzurufen\.
- __Dateien hochladen__: Klicken Sie auf das __Plus\-Symbol \(\+\)__, um Dokumente, Bilder oder andere Dateien als Kontext hochzuladen\.
- __Code\-Interpreter__: Wählen Sie diese Funktion, um hochgeladenen Codes detailliert analysieren zu können und erklären zu lassen\.
- __Diktieren und Sprachmodus__: Aktivieren Sie das __Mikrofonsymbol__ ganz rechts, um deine Anfrage zu diktieren oder den Sprachmodus zu nutzen, sodass Sie nicht tippen müssen\.

![Image 3](/_docu/user/user_guide/de/images/image3.png)

## Chat\-Menü

Klicke auf die drei Punkte in der oberen rechten Ecke, um auf weitere Funktionen zuzugreifen\.

- __Steuerung:__ Öffnet das Steuerungsmenü für detaillierte Chat\-Anpassungen \(siehe nächster Abschnitt "Chat\-Steuerung"\) 
- __Übersicht:__ Rufen Sie eine Übersicht aller Nachrichten auf\. Klicken Sie auf eine Nachricht, um direkt dorthin zu springen\. Schließen Sie die Übersicht mit dem __X__ oben rechts\. 
- __Artefakte:__ Zeigt alle in diesem Chat erstellten Artefakte an \- eigenständige, interaktive Inhalte wie Code, Dokumente oder Visualisierungen, die die KI für Sie erstellt hat\.
- __Teilen:__ Erstellen Sie einen Link zum aktuellen Chat, den andere Nutzer einsehen können\. 

__Hinweis:__ Nachrichten, die Sie nach dem Erstellen des Links senden, werden nicht geteilt\.

- __Move:__ Verschieben Sie den Chat in einen anderen Ordner oder Bereich zur besseren Organisation\.
- __Archivieren:__ Archivieren Sie den Chat, um ihn aus der aktiven Chat\-Liste zu entfernen, ohne ihn zu löschen\. Archivierte Chats bleiben weiterhin zugänglich\. 
- __Exportieren:__ Speichern Sie den Chat in den Formaten __\.json, \.txt__ oder als __\.pdf\-Dokument__\.
- __Kopieren:__ Kopieren Sie den Chatverlauf in die Zwischenablage\. Eingaben sind mit \#\#\#USER und Antworten mit \#\#\#ASSISTANT gekennzeichnet\.
- __Tags hinzufügen:__ Fügen Sie Schlagwörter hinzu, um Ihren Chat besser zu organisieren\.

![Image 4](/_docu/user/user_guide/de/images/image4.png)

## Chat\-Steuerung

Das __Steuerungs\-Icon__ in der oberen rechten Ecke neben dem Chat öffnet ein Menü zur detaillierten Anpassung Ihres Chats\.

- __Werkzeuge \(Ventile\):__ Hier können Sie spezielle Funktionen aktivieren, die Ihr Modell für die Bearbeitung Ihrer Anfrage nutzen soll\. Es gibt zwei Arten von Ventilen:
	- __Funktions\-Ventile:__ Erweitern das Modell um spezielle Fähigkeiten \(z\.B\. Websuche, Taschenrechner, E\-Mail\-Versand\)
	- __Werkzeug\-Ventile:__ Steuern die grundlegenden Einstellungen und Parameter der verfügbaren Funktionen
- __System\-Prompt:__ Passen Sie die grundlegenden Anweisungen für das Modell an\. Der System\-Prompt wird bei jeder Ihrer Anfragen automatisch mitgesendet und definiert das Grundverhalten der KI\. Beispiele: 
	- "Antworte immer in einem professionellen Ton" 
	- "Erkläre komplexe Themen in einfacher Sprache" 
	- "Konzentriere dich auf praktische Lösungen"
- __Erweiterte Parameter:__ Diese Einstellungen richten sich an fortgeschrittene Nutzer und ermöglichen eine Feinabstimmung des KI\-Verhaltens\.

__Hinweis:__ Diese Parameter erfordern technisches Verständnis\. Bei unsachgemäßer Verwendung kann die Qualität der Antworten beeinträchtigt werden\. Weitere Informationen finden Sie in der [OpenWebUI\-Dokumentation](https://docs.openwebui.com/)\.

![Image 5](/_docu/user/user_guide/de/images/image5.png)

# Hauptnavigation

Unter dem Logo in der  finden Sie die wichtigsten Navigationspunkte, mit denen Sie Ihre Inhalte verwalten und Sie Ihre KI\-Funktionen anpassen können\.

## Chat\-Historie

- __Neuer Chat:__ Erstellen Sie einen neuen Chatverlauf\.
- __Suchen:__ Durchsuchen Sie Ihre Historie nach __Tags, Ordnern, Pinned, Shared__ oder __Archivierten Chats__\.
- __Chats:__ Hier werden alle Chats angezeigt\. Durch Klicken auf die drei Punkte neben einem Chat können Sie diesen __anheften, umbenennen, klonen, archivieren, teilen, exportieren, löschen__ oder __Tags__ hinzufügen\.

![Image 6](/_docu/user/user_guide/de/images/image6.png)

![Image 7](/_docu/user/user_guide/de/images/image7.png)

### Notizen

- __Notiz erstellen:__ Klicken Sie auf das __Plus\-Symbol \(\+\)__, um eine neue Notiz zu erstellen\.
- __Titel und Metadaten:__ Der Titel wird automatisch mit dem heutigen Datum erstellt, kann aber jederzeit geändert werden\. Sie können die Notiz als __privat__ oder __öffentlich__ markieren\.
- __KI\-Verbesserung:__ Lassen Sie die KI ihren Text grammatikalisch und stilistisch überarbeiten\.
- __Chat\-Funktion:__ Sie können einen Chat mit der Notiz beginnen, um Fragen basierend auf dem Dokument zu stellen\.
- __Audio:__ Notizen können nicht nur Text, sondern auch Audioaufnahmen enthalten, die Sie direkt aufzeichnen oder hochladen können\.

![Image 8](/_docu/user/user_guide/de/images/image8.png)

### Arbeitsbereich

Der Arbeitsbereich ist dein zentraler Ort, um Open WebUI zu erweitern und anzupassen\. Hier erstellen Sie eigene Modelle, verwalten Wissensdatenbanken und speichern wiederverwendbare Prompts\.

Eine detaillierte Erklärung aller Funktionen finden Sie im nächsten Kapitel\.

# Arbeitsbereich: KI\-Funktionen anpassen und erweitern

Hier können Sie die KI\-Anwendung an Ihre spezifischen Bedürfnisse anpassen\. Der Arbeitsbereich ist in die Hauptbereiche __Modelle__, __Wissen__, __Prompts__ und __Werkzeuge__ unterteilt \(je nach Freischaltung durch den Administrator\)\.

### Modelle: Eigene KI\-Tools erstellen

Hier können Sie neue, benutzerdefinierte Modelle erstellen, die auf Ihre spezifischen Anwendungsfälle zugeschnitten sind\.

__Neues Modell erstellen__

Klicken Sie auf das __Plus\-Symbol \(\+\)__ um ein neues Modell zu erstellen\.

__Modell\-Informationen__

- __Name:__ Der Anzeigename für Ihr Modell
- __Modell\-ID:__ Wird automatisch aus dem Namen generiert \(technische Bezeichnung\)
- __Basismodell:__ Wird automatisch aus dem Namen generiert \(technische Bezeichnung\)
- __Beschreibung:__ Kurze Erklärung, wofür das Modell gedacht ist
- __Tags:__ Schlagwörter zur besseren Organisation und Auffindbarkeit 
- Sichtbarkeit: 
	- __Privat:__ Nur Sie können das Modell verwenden 
	- __Öffentlich:__ Alle Nutzer der Installation können es verwenden  
	- __Gruppen:__ Nur bestimmte Benutzergruppen haben Zugriff
- __Modell\-Parameter:__ Passen Sie das Verhalten des Modells detailliert an:
	- __System\-Prompt:__ Grundlegende Anweisungen, die das Verhalten des Modells steuern 
	- __Erweiterte Parameter:__ Technische Einstellungen für fortgeschrittene Nutzer 
	- __Prompt\-Vorschläge:__ Vordefinierte Beispiel\-Anfragen für Benutzer
- Wissen: 
	- __Wissensdatenbank auswählen:__ Verbinden Sie vorhandene Wissensdatenbanken 
	- __Datei\(en\) hochladen:__ Laden Sie eigene Dokumente als Wissensquelle hoch
- __Werkzeuge:__ Spezielle Tools zur Funktionserweiterung \(z\.B\. Websuche, Datenverarbeitung, API\-Anbindungen\)
- __Filter__: Funktionen zur Datenfilterung und \-verarbeitung
- __Aktionen__: Automatisierte Aktionen und Workflows
- __Fähigkeiten__: Grundlegende KI\-Funktionen, die Sie aktivieren können:
	- __Bilderkennung:__ Analyse und Beschreibung von Bildern 
	- __Dateiupload:__ Verarbeitung hochgeladener Dateien 
	- __Websuche:__ Zugriff auf aktuelle Informationen aus dem Internet
	- __Bildgenerierung:__ Erstellung von Bildern basierend auf Beschreibungen
	- __Code\-Interpreter:__ Ausführung und Analyse von Programmcode
	- __Nutzungsinfos:__ Anzeige von Verwendungsstatistiken 
	- __Zitate:__ Quellenangaben bei Informationen

__Hinweis:__ Die verfügbaren Werkzeuge, Filter, Aktionen und Fähigkeiten können je nach Systemkonfiguration und Administrator\-Einstellungen erheblich variieren\. Einige Funktionen sind möglicherweise nicht in Ihrer Installation verfügbar\.

![Image 9](/_docu/user/user_guide/de/images/image9.png)

### Wissen: Wissensdatenbanken verwalten

Hier verwalten Sie die Wissensquellen, die Ihre Modelle zur Beantwortung von Fragen nutzen kann\.

__Neuen Wissensspeicher erstellen:__

Klicken Sie auf das __Plus\-Symbol \(\+\) um eine neue Wissensdatenbank zu erstellen\.__

Grundeinstellungen:

- __Woran arbeiten Sie:__ Name für Ihre Wissensdatenbank 
- __Was versuchen Sie zu erreichen:__ Kurze Erklärung des Inhalts und Zwecks 
- __Sichtbarkeit:__ Legen Sie fest, wer Zugriff auf den Wissensspeicher hat: 
	- __Privat:__ Nur Sie können die Wissensdatenbank verwenden 
	- __Öffentlich:__ Alle Nutzer der Installation können darauf zugreifen 
	- __Gruppen:__ Nur bestimmte Benutzergruppen haben Zugriff

__Hinweis:__ Wenn keine Gruppen verfügbar sind, können Sie eine Gruppe hinzufügen, um Zugriff zu gewähren\.

__Dokumente verwalten__

Nach der Erstellung der Wissensdatenbank können Sie Inhalte hinzufügen und verwalten:

__Inhalte hinzufügen__

Über das Plus\-Symbol \(\+\) rechts oben haben Sie folgende Optionen:

- __Dateien hochladen:__ Laden Sie Dokumente, PDFs oder andere Dateien direkt hoch
- __Upload\-Verzeichnis:__ Verwenden Sie ein vordefiniertes Upload\-Verzeichnis
- __Verzeichnis synchronisieren:__ Synchronisieren Sie Inhalte aus einem bestehenden Verzeichnis 
- __Textinhalt hinzufügen:__ Fügen Sie direkt Text ein, ohne eine Datei hochzuladen

__Verwaltungsfunktionen__

- __Sammlung durchsuchen:__ Nutzen Sie die Suchfunktion, um spezifische Dateien zu finden 
- __Verarbeitung:__ Die Dokumente werden automatisch analysiert und für die KI\-Nutzung aufbereitet 
- __Bearbeitung:__ Einzelne Dokumente können bearbeitet oder gelöscht werden

__Hinweis:__ "Ziehen Sie eine Datei zum Hochladen in das Drag&Drop\-Feld oder Wählen Sie eine Datei zum Anzeigen aus" \- Sie können Dateien auch per Drag & Drop hinzufügen\. Die Verarbeitung größerer Dokumente kann einige Zeit in Anspruch nehmen\.

![Image 10](/_docu/user/user_guide/de/images/image10.png)

### Prompts: Häufige Anweisungen speichern

Prompts sind wiederverwendbare Anweisungen, die Sie im Chat schnell aufrufen können\.

__Funktionen__

- __Neuen Prompt erstellen:__ Klicken Sie auf das __Plus\-Symbol \(\+\)__\.
- __Prompt\-Inhalt:__ Geben Sie den Text deiner Vorlage ein, z\. B\. "Schreibe eine kurze Zusammenfassung in 50 Wörtern, die \{\{Thema\}\} zusammenfasst\."
- __Variablen:__ Verwenden Sie Variablen wie \{\{Variable\}\}, die du später im Chat mit dem entsprechenden Inhalt füllst\.
- __Im Chat aufrufen:__ Geben Sie im Chat / gefolgt vom Namen des Prompts ein\.

![Image 12](/_docu/user/user_guide/de/images/image12.png)   wird zu:  

![Image 13](/_docu/user/user_guide/de/images/image13.png)

# Benutzereinstellungen

Klicken Sie auf Ihren Avatar, um Ihr Profil und die Einstellungen zu verwalten\.

- __Archivierte Chats:__ Greifen Sie auf archivierte Chats zu\.
- __Abmelden:__ Melden Sie sich von Ihren Konto ab\.
- __Aktive Benutzer:__ Zeigt die Anzahl der aktiven Benutzer an\.
- __Einstellungen:__ Konfigurieren Sie Ihr Konto und die WebUI:
	- __Allgemein:__ Sprache, System\-Prompt und Benachrichtigungen\.
	- __Oberfläche:__ Design, Schriftart und Chat\-Layout\.
	- __Verwalten:__ Verbindungen zu OpenAI\-kompatiblen Endpunkten\.
	- __Chats:__ Importieren, exportieren, archivieren oder löschen Sie Chats\.
	- __Konto:__ Verwalten Sie Name, Passwort und API\-Schlüssel\.

![Image 14](/_docu/user/user_guide/de/images/image14.png)

![Image 15](/_docu/user/user_guide/de/images/image15.png)

  

