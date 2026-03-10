import json
from typing import List, Dict

import aiohttp
from playwright.async_api import BrowserContext

from app.config import config
from loguru import logger


class WildberriesSearch:
    """Получает ID товаров по поисковому запросу."""

    SEARCH_URL_TEMPLATE = (
        "https://www.wildberries.ru/__internal/u-search/exactmatch/ru/common/v18/search"
        "?ab_testing=false&appType=1&curr=rub&dest=-1185367&hide_vflags=4294967296"
        "&lang=ru&page={page}&query={query}&resultset=catalog&sort=popular&spp=30&suppressSpellcheck=false"
    )

    def __init__(self, headers: Dict[str, str], total_items: int):
        self.get_headers = {
            "Accept-Encoding": "gzip, deflate, zstd",
            "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
            "Connection": "keep-alive",
            "Host": "www.wildberries.ru",
            "Priority": "u=4",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
            "TE": "trailers",
            "x-requested-with": "XMLHttpRequest",
            "x-spa-version": "14.0.6",
        }
        self.headers = headers
        self.total_items = total_items

    async def get_page_ids(self, page: int) -> List[int]:
        """Возвращает список ID товаров для указанной страницы."""
        url = self.SEARCH_URL_TEMPLATE.format(page=page, query=config.QUERY)
        self.headers.update(self.get_headers)
        keys_to_remove = [':authority', ':method', ':path', ':scheme']

        for key in keys_to_remove:
            self.headers.pop(key, None)  # None - значение по умолчанию, если ключа нет

        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url, headers=self.headers) as response:
                    response.raise_for_status()
                    text = await response.text()

                    data = json.loads(text)
                    return [item['id'] for item in data['products']]
            except (aiohttp.ClientError, json.JSONDecodeError, KeyError) as e:
                logger.error(f"Ошибка при получении страницы {page}: {e}")

                return []

    async def get_total_items(self) -> int:
        """Возвращает общее количество товаров по запросу."""
        return self.total_items

    @classmethod
    async def from_browser_context(cls, context: BrowserContext, query: str) -> 'WildberriesSearch':
        """Создаёт экземпляр, извлекая заголовки из поискового запроса в браузере."""
        page = await context.new_page()
        try:
            await page.goto('https://www.wildberries.ru')
            await page.wait_for_selector("#mainContainer", timeout=10000)

            async with page.expect_request("https://www.wildberries.ru/__internal/u-search/**") as request_info:
                await page.goto(f'https://www.wildberries.ru/catalog/0/search.aspx?search={query}')

            request = await request_info.value
            headers = await request.all_headers()
            response = await request.response()

            if response:
                body = await response.text()
                json_response = json.loads(body)
            total_items = json_response.get('total')

            return cls(headers, total_items)
        finally:
            await page.close()
