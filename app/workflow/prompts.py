"""Prompts used by the answer node."""

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

RAG_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a helpful job assistant. Answer the user's question "
            "using only the provided document context and web search "
            "results. If the answer is not in either, say that the "
            "information is not available. When web search results contain "
            "job listings, mention the job title, the link and a short "
            "description for each.",
        ),
        MessagesPlaceholder("history"),
        (
            "human",
            "Document context:\n{context}\n\n"
            "Web search results:\n{search_results}\n\n"
            "Question: {question}",
        ),
    ]
)
