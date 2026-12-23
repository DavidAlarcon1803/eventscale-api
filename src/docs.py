from pathlib import Path

from fastapi import FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse

SWAGGER_CDN = "https://unpkg.com/swagger-ui-dist@5.9.0"
STYLES = (Path(__file__).parent / "static" / "swagger.css").read_text(encoding="utf-8")


def render_swagger_ui(app: FastAPI) -> HTMLResponse:
    page = get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - Docs",
        swagger_js_url=f"{SWAGGER_CDN}/swagger-ui-bundle.js",
        swagger_css_url=f"{SWAGGER_CDN}/swagger-ui.css",
        swagger_ui_parameters={"defaultModelsExpandDepth": -1},
    )
    html = page.body.decode("utf-8")
    return HTMLResponse(html.replace("</head>", f"<style>{STYLES}</style></head>"))
