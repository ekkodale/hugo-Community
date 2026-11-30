# Documentation

This folder holds the documentation of hugo Community. To install and start the stack, begin with the [project README](../README.md) and the [start guide](../_docker/README.md).

## User

Using and administering the chat interface.

- [User guide](user/user_guide/user_guide.md): the chat interface, the workspace and the user settings of Open WebUI.
- [Benutzerhandbuch](user/user_guide/de/user_guide.md): the user guide in German.
- [Admin guide](user/admin_guide/admin_guide.md): entry point for administrators with an overview of the Admin Panel.
- [Admin guide: users](user/admin_guide/users.md): users, groups, permissions and single sign-on.
- [Admin guide: settings](user/admin_guide/settings.md): every tab of the Admin Panel settings.
- [Admin-Handbuch](user/admin_guide/de/admin_guide.md): the admin guide in German.
- [Admin-Handbuch: Benutzer](user/admin_guide/de/users.md): users, groups and permissions in German.
- [Admin-Handbuch: Einstellungen](user/admin_guide/de/settings.md): the Admin Panel settings in German.

Connecting sources and features.

- [SharePoint integration setup](user/installation/sharepoint.md): app registration in Microsoft Entra ID and the variables for the SharePoint pipeline.
- [Web search](user/installation/web_search.md): enabling web search in Open WebUI and choosing a provider.
- [Follow-up questions](user/installation/follow_up_questions.md): configuring the suggested follow-up questions and their prompt.

Assistants that answer questions about hugo itself.

- [Self-help models](user/self_help_models/self_help_models.md): setting up the user assistant and the admin assistant with their knowledge bases.
- [Prompt of the user assistant](user/self_help_models/prompts/hugo_user_assistant_prompt.txt): system prompt for the user assistant.
- [Prompt of the admin assistant](user/self_help_models/prompts/hugo_admin_assistant_prompt.txt): system prompt for the admin assistant.

## Developer

Running and extending the components.

- [Apache Airflow](developer/data-ingestion/airflow.md): starting the data ingestion, the DAGs, their configuration and the Airflow UI.
- [SharePoint data retrieval](developer/data-ingestion/sharepoint-data-retrieval.md): Microsoft Graph calls, data models and tasks of the DAG `sharepoint_retrieval`.
- [BookStack data retrieval](developer/data-ingestion/bookstack-data-retrieval.md): API calls, stored attributes and tasks of the DAG `bookstack_retrieval`.
- [BookStack setup guide](developer/bookstack/setup-guide.md): configuring BookStack, sign-in through Keycloak and API tokens.
- [hugoMCP reference](developer/mcp/mcp.md): environment variables, authentication, client configuration and adding tools.
- [Langfuse instrumentation guide](developer/observability/instrumentation_guide.md): the three ways to send traces to Langfuse.

## Project

Concepts and background.

- [hugoMCP overview](project/mcp-integration.md): how hugoMCP fits into the stack, starting it and connecting Open WebUI.
- [LLMs, custom models and agents](project/custom-models-vs-agents.md): the differences between these terms in Open WebUI.
- [Web search and GDPR](project/gdpr_compliance.md): data protection aspects of web search in Open WebUI.
- [Web search alternatives](project/web-search-alternatives.md): external search APIs and self-hosted SearXNG.

## Licenses

- [License overview](licenses/license_overview.md): the third-party components of the stack with their licenses. The license texts are in the folders next to it.
