# Self-help Models

Admins can manually set up Self-help Models for both **Admins** and **Users**. This guide explains how to set up the **Hugo User Assistant**, though the steps are generally applicable to the **Hugo Admin Assistant** as well.

## 1. Set up the Knowledge Base for the Hugo User Assistant

To begin, create a Knowledge Base titled "**Hugo User Guide**." Follow these steps:

1. Navigate to the **Workspace** tab in the Hugo UI
2. Navigate to the **Knowledge** tab in the **Workspace** area.
3. Click the **"+" icon** to add a new Knowledge Base.
4. Enter the following details:
   - **Name**: "`Hugo User Guide`"
   - **Description**:  
     _"Provide a comprehensive knowledge base for users of Hugo, equipping them with the necessary information on how to interact with the system, utilize its features effectively, and navigate the user-facing interfaces."_
5. Configure access rights:
   - Set it as **public** or assign specific user groups access.
6. Click **"Create Knowledge"** to save.

Next, add content to the Knowledge Base:

- Click the **"+" icon** within the Knowledge Base.
- Upload the files from the [User Guide directory](/_docu/user/user_guide/).

---

## 2. Set up the Model for the Hugo User Assistant

Follow the steps below to configure the **Hugo User Assistant** model. General instructions for adding models can be found in the user guide.

1. **Define the Model**:
   - **Name**: "`Hugo User Assistant`" (or a name of your choice).
   - **Base Model**: Select a model, e.g., `gpt-4.1`.
   - **Description**:  
     _"This LLM model is specifically designed to assist users in interacting with the Hugo system.  
     It offers actionable guidance, simplifies feature exploration, and enhances understanding of the user interfaces to ensure an intuitive and efficient experience. By providing clear explanations and step-by-step support, the model empowers users to make the most of Hugo’s functionality with confidence."_
2. **Customize the Model**:
   - Add a [custom system prompt](/_docu/user/self_help_models/prompts/hugo_user_assistant_prompt.txt).
   - Include **Prompt Suggestions** to guide user interactions, such as:
     1. _Give a quick introduction to Hugo's features and purpose._
     2. _How can I create a Knowledge Base?_
     3. _How can I create a new Model?_
3. **Link Knowledge Base**:
   - Choose the **"Hugo User Guide"** as the Knowledge Base for this model.
4. **Finalize the Setup**:
   - Leave any remaining settings as default.
   - Click **"Save & Create"** to complete the model configuration.

---

## 3. Hugo Admin Assistant

The **Hugo Admin Assistant** setup follows a similar process to the Hugo User Assistant. Below, you'll find the details specific to the Admin configuration:

### Knowledge Base Settings
- **Name**: "`Hugo Admin Guide`"
- **Description**:  
  _"Provide a knowledge base for administrators of Hugo with the necessary information on how to configure the system and interact with the admin user interfaces."_
- **Content**: Add files from [Admin Guide directory](/_docu/user/admin_guide/).

### Model Settings
- **Description**:  
  _"This LLM model is specifically designed to assist administrators in managing and configuring the Hugo system.  
  It provides actionable guidance, simplifies complex tasks, and streamlines interactions with the system to ensure efficient administration and optimal configuration."_
- **Visibility**: Limit visibility to the **Admin user group**.
- **System Prompt**: Configure the model using the [Hugo Admin Assistant Prompt](/_docu/user/self_help_models/prompts/hugo_admin_assistant_prompt.txt).
- **Prompt Suggestions**: Examples include:
  1. _How do I access and navigate the Admin Panel in Hugo?_
  2. _What steps should I follow to configure user roles and group permissions?_
  3. _How can I enable and customize AI language models for specific tasks in Hugo?_
- **Knowledge Base**: Link to the **"Hugo Admin Guide"**.

---

By following these steps, you can successfully create and configure both **Hugo User Assistants** and **Hugo Admin Assistants** to provide actionable support and enhance user experience within the Hugo system.