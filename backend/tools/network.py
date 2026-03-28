import httpx
import logging
import json

logger = logging.getLogger("vulnmate.tools.network")

async def http_request(method: str, url: str, headers: dict = None, data: str = None) -> str:
    """
    Performs an HTTP request and returns the response details.
    """
    logger.info(f"HTTP Request: {method} {url}")
    
    try:
        async with httpx.AsyncClient(timeout=30.0, verify=False) as client:
            response = await client.request(
                method=method,
                url=url,
                headers=headers,
                content=data
            )
            
            result = {
                "status_code": response.status_code,
                "headers": dict(response.headers),
                "body": response.text[:5000] # Limit body size to avoid context overflow
            }
            
            return json.dumps(result, indent=2)
            
    except Exception as e:
        logger.error(f"HTTP request failed: {e}")
        return f"Error performing HTTP request: {str(e)}"

HTTP_REQUEST_SCHEMA = {
    "type": "function",
    "function": {
        "name": "http_request",
        "description": "Perform an HTTP request (GET, POST, etc.) to a target URL.",
        "parameters": {
            "type": "object",
            "properties": {
                "method": {
                    "type": "string",
                    "description": "The HTTP method (GET, POST, PUT, DELETE, etc.)",
                    "enum": ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"]
                },
                "url": {
                    "type": "string",
                    "description": "The full target URL."
                },
                "headers": {
                    "type": "object",
                    "description": "Optional HTTP headers as a key-value dictionary."
                },
                "data": {
                    "type": "string",
                    "description": "Optional request body data string."
                }
            },
            "required": ["method", "url"]
        }
    }
}
