# LLMs, Custom Models, and Agents: Key Differences in Open WebUI

## LLMs (Large Language Models)

LLMs like GPT-4, Claude, or LLaMA are general-purpose AI models trained on vast datasets. They generate text based on prompts, are stateless, and do not remember previous interactions unless context is provided.

## Custom Models

In Open WebUI, you can create a custom model by providing system prompts or instructions to guide its behavior, but it remains reactive and single-turn—responding only to the current prompt.

- **Stateless**: No memory between turns unless managed externally.
- **Reactive**: Only acts when prompted.
- **No tool use**: Cannot call APIs or perform actions beyond text generation.

## Agents

Agents are systems built on top of LLMs or Custom Models that can autonomously perform tasks, make decisions, and interact with tools or APIs. They are designed for multi-step workflows and goal-oriented behavior.

- **Autonomous**: Decide next steps based on reasoning and memory.
- **Stateful**: Track progress, store context, and iterate toward goals.
- **Tool Use**: Can call APIs, databases, or other systems.
- **Multi-step**: Work through tasks until a goal is achieved.

## How Agents Work in Open WebUI

Open WebUI lets you build agents using Python-based Functions (Pipe, Filter, Action):
- **Pipe**: For agentic, multi-step logic (can implement loops, memory, and tool use) [see docs](https://docs.openwebui.com/features/plugin/functions/pipe)
- **Filter**: For transforming or filtering data [see docs](https://docs.openwebui.com/features/plugin/functions/filter)
- **Action**: For single, stateless operations [see docs](https://docs.openwebui.com/features/plugin/functions/action)

To create an agent, implement a loop and memory management in a Pipe function. Out of the box, Pipes are single-turn, but you can add autonomous, goal-seeking behavior as needed.

### Example: Agent Loop in a Pipe

```python
class GoalAgent(Pipe):
    def pipe(self, body: dict):
        memory = [] # Initialize memory to keep track of state
        while not self.check_goal(memory):  # Check if the goal is achieved
            prompt = self.build_prompt(memory)
            result = call_llm(prompt)
            memory.append(result)
            # Optionally call tools/APIs here
        return self.final_output(memory)
```

## Summary

- **LLMs**: General-purpose, stateless, text-only
- **Custom Models**: LLMs with specific instructions, still stateless and reactive
- **Agents**: Built on LLMs/Custom Models, add autonomy, memory, and tool use for multi-step tasks