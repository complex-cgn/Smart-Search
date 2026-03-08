import lmstudio as lms
from pydantic import BaseModel, Field
import asyncio
from attr import define


@define
class Agent:
    name: str
    role: str
    goals: list[str]
    constraints: list[str]
    performance_evaluation: str
    resources: list[str]
    performance_evaluation_criteria: str

    def __str__(self):
        return f"Agent(name={self.name}, role={self.role}, goals={self.goals}, constraints={self.constraints}, performance_evaluation={self.performance_evaluation}, resources={self.resources}, performance_evaluation_criteria={self.performance_evaluation_criteria})"


class Thought(BaseModel):
    content: str = Field(..., description="The content of the thought.")
    reasoning: str = Field(..., description="The reasoning behind the thought.")


async def main():
    async with lms.AsyncClient() as client:
        model = await client.llm.model("qwen/qwen3.5-35b-a3b")
        response = await model.respond(
            "What is the meaning of life?", response_format=Thought
        )

        thought = Thought.model_validate_json(response)
        print("Thought Content:", thought.content)
        print("Thought Reasoning:", thought.reasoning)


asyncio.run(main())
