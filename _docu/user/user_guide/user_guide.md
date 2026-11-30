# Manual Open WebUI

Welcome to __Open WebUI__, a versatile platform that allows you to harness the full potential of AI models\. This manual provides you with a structured overview of all core features and menus, helping you to efficiently start and manage chats, create your own models, and customize the platform to your individual needs\.

## Table of Contents

- 1\. The Chat Interface: All features related to chat interaction\.
- 2\. Main Navigation: Manage your chats and notes\.
- 3\. Workspace: Create your own models, knowledge bases, and prompts\.
- 4\. User Settings: Customize your profile and the interface\.

![Image 1](/_docu/user/user_guide/images/image1.png)

## The Chat Interface: A Functional Overview

The chat area is the central component of the application\. It serves as the primary interface for interacting with the AI models\. This chapter provides a detailed description of all user interface elements, from model selection and input methods to chat management options\.

### Model Selection \(Top\-Left\)

In the top\-left corner of the chat window, the desired model for the conversation can be selected:

- __External Models__: Provides access to third\-party models such as __Gemini__ and __OpenAI \(GPT\)__\.
- __Internal Tools__: Enables the use of user\-created AI tools, for example, the __Onboarding Assistant__ or the __Transcriber__\. The creation of these tools is detailed in the "Workspace" section\.
- __Regulations__: Provides specialized responses to legal inquiries using expert models like the __Hessian Building Code Expert__ and the __EU AI Act Expert__\.

![Image 2](/_docu/user/user_guide/images/image2.png)

### Interaction in the Chat Input Field

The text box labeled "How can I help you today?" serves as the input field for queries\. Input can be customized and enhanced through the following methods:

- __Knowledge Bases \(\#\)__: Enter the hash symbol \# followed by a keyword to access specific knowledge bases \(e\.g\., a corporate wiki\)\.
- __Model Selection \(@\)__: Use the at\-sign @ to select different models directly within the chat session\.
- __Prompts \(/\)__: Enter a forward slash / followed by a keyword to invoke pre\-defined prompts \(from Workspace → Prompts\)\.
- __File Upload__: Click the __plus icon \(\+\)__ to upload documents, images, or other files to be used as context\.
- __Code Interpreter__: This feature allows for the detailed analysis and explanation of uploaded source code\.
- __Dictation and Voice Mode__: Activate the __microphone icon__ on the far right to enable dictation or use voice mode for hands\-free input\.

![Image 3](/_docu/user/user_guide/images/image3.png)

### Chat Menu \(Top\-Right\)

Clicking the __three\-dot icon__ reveals additional chat management features:

- __Share__: Generates a shareable link to the current chat session for viewing by other users\. __Note__: Messages sent after the link has been generated will not be included in the shared view\.
- __Chat Overview__: Displays a summary of all messages\. Selecting a message navigates directly to its position in the chat\. The "Artifacts" button returns to the standard chat view\.
- __Export__: Exports the chat history into \.json, \.txt, or \.pdf file formats\.
- __Copy__: Copies the entire chat history to the clipboard\. User inputs are prefixed with \#\#\#USER and model responses with \#\#\#ASSISTANT\.
- __Add Tags__: Allows the addition of keywords to improve chat organization and searchability\.

![Image 4](/_docu/user/user_guide/images/image4.png)

### Chat Controls \(Top\-Right\)

The __controls icon__, located next to the chat, opens a menu for detailed configuration of the model's behavior:

- __Tools \(Valves\)__: Select specific tools for the model to utilize when processing a request\.
- __System Prompt__: Modify the model's base system prompt to influence its overall behavior and response style\.
- __Advanced Parameters__: This section contains advanced settings, such as response streaming, temperature, max\_tokens, and seed, for fine\-tuning the AI's response generation\.

![Image 5](/_docu/user/user_guide/images/image5.png)

## Main Navigation \(Left\)

Right below the logo in the sidebar, you find the primary navigation points for managing your content and customizing the AI functions\.

### Chat History

- __New Chat__: Creates a new chat session\.
- __Search__: Search your history by __tags, folders, pinned, shared__ or __archived__ chats\.
- __Chats__: This section displays all chats\. Clicking the three dots next to a chat provides options to __pin, rename, clone, archive, share, export, delete__ or add __tags__\.

![Image 6](/_docu/user/user_guide/images/image6.png)![Image 7](/_docu/user/user_guide/images/image7.png)

### Notes

- __Create Note__: Click the __plus icon \(\+\)__ to create a new note\.
- __Title and Metadata__: The title is automatically generated with the current date but can be changed at any time\. The note can be marked as __private__ or __public__\.
- __AI Enhancement__: Allows the AI to revise the text for grammatical and stylistic improvements\.
- __Chat Function__: A chat can be initiated with the note to ask questions based on the document's content\.
- __Audio__: Notes can contain both text and audio recordings, which can be recorded directly or uploaded\.

![Image 8](/_docu/user/user_guide/images/image8.png)

### Workspace

The Workspace is the central location for extending and customizing Open WebUI\. Here, you can create custom models, manage knowledge bases, and save reusable prompts\.

A detailed explanation of all features can be found in the next chapter\.

## Workspace: Customizing and Extending AI Functions

The Workspace is the central hub for adapting Open WebUI to specific requirements\. It is divided into three main sections: __Models__, __Knowledge__, and __Prompts__\.

### Models: Creating Custom AI Tools

This section allows for the creation of new, custom models tailored to specific use cases\.

- __Create New Model:__ Click the __plus icon \(\+\)__\.
- __Model Information:__ Specify the __Name \(which determines the ID\), Base Model, Description, Tags,__ and __Visibility__\.
- __Model Parameters:__ Customize the model's behavior in detail \(e\.g\., System Prompt, Advanced Parameters\)\.
- __Additional Functions:__ Add __Prompt Suggestions__, __Knowledge Bases__, __Tools__, and __Capabilities__ such as __Image Recognition__, __Web Search__, or __Code Interpreter__\.

![Image 9](/_docu/user/user_guide/images/image9.png)

### Knowledge: Managing Knowledge Bases

This section is for managing the knowledge sources that models can utilize to answer questions\.

- __Create New Knowledge Base:__ Click the __plus icon \(\+\)__\.
- __Details:__ Enter a __Title__ and a __Description__\.
- __Upload Documents:__ Upload documents, PDFs, or other files to serve as a learning source for the AI\.
- __Visibility:__ Set whether the knowledge base should be private or public\.

![Image 10](/_docu/user/user_guide/images/image10.png)

### Prompts: Saving Reusable Instructions

Prompts are reusable instructions that can be quickly accessed in the chat\.

- __Create New Prompt:__ Click the __plus icon \(\+\)__\.
- __Prompt Content:__ Enter the text for your template, e\.g\., "Write a brief summary of 50 words that summarizes \{\{Topic\}\}\."
- __Variables:__ Use variables such as __\{\{Variable\}\}__, which can be populated with corresponding content later in the chat\.
- __Invoking in Chat:__ In the chat, enter __/__ followed by the prompt's name\.

![Image 11](/_docu/user/user_guide/images/image11.png)

Wird zu: 

![Image 12](/_docu/user/user_guide/images/image12.png)

## User Settings

Click your avatar to manage your profile and settings\.

- __Archived Chats:__ Access archived chats\.
- __Log Out:__ Log out of your account\.
- __Active Users:__ Displays a list of active users\.
- __Settings:__ Configure your account and the WebUI:
	- __General:__ Language, System Prompt, and Notifications\.
	- __Interface:__ Theme, Font, and Chat Layout\.
	- __Connections:__ Connections to OpenAI\-compatible endpoints\.
	- __Chats:__ Import, export, archive, or delete chats\.
	- __Account:__ Manage name, password, API keys, and notification webhook\.

![Image 13](/_docu/user/user_guide/images/image13.png)


![Image 14](/_docu/user/user_guide/images/image14.png)

