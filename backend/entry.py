import os
import uvicorn

if __name__ == "__main__":
    uvicorn.run("jarvis.main:app", host="127.0.0.1", port=int(os.getenv("JARVIS_API_PORT", "8766")), log_level="warning")
