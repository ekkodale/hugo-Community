# Zugriffskontrolle

Die Zugriffskontrolle stellt sicher, dass nur autorisierte Benutzer die entsprechenden Berechtigungen haben, um auf Systemfunktionen zuzugreifen und diese zu verwalten. Administratoren können Benutzer verwalten, ihre Rollen konfigurieren und spezifische Zugriffsrechte über Benutzergruppen festlegen. Diese Kontrollen sorgen für eine sichere und gut strukturierte Umgebung, in der Berechtigungen den Verantwortlichkeiten jedes Benutzers entsprechen. Die Konfiguration der Zugriffskontrolle befindet sich im **Benutzer-Tab** im **Admin-Panel**.

---

## Benutzerübersicht
Der Bereich **Benutzerübersicht** dient als zentrale Anlaufstelle zur Verwaltung aller Benutzer im System. Administratoren können folgende Aufgaben ausführen:

- **Benutzer löschen:** Entfernen Sie Benutzer, die keinen Zugriff mehr auf das System benötigen, um den Zugang auf aktive Mitglieder zu beschränken.
- **Benutzeranmeldedaten bearbeiten:** Aktualisieren Sie Benutzerdaten wie E-Mail-Adressen oder Namen bei Bedarf.
- **Rollen zuweisen oder ändern:** Ändern Sie die Benutzerrollen, um ihre Zugriffsebene und Berechtigungen innerhalb des Systems anzupassen.

Diese optimierte Oberfläche ermöglicht es Ihnen, eine sichere und stets aktuelle Benutzerbasis effizient zu pflegen.

![Benutzerübersicht](/_docu/user/admin_guide/de/screenshots/UsersOverview.png)

Mögliche [Benutzerrollen](https://docs.openwebui.com/features/workspace/roles/) umfassen Administrator, regulärer Benutzer oder Ausstehend für unbestätigte Benutzer, die noch auf die Aktivierung warten.

---

## Gruppen
Benutzergruppen ermöglichen es Administratoren, rollenbasierte Zugriffskontrolle im großen Maßstab zu definieren und durchzusetzen. Durch die Zuordnung von Benutzern zu bestimmten Gruppen können Administratoren sicherstellen, dass Berechtigungen nur den richtigen Personen gemäß ihren Aufgaben oder der organisatorischen Struktur gewährt werden.
- **Anpassbare Berechtigungen:** Jede Gruppe kann mit spezifischen Berechtigungen konfiguriert werden, um den Zugriff auf bestimmte Systemfunktionen zu steuern.
- **Vereinfachte Verwaltung:** Die Zuweisung von Benutzern zu Gruppen vereinfacht das Berechtigungsmanagement für größere Teams oder Organisationen.

Berechtigungen im System bestimmen den Zugriff auf kritische Bereiche wie Arbeitsbereiche, Chats und Systemfunktionen. Dadurch wird sichergestellt, dass Benutzer nur mit den für sie relevanten Ressourcen interagieren. Details zu möglichen und Standardkonfigurationen finden Sie in der [offiziellen Dokumentation](https://docs.openwebui.com/features/workspace/permissions/).

![Benutzergruppen](/_docu/user/admin_guide/de/screenshots/UserGroups.png)

Benutzer, die keiner Gruppe zugeordnet sind, übernehmen die Standardberechtigungen, die im Gruppen-Übersichtsbereich konfiguriert werden können.

---

## Authentifizierung mit SSO
Das System unterstützt Single Sign-On (SSO), um eine nahtlose und sichere Benutzerauthentifizierung zu ermöglichen. Benutzer können für Open WebUI mit OAuth2 (z. B. Google, Microsoft oder OIDC) oder einem Trusted Header authentifiziert werden. Vollständige Details zur Einrichtung und Konfiguration der föderierten Authentifizierung finden Sie in der [Dokumentation zur Unterstützung der föderierten Authentifizierung](https://docs.openwebui.com/features/sso/).