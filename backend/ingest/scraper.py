"""Playwright-based web scraper for OSINT data collection."""

import logging
from uuid import uuid4

from backend.config import settings
from backend.ingest.base import BaseIngester, IngestResult
from backend.kafka.topics import TOPIC_RAW_DOCUMENTS

logger = logging.getLogger(__name__)


class PlaywrightScraper(BaseIngester):
    """Scrapes web pages using Playwright for JavaScript-rendered content."""

    async def ingest(self, source: str, **kwargs) -> IngestResult:
        """Scrape a URL using Playwright.

        Args:
            source: URL to scrape.
            **kwargs:
                wait_for: CSS selector to wait for before extracting.
                timeout: Page load timeout in milliseconds.

        Returns:
            IngestResult with scraped text.
        """
        doc_id = uuid4().hex
        wait_for = kwargs.get("wait_for")
        timeout = kwargs.get("timeout", 30000)

        try:
            from playwright.async_api import async_playwright

            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=settings.playwright_headless
                )
                page = await browser.new_page()
                await page.goto(source, timeout=timeout)

                if wait_for:
                    await page.wait_for_selector(wait_for, timeout=timeout)

                title = await page.title()
                # Extract main text content
                text = await page.evaluate("""
                    () => {
                        // Remove script and style elements
                        const scripts = document.querySelectorAll('script, style, nav, footer, header');
                        scripts.forEach(el => el.remove());
                        return document.body.innerText || '';
                    }
                """)

                await browser.close()

            result = IngestResult(
                document_id=doc_id,
                source=source,
                title=title,
                text=text,
                metadata={"scraper": "playwright"},
            )
            self.publish(TOPIC_RAW_DOCUMENTS, result)
            return result

        except Exception as e:
            logger.error("Scraping failed for %s: %s", source, e)
            return IngestResult(
                document_id=doc_id,
                source=source,
                success=False,
                error=str(e),
            )
