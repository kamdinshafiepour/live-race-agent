try:
    import dns_fix
except ImportError:
    pass

import uvicorn

if __name__ == "__main__":
    uvicorn.run("agent.app:app", host="0.0.0.0", port=8080, reload=False)