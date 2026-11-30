# Follow Up Generation Feature

The Follow Up Generation feature automatically suggests 3-5 relevant follow-up questions after each conversation turn, helping users continue and deepen their discussions with the AI assistant.

## How It Works

Based on the current chat history, the system generates contextual questions that users might naturally want to ask next. These suggestions appear as clickable options in the chat interface, making it easier to explore topics further.

## Configuration

### Via Admin Panel (Recommended)

1. Navigate to **Admin Panel** → **Settings** → **Interface** → **Follow Up Generation**
2. Find the **Follow Up Generation Prompt** setting
3. Customize the prompt template as needed
4. Save your changes

### Via Environment Variables

```bash
# Enable/disable the feature
ENABLE_FOLLOW_UP_GENERATION=True

# Custom prompt template
FOLLOW_UP_GENERATION_PROMPT_TEMPLATE="Your custom prompt here..."
```

## Default Prompt Template

```
### Task:
Suggest 3-5 relevant follow-up questions or prompts that the user might naturally ask next in this conversation as a **user**, based on the chat history, to help continue or deepen the discussion.

### Guidelines:
- Write all follow-up questions from the user's point of view, directed to the assistant.
- Make questions concise, clear, and directly related to the discussed topic(s).
- Only suggest follow-ups that make sense given the chat content and do not repeat what was already covered.
- If the conversation is very short or not specific, suggest more general (but relevant) follow-ups the user might ask.
- Use the conversation's primary language; default to English if multilingual.
- Response must be a JSON array of strings, no extra text or formatting.

### Output:
JSON format: { "follow_ups": ["Question 1?", "Question 2?", "Question 3?"] }

### Chat History:
<chat_history>
{{MESSAGES:END:6}}
</chat_history>
```

## Writing Effective Prompts

### Key Elements

-   **Clear Task Definition**: Specify exactly what type of follow-up questions you want
-   **Perspective Guidelines**: Ensure questions are written from the user's viewpoint
-   **Context Awareness**: Make questions relevant to the ongoing conversation
-   **Format Requirements**: Define the expected output format (JSON in this case)

### Chat History Variable

The `{{MESSAGES:END:6}}` variable automatically includes the last 6 messages from the conversation. You can adjust this number:

-   `{{MESSAGES:END:3}}` - Last 3 messages (shorter context)
-   `{{MESSAGES:END:10}}` - Last 10 messages (longer context)
-   etc..

### Tips for Better Prompts

1. **Be Specific**: Define the tone and style of questions you want
2. **Set Boundaries**: Specify what topics to avoid or include
3. **Consider Context Length**: Balance between having enough context and keeping prompts efficient
4. **Test Different Approaches**: Experiment with different prompt structures to see what works best for your use case

## Example Customizations

### For Technical Documentation

```
Generate follow-up questions that help users explore implementation details, troubleshooting steps, or related technical concepts.
```

### For Creative Writing

```
Suggest questions that encourage creative exploration, character development, or plot advancement based on the current story discussion.
```

### For Learning/Education

```
Create follow-up questions that test understanding, explore related concepts, or suggest practical applications of the discussed topic.
```
