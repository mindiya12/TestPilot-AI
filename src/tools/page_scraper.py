from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from typing import Dict, Any


def scrape_page(url: str, timeout: int = 30000) -> Dict[str, Any]:
    """
    Opens a URL with headless Chromium and extracts all testable DOM elements
    in a single JavaScript evaluation. Returns a structured dict.
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        try:
            page.goto(url, wait_until="load", timeout=timeout)
            page.wait_for_timeout(1500)  # let JS settle
        except PlaywrightTimeoutError:
            browser.close()
            raise TimeoutError(f"Page did not load within {timeout // 1000}s: {url}")
        except Exception as e:
            browser.close()
            raise RuntimeError(f"Navigation failed for {url}: {str(e)}")

        # Single JS evaluation — one round-trip to the browser for everything
        elements = page.evaluate("""() => {
            const text  = el => (el.textContent || '').trim();
            const attr  = (el, ...keys) => {
                for (const k of keys) { const v = el.getAttribute(k); if (v) return v; }
                return '';
            };

            return {
                title: document.title,
                url:   window.location.href,

                headings: Array.from(document.querySelectorAll('h1,h2,h3'))
                    .map(e => ({ tag: e.tagName, text: text(e) }))
                    .filter(h => h.text)
                    .slice(0, 10),

                forms: Array.from(document.querySelectorAll('form'))
                    .map(e => ({ id: e.id, action: e.action, method: e.method || 'get' }))
                    .slice(0, 5),

                inputs: Array.from(document.querySelectorAll(
                    "input:not([type='hidden']):not([type='submit'])" +
                    ":not([type='button']):not([type='checkbox']):not([type='radio'])"
                )).map(e => ({
                    type:         e.type || 'text',
                    name:         e.name,
                    id:           e.id,
                    placeholder:  e.placeholder,
                    required:     e.required,
                    autocomplete: e.autocomplete,
                })).slice(0, 20),

                checkboxes: Array.from(document.querySelectorAll(
                    "input[type='checkbox'], input[type='radio']"
                )).map(e => ({ type: e.type, name: e.name, id: e.id, value: e.value }))
                  .slice(0, 10),

                selects: Array.from(document.querySelectorAll('select'))
                    .map(e => ({
                        name:    e.name,
                        id:      e.id,
                        options: Array.from(e.options).map(o => o.text).slice(0, 6),
                    })).slice(0, 10),

                textareas: Array.from(document.querySelectorAll('textarea'))
                    .map(e => ({ name: e.name, id: e.id, placeholder: e.placeholder }))
                    .slice(0, 10),

                buttons: Array.from(document.querySelectorAll(
                    "button, input[type='submit'], input[type='button'], [role='button']"
                )).map(e => text(e) || e.value || attr(e, 'aria-label', 'name'))
                  .filter(t => t && t.length < 80)
                  .slice(0, 20),

                links: [...new Set(
                    Array.from(document.querySelectorAll('a[href]'))
                        .map(e => text(e))
                        .filter(t => t && t.length < 60)
                )].slice(0, 20),

                error_elements: Array.from(document.querySelectorAll(
                    "[class*='error'], [class*='alert'], [role='alert'], [class*='invalid']"
                )).map(e => text(e)).filter(t => t).slice(0, 5),
            };
        }""")

        browser.close()
        return elements


def format_page_context(scraped: Dict[str, Any]) -> str:
    """
    Converts the scraped dict into a plain-text summary for the LLM.
    Structured but not JSON — prose format guides the LLM better.
    """
    lines = [
        f"Page title: {scraped.get('title', 'Unknown')}",
        f"URL: {scraped.get('url', '')}",
        "",
    ]

    if scraped.get("headings"):
        lines.append("Headings:")
        for h in scraped["headings"]:
            lines.append(f"  {h['tag']}: {h['text']}")
        lines.append("")

    if scraped.get("forms"):
        lines.append(f"Forms ({len(scraped['forms'])} found):")
        for f in scraped["forms"]:
            lines.append(f"  id='{f.get('id','')}' method={f['method']} action={f.get('action','')}")
        lines.append("")

    if scraped.get("inputs"):
        lines.append("Input fields:")
        for inp in scraped["inputs"]:
            parts = [f"type={inp['type']}"]
            if inp.get("name"):         parts.append(f"name='{inp['name']}'")
            if inp.get("id"):           parts.append(f"id='{inp['id']}'")
            if inp.get("placeholder"):  parts.append(f"placeholder='{inp['placeholder']}'")
            if inp.get("required"):     parts.append("[required]")
            lines.append(f"  {' '.join(parts)}")
        lines.append("")

    if scraped.get("textareas"):
        lines.append("Text areas:")
        for ta in scraped["textareas"]:
            lines.append(f"  name='{ta.get('name','')}' placeholder='{ta.get('placeholder','')}'")
        lines.append("")

    if scraped.get("selects"):
        lines.append("Dropdowns:")
        for s in scraped["selects"]:
            lines.append(f"  name='{s.get('name','')}' options={s.get('options', [])}")
        lines.append("")

    if scraped.get("checkboxes"):
        lines.append("Checkboxes / radio buttons:")
        for cb in scraped["checkboxes"]:
            lines.append(f"  {cb['type']} name='{cb.get('name','')}' value='{cb.get('value','')}'")
        lines.append("")

    if scraped.get("buttons"):
        lines.append("Buttons and CTAs:")
        for btn in scraped["buttons"]:
            lines.append(f"  - {btn}")
        lines.append("")

    if scraped.get("links"):
        lines.append("Navigation links:")
        for link in scraped["links"][:10]:
            lines.append(f"  - {link}")
        lines.append("")

    if scraped.get("error_elements"):
        lines.append("Error/alert elements present on page:")
        for err in scraped["error_elements"]:
            lines.append(f"  - {err}")
        lines.append("")

    return "\n".join(lines)