from pydantic import BaseModel, Field, HttpUrl


class URLRequest(BaseModel):
    url: HttpUrl = Field(..., description="The URL of the document to be processed.")
    thread_id: str = Field(..., min_length=1, max_length=100)


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    thread_id: str = Field(..., min_length=1, max_length=100)
    source: str | None = Field(None, max_length=300)
    use_web_search: bool | None = Field(
        None,
        description=(
            "Force or disable web job search. Leave empty to decide "
            "automatically based on the question."
        ),
    )


class JobListing(BaseModel):
    title: str | None = None
    url: str | None = None
    description: str | None = None
    published_date: str | None = None


class PdfUploadResponse(BaseModel):
    filename: str
    source: str
    thread_id: str
    characters_extracted: int
    chunks_stored: int
    text_preview: str
    message: str


class UrlProcessResponse(BaseModel):
    url: str
    thread_id: str
    characters_extracted: int
    chunks_stored: int
    text_preview: str
    message: str


class QueryResponse(BaseModel):
    question: str
    source: str | None
    thread_id: str
    answer: str
    context: list[str]
    jobs: list[JobListing] = Field(default_factory=list)


class CreateThreadResponse(BaseModel):
    thread_id: str


class ThreadInfo(BaseModel):
    thread_id: str
    title: str
    created_at: str
    updated_at: str


class ThreadMessage(BaseModel):
    role: str
    content: str
    context: list[str] = Field(default_factory=list)
    jobs: list[JobListing] = Field(default_factory=list)


class ThreadMessagesResponse(BaseModel):
    thread_id: str
    messages: list[ThreadMessage]


class DeleteThreadResponse(BaseModel):
    thread_id: str
    message: str
