"""Build an agent from nothing, in four steps.

1. The bare loop: a model, one tool and a while loop. There is no other magic.
2. Your own tools: a name, a description the model reads, and a function.
3. Failure handling: bad input and crashing tools become observations the model can react to.
4. The same thing with the library's Agent class, plus the step limit.

Run:  python examples/06_build_an_agent.py
"""

import re

from learning_hub.ai.agent import AGENT_SYSTEM, Agent, parse_reply
from learning_hub.ai.llm import get_llm
from learning_hub.ai.tools import Tool, calculate

llm = get_llm()
print(f"Model: {llm.provider}/{llm.model}\n")

# --- 1. The bare loop ---------------------------------------------------------------------------
# The prompt tells the model which tools exist and the reply format. We parse the reply, run the
# tool ourselves, paste the result back in, and ask again until the model gives a final answer.
print("1. The bare loop")
system = AGENT_SYSTEM.format(tools="- calculator: Evaluate an arithmetic expression.", names="calculator")
question = "What is 1200 * 3 / 8?"
scratchpad = ""
for turn in range(1, 5):
    reply = llm.chat(
        [{"role": "system", "content": system}, {"role": "user", "content": f"Question: {question}\n\n{scratchpad}"}],
        stop=["\nObservation:"],  # never let the model invent its own tool results
    )
    parsed = parse_reply(reply)
    if parsed["final_answer"] is not None:
        print(f"   turn {turn}: final answer -> {parsed['final_answer']}\n")
        break
    observation = calculate(parsed["action_input"])
    print(f"   turn {turn}: model asked for {parsed['action']}({parsed['action_input']}) -> {observation}")
    scratchpad += f"{reply.strip()}\nObservation: {observation}\n"


# --- 2. Your own tools --------------------------------------------------------------------------
# The description is the only thing the model knows about a tool, so say what it does, what the
# input looks like and what comes back. Return text: it goes straight back into the prompt.
ORDERS = {"A100": "shipped on 3 March, arriving 6 March", "A200": "payment failed, not shipped"}


def order_status(order_id: str) -> str:
    order_id = order_id.strip().upper()
    if not re.fullmatch(r"A\d{3}", order_id):  # validate: the model writes the input, so treat it as untrusted
        return "Invalid order id. Expected a letter A and three digits, for example A100."
    return ORDERS.get(order_id, f"No order {order_id}.")


def flaky_inventory(item: str) -> str:
    raise TimeoutError("inventory service did not answer in 2s")


tools = [
    Tool("order_status", "Look up an order. Input: the order id, for example A100. Returns its status.", order_status),
    Tool("inventory", "Stock level for an item. Input: the item name.", flaky_inventory),
    Tool("calculator", "Evaluate an arithmetic expression. Input: the expression only.", calculate),
]
print("2. Your own tools, called directly (test tools without a model first)")
for tool_input in ("a100", "12345", "A999"):
    print(f"   order_status({tool_input!r}) -> {order_status(tool_input)}")

# --- 3. Failure handling ------------------------------------------------------------------------
# Agent.run catches tool exceptions and unknown tool names and hands them to the model as
# observations. Here a scripted model makes the mistakes so you can see the recovery offline.
print("\n3. Failures become observations")


class Scripted:
    """Replays fixed replies, standing in for a model that makes mistakes."""

    provider, model = "scripted", "demo"

    def __init__(self, *replies):
        self.replies = list(replies)

    def chat(self, messages, **_):
        return self.replies.pop(0)


mistakes = Scripted(
    "Thought: check stock.\nAction: inventory\nAction Input: blue mug",
    "Thought: try the warehouse tool.\nAction: warehouse\nAction Input: blue mug",
    "I think it is probably in stock.",
    "Thought: I cannot confirm stock, so I will say so.\nFinal Answer: I could not check stock: the inventory "
    "service timed out. Please try again later.",
)
result = Agent(mistakes, tools, max_steps=6).run("Is the blue mug in stock?")
for step in result.steps:
    what = f"{step.action}({step.action_input})" if step.action else "no tool call"
    print(f"   step {step.number}: {what:<24} -> {step.observation or step.final_answer}")

# --- 4. The Agent class and the step limit ------------------------------------------------------
print("\n4. Agent class")
agent = Agent(llm, tools, max_steps=4)
print("   The system prompt it builds from your tools:")
for line in agent.system.splitlines()[2:6]:
    print(f"     {line}")
result = agent.run("What is 19 * 21?")
print(f"   {len(result.steps)} steps, stopped={result.stopped}: {result.answer}")
capped = Agent(llm, tools, max_steps=1).run("What is 19 * 21?")
print(f"   with max_steps=1 -> stopped={capped.stopped}")
print("\nNext: examples/07_agent_context.py shows how to give the agent what it needs to know.")
