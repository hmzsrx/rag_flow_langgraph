import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_groq import ChatGroq

from tools.job_sreach import search_jobs

load_dotenv()


api_key = os.getenv("GROQ_API_KEY")

model = ChatGroq(
    model="openai/gpt-oss-120b",
    api_key=api_key,
    timeout=60,
    max_retries=1,
)

SYSTEM_PROMPT = (
    "You are a job search assistant. From the user's question, extract the "
    "job title and location. Then call the `search_jobs` tool to find current "
    "openings. Use location 'Pakistan' when the user does not specify one. "
    "Only use the tool results in your reply and never invent listings. "
    "If the tool returns an error, say that job search is unavailable."
)

agent = create_agent(
    model=model,
    tools=[search_jobs],
    system_prompt=SYSTEM_PROMPT,
)
