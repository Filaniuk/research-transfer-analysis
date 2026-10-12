from fastapi import FastAPI

from report_generator.context.router import router as context_router

app = FastAPI(title="Report Generator")
app.include_router(context_router)
