import uvicorn


def main() -> None:
    uvicorn.run("target.app:app", host="0.0.0.0", port=8001, reload=True)
