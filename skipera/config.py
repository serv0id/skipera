import json
import sys
from pathlib import Path

from loguru import logger

CONFIG_DIR = Path.home() / ".skipera"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULT_CONFIG = {
    "cookies": {},
    "perplexity_api_key": "",
    "gemini_api_key": "",
    "openrouter_api_key": "",
    "perplexity_model": "sonar-pro",
    "gemini_model": "gemini-3.1-flash-lite",
    "openrouter_model": "openai/gpt-4o-mini"
}


_COOKIE_FETCH_ERRORS: list[str] = []


def _record_failure(name: str, exc: Exception, backend: str) -> None:
    msg = f"{type(exc).__name__}: {exc}"
    _COOKIE_FETCH_ERRORS.append(f"{name}: {msg}")
    logger.debug(f"Cookie fetch from {name} failed ({backend}): {msg}")


def _fetch_with_rookie(rookie_cookies) -> dict:
    browsers = [("Chrome", "chrome"), ("Edge", "edge"), ("Firefox", "firefox")]
    for name, browser in browsers:
        try:
            rows = rookie_cookies.read(browser=browser).as_list()
            cookies = {
                row["name"]: row["value"]
                for row in rows
                if "coursera.org" in (row.get("domain") or "")
            }
            if "CAUTH" in cookies:
                logger.success(f"Fetched Coursera cookies from {name}")
                return cookies
            _COOKIE_FETCH_ERRORS.append(
                f"{name}: no Coursera session found "
                f"({len(cookies)} cookie(s), CAUTH missing)")
        except Exception as exc:
            _record_failure(name, exc, "rookie-cookies")
    return {}


def _fetch_with_browser_cookie3(browser_cookie3) -> dict:
    browsers = [
        ("Chrome", browser_cookie3.chrome),
        ("Firefox", browser_cookie3.firefox),
        ("Edge", browser_cookie3.edge),
    ]
    for name, browser_fn in browsers:
        try:
            cj = browser_fn(domain_name=".coursera.org")
            cookies = {c.name: c.value for c in cj}
            if "CAUTH" in cookies:
                logger.success(f"Fetched Coursera cookies from {name}")
                return cookies
            _COOKIE_FETCH_ERRORS.append(
                f"{name}: no Coursera session found "
                f"({len(cookies)} cookie(s), CAUTH missing)")
        except Exception as exc:
            _record_failure(name, exc, "browser-cookie3")
    return {}


def fetch_browser_cookies() -> dict:
    _COOKIE_FETCH_ERRORS.clear()

    try:
        import rookie_cookies
    except ImportError:
        rookie_cookies = None

    if rookie_cookies is not None:
        cookies = _fetch_with_rookie(rookie_cookies)
    else:
        try:
            import browser_cookie3
        except ImportError:
            msg = ("No cookie backend installed. Run: pip install "
                   "rookie-cookies (Python >= 3.11) or browser-cookie3")
            logger.error(msg)
            _COOKIE_FETCH_ERRORS.append(msg)
            return {}
        cookies = _fetch_with_browser_cookie3(browser_cookie3)

    if cookies:
        return cookies

    logger.warning(
        "Could not find Coursera cookies in any browser. Make sure you're logged into Coursera.")
    for err in _COOKIE_FETCH_ERRORS:
        logger.debug(f"  {err}")
    return {}


def load_config() -> dict:
    if not CONFIG_FILE.exists():
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(DEFAULT_CONFIG, indent=2))

    config = json.loads(CONFIG_FILE.read_text())

    if not config.get("cookies"):
        logger.info(
            "No cookies in config — attempting to fetch from browser...")
        cookies = fetch_browser_cookies()
        if cookies:
            config["cookies"] = cookies
            CONFIG_FILE.write_text(json.dumps(config, indent=2))
            logger.info(f"Cookies saved to {CONFIG_FILE}")
        else:
            logger.error(
                f"No cookies found. Log into Coursera in your browser and retry, or manually edit {CONFIG_FILE}")
            for err in _COOKIE_FETCH_ERRORS:
                logger.error(f"  - {err}")
            logger.error(
                "Common causes on Windows: Chrome/Edge uses App-Bound cookie encryption (v20), "
                "which requires rookie-cookies (pip install rookie-cookies, Python >= 3.11) "
                "or a closed browser. Try Firefox, or add cookies manually.")
            sys.exit(1)

    return config


_config = load_config()

# URLs (constant, not user-configurable)
BASE_URL = "https://www.coursera.org/api/"
GRAPHQL_URL = "https://www.coursera.org/graphql-gateway"
PERPLEXITY_API_URL = "https://api.perplexity.ai/chat/completions"
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

# User-configurable
COOKIES = _config["cookies"]
PERPLEXITY_API_KEY = _config.get("perplexity_api_key", "")
GEMINI_API_KEY = _config.get("gemini_api_key", "")
OPENROUTER_API_KEY = _config.get("openrouter_api_key", "")
PERPLEXITY_MODEL = _config.get("perplexity_model", "sonar-pro")
GEMINI_MODEL = _config.get("gemini_model", "gemini-3.1-flash-lite")
OPENROUTER_MODEL = _config.get("openrouter_model", "openai/gpt-4o-mini")

HEADERS = {
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36',
    'x-coursera-application': 'ondemand',
    'x-coursera-version': '3bfd497de04ae0fef167b747fd85a6fbc8fb55df',
    'x-requested-with': 'XMLHttpRequest',
}
