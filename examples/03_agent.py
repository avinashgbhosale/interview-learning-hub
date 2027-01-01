"""Run the ReAct agent and print its trace, then the plan-and-execute variant.

Run:  python examples/03_agent.py

To learn how the loop is built, see 06_build_an_agent.py; for giving it context, 07_agent_context.py.
"""

from learning_hub.ai.agent import Agent, PlanAndExecute
from learning_hub.ai.llm import get_llm
from learning_hub.ai.rag import RagPipeline
from learning_hub.ai.tools import Tool, build_tools

llm = get_llm()
tools = build_tools(RagPipeline())

# A tool is just a name, a description and a function from string to string.
tools.append(Tool("word_count", "Count the words in a text. Input: the text.", lambda text: str(len(text.split()))))

question = "How much does the Team plan cost per member per month, and what is 49 * 12?"
result = Agent(llm, tools, max_steps=6).run(question)

print(f"Model: {result.model}\nQuestion: {question}\n")
for step in result.steps:
    print(f"Step {step.number}")
    print(f"  Thought: {step.thought}")
    if step.action:
        print(f"  Action: {step.action}({step.action_input})")
        print(f"  Observation: {step.observation[:160]}")
    if step.final_answer:
        print(f"  Final answer: {step.final_answer}")
print(f"\nStopped because: {result.stopped}\n")

# The step limit is the guardrail that stops a confused agent.
short = Agent(llm, tools, max_steps=1).run(question)
print(f"With max_steps=1 -> {short.stopped}: {short.answer}\n")

planned = PlanAndExecute(llm, tools).run("How often are databases backed up? Then compute 24 / 6")
print("Plan:")
for number, task in enumerate(planned["plan"], 1):
    print(f"  {number}. {task}")
print(f"Answer: {planned['answer']}")
