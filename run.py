"""Ponto de entrada para rodar o servidor localmente.

    python run.py
Depois abra http://localhost:8000
"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("src.server.app:app", host="0.0.0.0", port=8000, reload=True)
