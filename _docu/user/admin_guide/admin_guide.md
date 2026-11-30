# Admin Guide for Open WebUI

Welcome to the **Admin Guide** for **Open WebUI**, the ultimate resource for administrators to fully unlock and optimize the potential of **Open WebUI**, a platform that leverages advanced AI language models. This guide is tailored specifically for system administrators, providing you with the tools, instructions, and best practices needed to customize features, configure settings, and enhance output quality.

Whether you're setting up **Open WebUI** for the first time, fine-tuning its AI capabilities, or troubleshooting issues, this guide will serve as your go-to reference. By following the instructions provided here, administrators can effectively manage system operations, ensure seamless integration with existing workflows, and deliver superior results tailored to organizational objectives.

### **What You'll Learn in This Guide**
- How to access the **Admin Panel** of the **Open WebUI** system.
- How to manage **users** and **access rights**
- How to customize AI language **models** to address specific needs, add **tools** (MCPs like Sequential Thinking) and **features** (e.g. RAG, Web Search, Code Execution, TTS, Image Generation,...).
- **Best practices** for configuration and workflow design.

Designed to be clear and comprehensive, this guide ensures that administrators of all experience levels can wield **Open WebUI**'s powerful tools with confidence and precision.

---

## Table of Contents
1. [Configuring Open WebUI](#configuring-open-webui)
2. [Overview: The Admin Panel](#overview-the-admin-panel)
3. [Access Control](./users.md#access-control) (see: [Users](./users.md))
   1. [Users Overview](./users.md#users-overview)
   2. [Groups](./users.md#groups)
4. [Functions](/_docu/project/custom-models-vs-agents.md#how-agents-work-in-open-webui) (see: Pipe, Filter, and Actions)
5. [Settings](./settings.md)
   1. [General](./settings.md#general)
   2. [Connections](./settings.md#connections)
   3. [Models](./settings.md#models)
   4. [Tools](./settings.md#tools)
   5. [Documents](./settings.md#documents)
   6. [Web Search](./settings.md#web-search)
   7. [Code Execution](./settings.md#code-execution)
   8. [Interface](./settings.md#interface)
   9. [Audio](./settings.md#audio)
   10. [Images](./settings.md#images)
   11. [Pipelines](./settings.md#pipelines)
   12. [Databases](./settings.md#databases)
   13. [Backups](./settings.md#backups)

## Configuring Open WebUI

Open WebUI offers a wide range of environment variables to customize and configure various aspects of the application. The [Environment Variables Documentation](https://docs.openwebui.com/getting-started/env-configuration/) provides a comprehensive reference, including variable types, default values, and detailed descriptions. This page is regularly updated as new variables are introduced to expand configuration options.

In addition to defining environment variables in a configuration file, administrators can easily test or apply new configurations directly through the **Admin Panel** in Open WebUI. The Admin Guide is designed to help administrators effectively navigate and use the **Admin Panel**.

## Overview: The Admin Panel

![AdminPanel](/_docu/user/admin_guide/screenshots/AdminPanel.png)

Admins can access the Admin Panel by clicking on their name and choosing "Admin Panel".
