from contextlib import asynccontextmanager

from fastapi import FastAPI

from cerberus.database.create_table import create_table


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_table()
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/health")
def health():
    return {
        'status': 'good'
    }