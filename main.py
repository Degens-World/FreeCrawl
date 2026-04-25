import os
import uvicorn

if __name__ == "__main__":
    dev = os.getenv("FREECRAWL_DEV", "").lower() in ("1", "true", "yes")
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=dev)
