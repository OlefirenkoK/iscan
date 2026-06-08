"""Entrypoint: run the iscan service.

    uv run python main.py
    # or
    uv run uvicorn iscan.app:app --reload
"""

import uvicorn


def main() -> None:
    uvicorn.run("iscan.app:app", host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
